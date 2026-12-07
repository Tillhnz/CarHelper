"""Rechenlogik: Kilometerstand, Fahrleistung, Fälligkeiten, Verbrauch, Kosten, Reifen."""
from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .config import settings
from .models import FuelEntry, ServiceItem, TireSet, Vehicle

SOON_DAYS = {"service": 30, "deadline": 42}
SOON_KM_MIN = 1000
SOON_KM_MAX = 3000


def today() -> date:
    return datetime.now(ZoneInfo(settings.timezone)).date()


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


# ---------- Kilometerstand ----------

def odometer_points(v: Vehicle) -> list[tuple[date, int]]:
    """Alle bekannten (Datum, km)-Paare des Fahrzeugs aus allen Quellen."""
    pts: list[tuple[date, int]] = []
    if v.purchase_date and v.purchase_km is not None:
        pts.append((v.purchase_date, v.purchase_km))
    pts += [(r.date, r.km) for r in v.readings]
    pts += [(f.date, f.odometer) for f in v.fuel_entries if f.odometer is not None]
    pts += [(s.date, s.odometer) for s in v.services if s.odometer is not None]
    pts += [(e.date, e.odometer) for e in v.expenses if e.odometer is not None]
    pts += [(d.date, d.odometer) for d in v.dtcs if d.odometer is not None]
    for ts in v.tire_sets:
        for m in ts.mounts:
            if m.from_km is not None:
                pts.append((m.from_date, m.from_km))
            if m.to_date and m.to_km is not None:
                pts.append((m.to_date, m.to_km))
    latest = v.obd_latest or {}
    if latest.get("odometer_km") is not None and v.obd_last_seen:
        pts.append((v.obd_last_seen.date(), int(latest["odometer_km"])))
    return sorted(pts)


def current_odometer(v: Vehicle) -> tuple[int | None, date | None]:
    pts = odometer_points(v)
    if not pts:
        return None, None
    km = max(p[1] for p in pts)
    when = max(p[0] for p in pts if p[1] == km)
    return km, when


def km_per_day(v: Vehicle, ref: date | None = None) -> float | None:
    """Fahrleistung pro Tag aus dem letzten Jahr (mindestens 14 Tage Spanne), sonst aus allem."""
    pts = odometer_points(v)
    if len(pts) < 2:
        return None
    ref = ref or today()
    recent = [p for p in pts if p[0] >= ref - timedelta(days=365)]
    for sample in (recent, pts):
        if len(sample) >= 2:
            span = (sample[-1][0] - sample[0][0]).days
            dist = max(p[1] for p in sample) - min(p[1] for p in sample)
            if span >= 14 and dist >= 0:
                return dist / span
    return None


def km_between(v: Vehicle, start: date, end: date) -> float | None:
    """Gefahrene km im Zeitraum, linear zwischen bekannten Ständen gerechnet."""
    pts = odometer_points(v)
    if len(pts) < 2:
        return None

    def at(d: date) -> float | None:
        before = [p for p in pts if p[0] <= d]
        after = [p for p in pts if p[0] >= d]
        if before and after:
            a, b = before[-1], after[0]
            if a[0] == b[0]:
                return float(max(a[1], b[1]))
            return a[1] + (b[1] - a[1]) * (d - a[0]).days / (b[0] - a[0]).days
        if before:  # nach dem letzten Stand: nicht hochrechnen
            return float(before[-1][1])
        return float(after[0][1])

    s, e = at(max(start, pts[0][0])), at(min(end, pts[-1][0]))
    if s is None or e is None:
        return None
    return max(0.0, e - s)


# ---------- Fälligkeiten ----------

@dataclass
class ItemStatus:
    status: str  # ok | soon | due | unknown | nointerval
    last_date: date | None
    last_km: int | None
    due_km: int | None
    due_date: date | None
    km_left: int | None
    days_left: int | None
    forecast_date: date | None  # Datum, an dem das km-Ziel voraussichtlich erreicht wird
    effective_date: date | None  # früheres von due_date und forecast_date
    from_fixed: bool  # Fälligkeit stammt aus festem Datum (z. B. Plakette)

    def as_dict(self) -> dict:
        return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in self.__dict__.items()}


def last_done(item: ServiceItem) -> tuple[date | None, int | None]:
    events = [lk.event for lk in item.links]
    if events:
        ev = max(events, key=lambda e: (e.date, e.odometer or 0, e.id or 0))
        km = ev.odometer if ev.odometer is not None else None
        return ev.date, km
    return item.base_date, item.base_km


def item_status(item: ServiceItem, odo: int | None, kpd: float | None, ref: date | None = None) -> ItemStatus:
    ref = ref or today()
    last_date, last_km = last_done(item)
    has_interval = bool(item.interval_km or item.interval_months)

    due_date = None
    from_fixed = False
    # Die feste Fälligkeit (z. B. Plakette) gilt, bis ein Eintrag aus dem Zeitraum davor sie ablöst. Ältere,
    # nachgetragene Einträge ändern sie nicht.
    fixed_start = add_months(item.due_date, -item.interval_months) if item.due_date and item.interval_months else item.due_date
    if item.due_date and (last_date is None or last_date < fixed_start):
        due_date, from_fixed = item.due_date, True
    elif last_date and item.interval_months:
        due_date = add_months(last_date, item.interval_months)

    due_km = last_km + item.interval_km if (last_km is not None and item.interval_km) else None
    km_left = due_km - odo if (due_km is not None and odo is not None) else None
    days_left = (due_date - ref).days if due_date else None

    forecast = None
    if km_left is not None and kpd and kpd > 0.5:
        forecast = ref + timedelta(days=max(0, round(km_left / kpd))) if km_left > 0 else ref
    candidates = [d for d in (due_date, forecast) if d]
    effective = min(candidates) if candidates else None

    if not has_interval and not item.due_date:
        status = "nointerval"
    elif due_date is None and due_km is None:
        status = "unknown"
    elif (km_left is not None and km_left <= 0) or (days_left is not None and days_left <= 0):
        status = "due"
    else:
        soon_days = SOON_DAYS.get(item.kind, 30)
        if forecast is not None:  # Fahrleistung bekannt: der km-Rest zählt als voraussichtliches Datum
            soon_by_km = (forecast - ref).days <= soon_days
        else:
            soon_km = min(SOON_KM_MAX, max(SOON_KM_MIN, int((item.interval_km or 0) * 0.1)))
            soon_by_km = km_left is not None and km_left <= soon_km
        soon = soon_by_km or (days_left is not None and days_left <= soon_days)
        status = "soon" if soon else "ok"
    return ItemStatus(status, last_date, last_km, due_km, due_date, km_left, days_left, forecast, effective, from_fixed)


_ORDER = {"due": 0, "soon": 1, "ok": 2, "unknown": 3, "nointerval": 4}


def urgency_key(st: ItemStatus) -> tuple:
    eff = st.effective_date or date.max
    return (_ORDER[st.status], eff, st.km_left if st.km_left is not None else 10**9)


def plan(v: Vehicle, ref: date | None = None) -> list[tuple[ServiceItem, ItemStatus]]:
    odo, _ = current_odometer(v)
    kpd = km_per_day(v, ref)
    rows = [(i, item_status(i, odo, kpd, ref)) for i in v.items if i.active is not False]
    return sorted(rows, key=lambda r: (urgency_key(r[1]), r[0].position or 0))


# ---------- Verbrauch ----------

def consumption_segments(entries: list[FuelEntry]) -> list[dict]:
    """Verbrauch von voll zu voll. Abschnitte mit vergessener Tankung zählen nicht."""
    rows = sorted(entries, key=lambda f: (f.odometer, f.date, f.id or 0))
    out = []
    prev_full = None
    acc_l, acc_cost, broken = 0.0, 0.0, False
    for f in rows:
        if prev_full is None:
            if f.full:
                prev_full = f
            continue
        acc_l += f.liters
        acc_cost += f.total_cost or 0.0
        broken = broken or f.missed
        if f.full:
            dist = f.odometer - prev_full.odometer
            if not broken and dist > 0:
                out.append({
                    "entry_id": f.id, "date": f.date.isoformat(), "odometer": f.odometer, "distance": dist,
                    "liters": round(acc_l, 2), "l_per_100": round(acc_l / dist * 100, 2),
                    "cost_per_km": round(acc_cost / dist, 3) if acc_cost else None,
                })
            prev_full, acc_l, acc_cost, broken = f, 0.0, 0.0, False
    return out


def consumption_summary(v: Vehicle) -> dict:
    segs = consumption_segments(v.fuel_entries)
    if not segs:
        return {"last": None, "avg": None, "segments": []}
    dist = sum(s["distance"] for s in segs)
    liters = sum(s["liters"] for s in segs)
    recent = segs[-10:]
    rdist = sum(s["distance"] for s in recent)
    return {
        "last": segs[-1]["l_per_100"],
        "avg": round(liters / dist * 100, 2) if dist else None,
        "recent_avg": round(sum(s["liters"] for s in recent) / rdist * 100, 2) if rdist else None,
        "segments": segs,
    }


# ---------- Kosten ----------

def cost_rows(v: Vehicle) -> list[dict]:
    rows = [{"date": f.date, "group": "fuel", "category": "tanken", "amount": f.total_cost} for f in v.fuel_entries if f.total_cost]
    rows += [{"date": s.date, "group": "service", "category": "werkstatt", "amount": s.cost} for s in v.services if s.cost]
    rows += [{"date": e.date, "group": "expense", "category": e.category, "amount": e.amount} for e in v.expenses]
    return rows


def cost_summary(v: Vehicle, ref: date | None = None) -> dict:
    ref = ref or today()
    rows = cost_rows(v)
    start12 = ref - timedelta(days=365)
    last12 = [r for r in rows if start12 < r["date"] <= ref]
    total12 = sum(r["amount"] for r in last12)
    km12 = km_between(v, start12, ref)
    by_cat: dict[str, float] = defaultdict(float)
    for r in last12:
        by_cat[r["category"]] += r["amount"]
    month_start = ref.replace(day=1)
    return {
        "last_12_months": round(total12, 2),
        "per_month": round(total12 / 12, 2),
        "per_km": round(total12 / km12, 3) if km12 and km12 >= 500 else None,
        "km_12_months": round(km12) if km12 is not None else None,
        "this_month": round(sum(r["amount"] for r in rows if r["date"] >= month_start), 2),
        "this_year": round(sum(r["amount"] for r in rows if r["date"].year == ref.year), 2),
        "all_time": round(sum(r["amount"] for r in rows), 2),
        "by_category_12": {k: round(val, 2) for k, val in sorted(by_cat.items(), key=lambda kv: -kv[1])},
    }


def monthly_costs(v: Vehicle, months: int = 12, ref: date | None = None) -> list[dict]:
    ref = ref or today()
    keys = []
    d = ref.replace(day=1)
    for _ in range(months):
        keys.append((d.year, d.month))
        d = (d - timedelta(days=1)).replace(day=1)
    keys.reverse()
    buckets = {k: {"fuel": 0.0, "service": 0.0, "expense": 0.0} for k in keys}
    for r in cost_rows(v):
        k = (r["date"].year, r["date"].month)
        if k in buckets:
            buckets[k][r["group"]] += r["amount"]
    out = []
    for (y, m) in keys:
        b = buckets[(y, m)]
        first = date(y, m, 1)
        last = date(y, m, calendar.monthrange(y, m)[1])
        km = km_between(v, first - timedelta(days=1), min(last, ref))
        out.append({"month": f"{y}-{m:02d}", **{k: round(x, 2) for k, x in b.items()},
                    "total": round(sum(b.values()), 2), "km": round(km) if km is not None else None})
    return out


# ---------- Reifen ----------

def tire_km(ts: TireSet, odo: int | None) -> int | None:
    total, known = 0, False
    for m in ts.mounts:
        end = m.to_km if m.to_date else odo
        if m.from_km is not None and end is not None:
            total += max(0, end - m.from_km)
            known = True
    return total if known else None


def dot_date(dot: str | None) -> date | None:
    if not dot or len(dot) != 4 or not dot.isdigit():
        return None
    week, year = int(dot[:2]), 2000 + int(dot[2:])
    if not 1 <= week <= 53:
        return None
    return date.fromisocalendar(year, min(week, 52), 1)


def tire_status(ts: TireSet, odo: int | None, ref: date | None = None) -> dict:
    ref = ref or today()
    mounted = next((m for m in ts.mounts if m.to_date is None), None)
    tread = ts.treads[-1].mm if ts.treads else None
    made = dot_date(ts.dot)
    age = (ref - made).days / 365.25 if made else None
    notes, level = [], "ok"

    def bump(lvl: str):
        nonlocal level
        if _ORDER[lvl] < _ORDER[level]:
            level = lvl

    if tread is not None:
        if tread < 1.6:
            notes.append("Unter der gesetzlichen Mindestprofiltiefe von 1,6 mm")
            bump("due")
        elif ts.season in ("winter", "ganzjahr") and tread < 4:
            notes.append("Unter 4 mm verlieren Winterreifen deutlich an Haftung auf Schnee")
            bump("soon")
        elif tread < 3:
            notes.append("Unter 3 mm wird der Bremsweg auf Nässe merklich länger")
            bump("soon")
    if age is not None:
        if age >= 10:
            notes.append(f"{int(age)} Jahre alt: Austausch empfohlen")
            bump("due")
        elif age >= 6:
            notes.append(f"{int(age)} Jahre alt: Gummi härtet aus, genau prüfen")
            bump("soon")
    if mounted:
        m = ref.month
        if ts.season == "winter" and 5 <= m <= 9:
            notes.append("Winterreifen im Sommer: Bremsweg länger, Verschleiß höher")
            bump("soon")
        elif ts.season == "sommer" and (m >= 11 or m <= 3):
            notes.append("Sommerreifen im Winter: bei winterlichen Verhältnissen nicht erlaubt")
            bump("soon")
    return {
        "mounted": mounted is not None,
        "mounted_since": mounted.from_date.isoformat() if mounted else None,
        "km": tire_km(ts, odo),
        "tread_mm": tread,
        "age_years": round(age, 1) if age is not None else None,
        "status": level,
        "notes": notes,
    }


# ---------- HU-Plakette ----------

PLAKETTE_COLORS = ["orange", "blau", "gelb", "braun", "rosa", "gruen"]  # 2025, 2026, … (Zyklus von 6 Jahren)


def plakette_color(year: int) -> str:
    return PLAKETTE_COLORS[(year - 2025) % 6]
