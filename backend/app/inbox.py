"""Der Eingang: erkannte Einträge sammeln, zusammenführen, automatisch oder auf Bestätigung übernehmen.

Quellen liefern Vorschläge (Paperless-Belege, Tankereignisse aus OBD oder Home Assistant, Fahrzeugschein-Scan).
Ein Vorschlag ist „vollständig“, wenn alle Pflichtwerte da sind und das Fahrzeug eindeutig ist. Vollständige
Vorschläge übernimmt CarHelper selbst, wenn der Nutzer das erlaubt (auto_accept), und meldet es per ntfy.
"""
from __future__ import annotations

import calendar
import logging
import re
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import catalog, services as svc
from .clock import utcnow
from .models import (Expense, FuelEntry, RecurringCost, ServiceEvent, ServiceItem, ServiceLink, Suggestion, User,
                     Vehicle)

log = logging.getLogger("carhelper.inbox")
MERGE_WINDOW = timedelta(hours=12)
AUTO_NOTE = "Automatisch (wiederkehrend)"


# ---------- Fahrzeug zuordnen ----------

def _norm(s: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def match_vehicle(user: User, text: str) -> tuple[Vehicle | None, bool]:
    """Fahrzeug über Kennzeichen, FIN oder Name im Text finden. Zweiter Wert: Zuordnung ist eindeutig."""
    from . import access
    active = [v for v in access.vehicles_for(user, write=True) if not v.sold_date]
    flat = _norm(text)
    hits = [v for v in active if (v.plate and len(_norm(v.plate)) >= 4 and _norm(v.plate) in flat)
            or (v.vin and _norm(v.vin) in flat)]
    if not hits:
        words = text.lower()
        hits = [v for v in active if v.name and len(v.name) >= 4 and re.search(r"\b" + re.escape(v.name.lower()) + r"\b", words)]
    if len(hits) == 1:
        return hits[0], True
    if len(active) == 1:
        return active[0], True
    fallback = next((v for v in active if v.id == user.last_vehicle_id), active[0] if active else None)
    return fallback, False


# ---------- Vollständigkeit ----------

def _complete(s: Suggestion, certain: bool) -> bool:
    d = s.data or {}
    if not s.vehicle_id or not certain:
        return False
    if s.kind == "fuel":
        return bool(d.get("date") and d.get("liters") and d.get("odometer") is not None and not d.get("estimated"))
    if s.kind == "service":
        return bool(d.get("date") and d.get("item_keys") and d.get("cost") is not None)
    if s.kind == "expense":
        return bool(d.get("date") and d.get("amount") and d.get("category") not in (None, "sonstiges"))
    if s.kind == "diagnosis":
        return bool(d.get("codes"))
    return False  # Fahrzeugdaten nie ungefragt überschreiben


def _title(kind: str, d: dict) -> str:
    def n(x, k=2):
        return f"{x:.{k}f}".replace(".", ",") if isinstance(x, (int, float)) else None
    if kind == "fuel":
        parts = [f"{n(d.get('liters'))} l" if d.get("liters") else "Tankung", f"{n(d.get('total_cost'))} €" if d.get("total_cost") else None, d.get("station")]
        return " · ".join(p for p in parts if p)
    if kind == "service":
        return " · ".join(p for p in [d.get("title") or "Werkstatt", f"{n(d.get('cost'))} €" if d.get("cost") else None] if p)
    if kind == "expense":
        return " · ".join(p for p in [catalog.EXPENSE_CATEGORIES.get(d.get("category"), "Kosten"), f"{n(d.get('amount'))} €" if d.get("amount") else None] if p)
    if kind == "diagnosis":
        n_codes = len(d.get("codes") or [])
        return f"Diagnose · {n_codes} Fehlercode" + ("" if n_codes == 1 else "s")
    return "Fahrzeugdaten"


# ---------- Vorschlag anlegen ----------

def add(db: Session, user: User, *, kind: str, source: str, data: dict, notes: list | None = None,
        vehicle: Vehicle | None = None, certain: bool = True, document_url: str | None = None,
        external_id: str | None = None, happened_at: datetime | None = None, title: str | None = None) -> Suggestion | None:
    if external_id and db.scalar(select(Suggestion).where(Suggestion.user_id == user.id, Suggestion.external_id == external_id)):
        return None
    s = Suggestion(user_id=user.id, vehicle_id=vehicle.id if vehicle else None, kind=kind, source=source, data=data,
                   notes=list(notes or []), document_url=document_url, external_id=external_id,
                   happened_at=happened_at or utcnow(), status="open")
    if vehicle and not certain:
        s.notes.append("Fahrzeug bitte prüfen")
    db.add(s)
    db.flush()
    if kind == "fuel" and vehicle:
        s, merged = _merge_fuel(db, s)
        if merged:  # Tankereignis kommt vom Gerät im Auto: das Fahrzeug steht damit fest
            certain = True
            s.notes = [n for n in (s.notes or []) if n != "Fahrzeug bitte prüfen"]
        if _already_entered(db, vehicle, s):
            db.commit()
            return s
    s.title = title or _title(s.kind, s.data)
    s.complete = _complete(s, certain)
    if s.complete and user.auto_accept is not False:
        try:
            accept(db, user, s)
            _notify(user, f"Übernommen: {s.title}", vehicle)
        except Exception:  # die Übernahme ist ein Komfort; bleibt der Vorschlag offen, ist nichts verloren
            log.exception("Automatische Übernahme fehlgeschlagen")
            db.rollback()
            return s
    db.commit()
    return s


def _notify(user: User, text: str, vehicle: Vehicle | None) -> None:
    from .config import settings
    from .notify import send_ntfy
    if settings.reminders_enabled and user.ntfy_topic and user.reminders is not False:
        send_ntfy(user.ntfy_topic, f"CarHelper{': ' + vehicle.name if vehicle else ''}", text)


def _merge_fuel(db: Session, s: Suggestion) -> tuple[Suggestion, bool]:
    """Beleg (Paperless) und Tankereignis (OBD/HA) zu einem Vorschlag zusammenführen."""
    receipt_sources = ("paperless",)
    other = db.scalars(select(Suggestion).where(
        Suggestion.user_id == s.user_id, Suggestion.vehicle_id == s.vehicle_id, Suggestion.kind == "fuel",
        Suggestion.status == "open", Suggestion.id != s.id)).all()
    when = s.happened_at or utcnow()
    for o in other:
        same_day = o.data.get("date") and o.data.get("date") == s.data.get("date")
        untimed = not (o.data.get("time") or s.data.get("time")) and (o.source == "paperless" or s.source == "paperless")
        if abs((o.happened_at or when) - when) > MERGE_WINDOW and not (same_day and untimed):
            continue
        if (s.source in receipt_sources) == (o.source in receipt_sources):
            continue
        receipt, event = (s, o) if s.source in receipt_sources else (o, s)
        d = dict(event.data)
        for k in ("liters", "total_cost", "station", "date"):
            if receipt.data.get(k) is not None:
                d[k] = receipt.data[k]
        if receipt.data.get("odometer") is not None:
            d["odometer"] = receipt.data["odometer"]
        d.pop("estimated", None)
        receipt.data = d
        receipt.notes = [n for n in (receipt.notes or []) if "Kilometerstand" not in n or d.get("odometer") is None]
        event.status = "dismissed"
        event.notes = (event.notes or []) + ["Mit dem Beleg zusammengeführt"]
        return (receipt if receipt is s else _replace(s, receipt)), True
    return s, False


def _replace(new: Suggestion, kept: Suggestion) -> Suggestion:
    """Das neue Ereignis wurde in einen älteren Beleg-Vorschlag eingearbeitet: den älteren weiterverwenden."""
    new.status = "dismissed"
    new.notes = (new.notes or []) + ["Mit dem Beleg zusammengeführt"]
    return kept


def _already_entered(db: Session, vehicle: Vehicle, s: Suggestion) -> bool:
    """Hat der Nutzer die Tankung schon selbst erfasst? Dann den Vorschlag nur verknüpfen."""
    d = s.data
    if not d.get("date") or not d.get("liters"):
        return False
    day = date.fromisoformat(d["date"])
    for f in vehicle.fuel_entries:
        if abs((f.date - day).days) <= 1 and abs(f.liters - d["liters"]) <= 0.5:
            s.status, s.entry_type, s.entry_id = "accepted", "fuel", f.id
            s.title = _title("fuel", d)
            s.notes = (s.notes or []) + ["War schon erfasst"]
            return True
    return False


# ---------- Übernehmen ----------

def _last_day(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def accept(db: Session, user: User, s: Suggestion, data: dict | None = None, vehicle_id: int | None = None) -> tuple[str, int]:
    """Legt aus dem Vorschlag den Eintrag an. data/vehicle_id überschreiben die erkannten Werte."""
    d = {**(s.data or {}), **(data or {})}
    vid = vehicle_id or s.vehicle_id
    v = db.get(Vehicle, vid) if vid else None
    from . import access
    if v is None or access.role_for(user, v) not in ("owner", "edit"):
        raise ValueError("Kein Fahrzeug gewählt")
    day = date.fromisoformat(d["date"]) if d.get("date") else svc.today()
    entry_type, entry_id = s.kind, None

    if s.kind == "fuel":
        if d.get("odometer") is None or not d.get("liters"):
            raise ValueError("Kilometerstand und Menge werden gebraucht")
        f = FuelEntry(vehicle_id=v.id, date=day, odometer=int(d["odometer"]), liters=float(d["liters"]),
                      total_cost=d.get("total_cost"), full=d.get("full", True) is not False, missed=False,
                      station=d.get("station"), note=_source_note(s))
        db.add(f)
        db.flush()
        entry_id = f.id
    elif s.kind == "service":
        ev = ServiceEvent(vehicle_id=v.id, date=day, odometer=d.get("odometer"), title=d.get("title") or "Werkstatt",
                          workshop=d.get("workshop"), cost=d.get("cost"), note=_source_note(s), document_url=s.document_url)
        db.add(ev)
        db.flush()
        by_key = {i.key: i for i in v.items}
        ids = list(d.get("item_ids") or []) or [by_key[k].id for k in d.get("item_keys", []) if k in by_key]
        for iid in dict.fromkeys(ids):
            if db.get(ServiceItem, iid) and db.get(ServiceItem, iid).vehicle_id == v.id:
                db.add(ServiceLink(event_id=ev.id, item_id=iid))
        if d.get("next_hu") and "hu" in by_key:
            y, m = (int(x) for x in d["next_hu"].split("-"))
            by_key["hu"].due_date = _last_day(y, m)
        entry_id = ev.id
    elif s.kind == "expense":
        entry_id = _accept_expense(db, v, s, d, day)
    elif s.kind == "diagnosis":
        from . import diagnosis
        odo = d.get("odometer")
        diagnosis.import_codes(db, v, list(d.get("codes") or []), day, int(odo) if odo else None,
                               source=s.source if s.source in ("paperless", "scan") else "carly",
                               label="Carly" if "carly" in (s.title or "").lower() else "Diagnose")
        entry_type, entry_id = "dtc", v.id
    elif s.kind == "vehicle":
        changed = 0
        for k in ("plate", "vin", "first_registration", "year", "make", "model", "fuel", "power_kw", "body"):
            if d.get(k) in (None, ""):
                continue
            if getattr(v, k) in (None, "") or (data and k in data):
                val = date.fromisoformat(d[k]) if k == "first_registration" else d[k]
                setattr(v, k, val)
                changed += 1
        entry_type, entry_id = "vehicle", v.id
    else:
        raise ValueError("Unbekannte Art")

    s.status, s.entry_type, s.entry_id, s.vehicle_id = "accepted", entry_type, entry_id, v.id
    user.last_vehicle_id = v.id
    db.flush()
    return entry_type, entry_id


def _source_note(s: Suggestion) -> str:
    return {"paperless": "Aus Paperless übernommen", "obd": "Vom OBD-Adapter erkannt", "ha": "Aus Home Assistant erkannt",
            "scan": "Aus Scan übernommen"}.get(s.source, "Automatisch erkannt")


def _accept_expense(db: Session, v: Vehicle, s: Suggestion, d: dict, day: date) -> int:
    cat, amount = d.get("category") or "sonstiges", d.get("amount")
    if not amount:
        raise ValueError("Betrag fehlt")
    # Hat die Wiederholung den Posten schon gebucht? Dann nur Betrag und Beleg nachtragen.
    for e in v.expenses:
        if e.category == cat and (e.note or "").startswith(AUTO_NOTE) and not e.document_url and abs((e.date - day).days) <= 60:
            e.amount, e.document_url = float(amount), s.document_url
            for r in v.recurring:
                if r.category == cat and r.active is not False:
                    r.amount = float(amount)
            return e.id
    e = Expense(vehicle_id=v.id, date=day, category=cat, amount=float(amount), odometer=d.get("odometer"),
                note=d.get("note") or _source_note(s), document_url=s.document_url)
    db.add(e)
    db.flush()
    months = d.get("recurring_months")
    if months and d.get("make_recurring", True) and not any(r.category == cat and r.active is not False for r in v.recurring):
        db.add(RecurringCost(vehicle_id=v.id, category=cat, amount=float(amount), interval_months=int(months),
                             next_date=svc.add_months(day, int(months)), note=None, active=True))
    elif months:
        for r in v.recurring:
            if r.category == cat and r.active is not False:
                r.amount = float(amount)
                if r.next_date <= day:
                    r.next_date = svc.add_months(day, r.interval_months)
    return e.id


# ---------- Wiederkehrende Kosten ----------

def book_recurring(db: Session, ref: date | None = None) -> int:
    """Bucht alle fälligen wiederkehrenden Kosten (auch verpasste Stichtage)."""
    ref = ref or svc.today()
    n = 0
    for r in db.scalars(select(RecurringCost).where(RecurringCost.active.is_not(False), RecurringCost.next_date <= ref)).all():
        guard = 0
        while r.next_date <= ref and guard < 120:
            db.add(Expense(vehicle_id=r.vehicle_id, date=r.next_date, category=r.category, amount=r.amount,
                           note=AUTO_NOTE + (f": {r.note}" if r.note else "")))
            r.next_date = svc.add_months(r.next_date, r.interval_months)
            n += 1
            guard += 1
    db.commit()
    return n
