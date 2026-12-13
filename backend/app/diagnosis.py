"""Fehlercodes aus einem Diagnose-Bericht (Carly o. ä.) übernehmen. Genutzt vom Upload und vom Eingang."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from . import catalog
from . import services as svc
from .models import DtcEntry, OdometerReading, Vehicle


def _key(code: str) -> str:
    return (code or "").strip().upper()


def mark_existing(v: Vehicle, codes: list[dict]) -> list[dict]:
    open_codes = {_key(d.code) for d in v.dtcs if d.status == "open"}
    out = []
    for c in codes:
        info = catalog.describe_dtc(c["code"])
        out.append({**c, "known": info.get("description"), "area": info.get("area"),
                    "exists": _key(c["code"]) in open_codes})
    return out


def import_codes(db: Session, v: Vehicle, codes: list[dict], day: date | None, odometer: int | None,
                 close_missing: bool = False, source: str = "carly", label: str = "Carly") -> dict:
    """Legt neue Codes an, bereits offene bleiben unverändert. close_missing: offene Codes, die im
    Bericht fehlen, gelten als behoben (nur sinnvoll, wenn alle Steuergeräte ausgelesen wurden)."""
    day = day or svc.today()
    open_by = {}
    for d in v.dtcs:
        if d.status == "open":
            open_by.setdefault(_key(d.code), d)
    added = skipped = closed = 0
    reported = set()
    for c in codes:
        code = _key(c.get("code", ""))[:20]
        if not code:
            continue
        reported.add(code)
        if code in open_by:
            skipped += 1
            continue
        extra = [x for x in (c.get("severity") and f"Bewertung {c['severity']}", c.get("status"),
                             c.get("km") and f"zuletzt bei {c['km']:,} km".replace(",", ".")) if x]
        note = f"Aus {label}-Bericht" + (f" ({', '.join(extra)})" if extra else "")
        v.dtcs.append(DtcEntry(date=day, code=code, description=(c.get("description") or None) and c["description"][:300],
                               module=(c.get("module") or None) and c["module"][:80], status="open", source=source,
                               odometer=c.get("km") or odometer, note=note[:300]))
        added += 1
    if close_missing:
        for code, d in open_by.items():
            if code not in reported:
                d.status = "fixed"
                d.note = ((d.note + "\n") if d.note else "") + f"Im {label}-Bericht vom {day.strftime('%d.%m.%Y')} nicht mehr gemeldet"
                closed += 1
    reading = False
    if odometer and not any(r.date == day for r in v.readings):
        v.readings.append(OdometerReading(date=day, km=int(odometer), source=source[:10], note=f"Aus {label}-Bericht"))
        reading = True
    db.flush()
    return {"added": added, "skipped": skipped, "closed": closed, "reading": reading}
