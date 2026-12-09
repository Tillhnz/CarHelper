"""Fahrtenbuch und Heatmaps.

Fahrten entstehen automatisch aus OBD- oder Home-Assistant-Daten (obd.py) oder werden von Hand eingetragen.
Hier: Spur und Start-/Zielpunkt mitschreiben, Orte zuordnen (eigene Orte zuerst, auf Wunsch Adressen über
OpenStreetMap), Fahrten zusammenlegen, Änderungen protokollieren, Export und die Daten für beide Heatmaps.
"""
from __future__ import annotations

import csv
import io
import logging
import threading
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import services as svc
from .clock import utcnow
from .config import settings
from .models import ObdSample, Place, Trip, TripChange, User, Vehicle

log = logging.getLogger("carhelper.logbook")

TRACK_STEP_KM = 0.08      # neuen Spurpunkt erst nach 80 m
TRACK_MAX = 3000          # danach wird die Spur ausgedünnt
LOCK_DAYS = 7             # Änderungen nach dieser Frist werden protokolliert
PURPOSES = {"privat": "Privat", "beruflich": "Beruflich", "arbeitsweg": "Arbeitsweg"}


def tz() -> ZoneInfo:
    return ZoneInfo(settings.timezone)


def local(ts: datetime) -> datetime:
    return ts.replace(tzinfo=ZoneInfo("UTC")).astimezone(tz())


def to_utc(day: date, hm: str) -> datetime:
    h, m = (int(x) for x in hm.split(":")[:2])
    loc = datetime(day.year, day.month, day.day, h, m, tzinfo=tz())
    return loc.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


def _hav(lat1, lon1, lat2, lon2) -> float:
    from .obd import haversine_km
    return haversine_km(lat1, lon1, lat2, lon2)


# ---------- Spur mitschreiben (aus obd._track_trip) ----------

def record_point(trip: Trip, lat: float | None, lon: float | None) -> None:
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return
    if trip.start_lat is None:
        trip.start_lat, trip.start_lon = lat, lon
    trip.end_lat, trip.end_lon = lat, lon
    pts = list(trip.track or [])
    if pts and _hav(pts[-1][0], pts[-1][1], lat, lon) < TRACK_STEP_KM:
        return
    pts.append([round(lat, 5), round(lon, 5)])
    if len(pts) > TRACK_MAX:
        pts = pts[::2] + ([pts[-1]] if len(pts) % 2 == 0 else [])
    trip.track = pts  # neu zuweisen, damit die Änderung gespeichert wird


def backfill_track(db: Session, trip: Trip) -> bool:
    """Ältere Fahrten haben noch keine Spur: aus den gespeicherten Messpunkten nachbauen (solange es sie gibt)."""
    if trip.track or trip.source != "obd":
        return False
    rows = db.scalars(select(ObdSample).where(ObdSample.vehicle_id == trip.vehicle_id, ObdSample.ts >= trip.start_ts,
                                              ObdSample.ts <= trip.end_ts).order_by(ObdSample.ts)).all()
    for r in rows:
        record_point(trip, (r.data or {}).get("lat"), (r.data or {}).get("lon"))
    return bool(trip.track)


# ---------- Orte ----------

def match_place(places: list[Place], lat: float | None, lon: float | None) -> Place | None:
    if lat is None or lon is None:
        return None
    best, best_d = None, None
    for p in places:
        d = _hav(lat, lon, p.lat, p.lon) * 1000
        if d <= (p.radius_m or 150) and (best_d is None or d < best_d):
            best, best_d = p, d
    return best


_geo_lock = threading.Lock()
_geo_last = [0.0]
_geo_cache: dict[tuple, str | None] = {}


def reverse_geocode(lat: float, lon: float) -> str | None:
    """Adresse über Nominatim (OpenStreetMap). Höchstens eine Anfrage pro Sekunde, Ergebnisse werden gemerkt."""
    key = (round(lat, 4), round(lon, 4))
    if key in _geo_cache:
        return _geo_cache[key]
    with _geo_lock:
        wait = 1.1 - (time.monotonic() - _geo_last[0])
        if wait > 0:
            time.sleep(wait)
        _geo_last[0] = time.monotonic()
        try:
            r = httpx.get("https://nominatim.openstreetmap.org/reverse",
                          params={"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 18, "addressdetails": 1},
                          headers={"User-Agent": "CarHelper (selbst gehostet; github.com/Tillhnz/CarHelper)",
                                   "Accept-Language": "de"}, timeout=10)
            r.raise_for_status()
            a = r.json().get("address", {})
        except Exception as e:  # Netz weg oder gedrosselt: später erneut
            log.info("Adresse nicht ermittelt: %s", e.__class__.__name__)
            return None
    street = " ".join(x for x in (a.get("road") or a.get("pedestrian") or a.get("path"), a.get("house_number")) if x)
    town = a.get("city") or a.get("town") or a.get("village") or a.get("municipality") or a.get("county")
    text = ", ".join(x for x in (street, " ".join(y for y in (a.get("postcode"), town) if y)) if x) or None
    if len(_geo_cache) > 5000:
        _geo_cache.clear()
    _geo_cache[key] = text
    return text


def label_trips(db: Session, user: User, limit: int = 30) -> int:
    """Abgeschlossene Fahrten ohne Adresse beschriften. Läuft im Hintergrund, nur wenn eingeschaltet."""
    if not user.geocode:
        return 0
    cutoff = utcnow() - timedelta(minutes=6)
    vids = [v.id for v in user.vehicles]
    if not vids:
        return 0
    trips = db.scalars(select(Trip).where(Trip.vehicle_id.in_(vids), Trip.geocoded.is_not(True), Trip.end_ts < cutoff,
                                          Trip.start_lat.is_not(None)).order_by(Trip.start_ts.desc()).limit(limit)).all()
    n = 0
    for t in trips:
        if not t.start_place:
            t.start_place = reverse_geocode(t.start_lat, t.start_lon)
        if not t.end_place and t.end_lat is not None:
            t.end_place = reverse_geocode(t.end_lat, t.end_lon)
        t.geocoded = True
        n += 1
    db.commit()
    return n


# ---------- Ausgabe ----------

def _fmt(x) -> str | None:
    if x is None:
        return None
    if isinstance(x, float):
        return f"{x:.1f}"
    if isinstance(x, datetime):
        return local(x).strftime("%d.%m.%Y %H:%M")
    return str(x)[:300]


def trip_row(t: Trip, places: list[Place]) -> dict:
    sp = match_place(places, t.start_lat, t.start_lon)
    ep = match_place(places, t.end_lat, t.end_lon)
    dur = (t.end_ts - t.start_ts).total_seconds()
    suggested = None
    if not t.purpose:
        suggested = (ep.purpose if ep and ep.purpose else None) or (sp.purpose if sp and sp.purpose else None)
    return {
        "id": t.id, "vehicle_id": t.vehicle_id, "start": local(t.start_ts).isoformat(), "end": local(t.end_ts).isoformat(),
        "duration_s": int(dur), "distance_km": round(t.distance_km or 0, 1),
        "start_km": round(t.start_km) if t.start_km is not None else None,
        "end_km": round(t.end_km) if t.end_km is not None else None,
        "start_place": sp.name if sp else t.start_place, "end_place": ep.name if ep else t.end_place,
        "start_address": t.start_place, "end_address": t.end_place,
        "start_point": [t.start_lat, t.start_lon] if t.start_lat is not None else None,
        "end_point": [t.end_lat, t.end_lon] if t.end_lat is not None else None,
        "purpose": t.purpose, "suggested_purpose": suggested, "note": t.note, "partner": t.partner, "driver": t.driver,
        "source": t.source, "max_speed": round(t.max_speed) if t.max_speed else None,
        "has_track": bool(t.track), "running": t.source == "obd" and utcnow() - t.end_ts < timedelta(minutes=5),
        "locked": utcnow() - t.end_ts > timedelta(days=LOCK_DAYS),
        "changes": [{"ts": local(c.ts).isoformat(), "field": c.field, "old": c.old, "new": c.new} for c in t.changes],
    }


def trips_in(db: Session, v: Vehicle, start: datetime | None, end: datetime | None) -> list[Trip]:
    q = select(Trip).where(Trip.vehicle_id == v.id, (Trip.samples >= 2) | (Trip.source != "obd"))
    if start:
        q = q.where(Trip.start_ts >= start)
    if end:
        q = q.where(Trip.start_ts < end)
    return list(db.scalars(q.order_by(Trip.start_ts)).all())


def period(year: int | None, month: int | None) -> tuple[datetime | None, datetime | None]:
    if not year:
        return None, None
    if month:
        a = date(year, month, 1)
        b = date(year + (month == 12), month % 12 + 1, 1)
    else:
        a, b = date(year, 1, 1), date(year + 1, 1, 1)
    return to_utc(a, "00:00"), to_utc(b, "00:00")


def totals(rows: list[dict]) -> dict:
    out = {k: 0.0 for k in (*PURPOSES, "offen")}
    for r in rows:
        out[r["purpose"] or "offen"] += r["distance_km"]
    return {k: round(v, 1) for k, v in out.items()}


# ---------- Ändern ----------

EDITABLE = ("purpose", "note", "partner", "driver", "start_place", "end_place", "start_km", "end_km")


def apply_changes(t: Trip, data: dict) -> None:
    late = utcnow() - t.end_ts > timedelta(days=LOCK_DAYS)
    for k, new in data.items():
        if k not in EDITABLE:
            continue
        old = getattr(t, k)
        if k in ("start_km", "end_km") and old is not None and new is not None and abs(old - new) < 0.5:
            continue
        if old == new or (old in (None, "") and new in (None, "")):
            continue
        # Kilometer immer, alles andere nach Ablauf der Frist protokollieren
        if late or k in ("start_km", "end_km") and t.source == "obd":
            t.changes.append(TripChange(field=k, old=_fmt(old), new=_fmt(new)))
        setattr(t, k, new)
    if t.start_km is not None and t.end_km is not None:
        t.distance_km = max(0.0, t.end_km - t.start_km)


def merge_next(db: Session, t: Trip) -> Trip | None:
    nxt = db.scalar(select(Trip).where(Trip.vehicle_id == t.vehicle_id, Trip.start_ts > t.start_ts, Trip.id != t.id)
                    .order_by(Trip.start_ts).limit(1))
    if nxt is None:
        return None
    t.changes.append(TripChange(field="merge", old=f"Ende {_fmt(t.end_ts)}", new=f"mit Fahrt ab {_fmt(nxt.start_ts)} zusammengelegt"))
    t.end_ts = max(t.end_ts, nxt.end_ts)
    t.end_km = nxt.end_km if nxt.end_km is not None else t.end_km
    t.end_lat, t.end_lon = (nxt.end_lat, nxt.end_lon) if nxt.end_lat is not None else (t.end_lat, t.end_lon)
    t.end_place = nxt.end_place or t.end_place
    if t.start_km is not None and t.end_km is not None:
        t.distance_km = max(0.0, t.end_km - t.start_km)
    else:
        t.distance_km = (t.distance_km or 0) + (nxt.distance_km or 0)
    t.max_speed = max(t.max_speed or 0, nxt.max_speed or 0) or None
    t.samples = (t.samples or 0) + (nxt.samples or 0)
    t.track = (t.track or []) + (nxt.track or []) or None
    t.purpose = t.purpose or nxt.purpose
    t.note = t.note or nxt.note
    t.partner = t.partner or nxt.partner
    db.delete(nxt)
    return t


# ---------- Export ----------

def csv_export(rows: list[dict], vehicle: Vehicle) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["Fahrzeug", vehicle.name, vehicle.plate or ""])
    w.writerow(["Datum", "Beginn", "Ende", "km Beginn", "km Ende", "Strecke km", "Start", "Ziel", "Zweck", "Reisezweck",
                "Geschäftspartner", "Fahrer", "Erfasst", "Nachträgliche Änderungen"])
    for r in rows:
        s, e = datetime.fromisoformat(r["start"]), datetime.fromisoformat(r["end"])
        changes = " | ".join(f"{c['ts'][:16].replace('T', ' ')} {c['field']}: {c['old'] or '–'} → {c['new'] or '–'}"
                             for c in r["changes"])
        w.writerow([s.strftime("%d.%m.%Y"), s.strftime("%H:%M"), e.strftime("%H:%M"), r["start_km"] or "", r["end_km"] or "",
                    str(r["distance_km"]).replace(".", ","), r["start_address"] or r["start_place"] or "",
                    r["end_address"] or r["end_place"] or "", PURPOSES.get(r["purpose"], "offen"), r["note"] or "",
                    r["partner"] or "", r["driver"] or "", {"obd": "automatisch", "ha": "automatisch"}.get(r["source"], "von Hand"),
                    changes])
    return "﻿" + buf.getvalue()  # BOM: Excel erkennt UTF-8


# ---------- Heatmaps ----------

GRID = 2000  # 1/2000 Grad ≈ 55 m


def heat_points(db: Session, v: Vehicle, days: int) -> dict:
    since = utcnow() - timedelta(days=days) if days else None
    trips = trips_in(db, v, since, None)
    changed = False
    cells: dict[tuple, int] = defaultdict(int)
    for t in trips:
        if not t.track:
            changed |= backfill_track(db, t)
        for lat, lon in t.track or []:
            cells[(round(lat * GRID), round(lon * GRID))] += 1
    if changed:
        db.commit()
    pts = sorted(cells.items(), key=lambda kv: -kv[1])[:20000]
    top = pts[0][1] if pts else 1
    out = [[k[0] / GRID, k[1] / GRID, round(c / top, 3)] for k, c in pts]
    bounds = None
    if out:
        lats, lons = [p[0] for p in out], [p[1] for p in out]
        bounds = [[min(lats), min(lons)], [max(lats), max(lons)]]
    return {"points": out, "bounds": bounds, "trips": sum(1 for t in trips if t.track)}


def km_per_day(db: Session, v: Vehicle, days: int = 371) -> dict:
    """km je Kalendertag. Mit Fahrten exakt, sonst aus den Kilometerständen gleichmäßig verteilt (geschätzt)."""
    end = svc.today()
    start = end - timedelta(days=days - 1)
    trips = trips_in(db, v, to_utc(start, "00:00"), None)
    out: dict[str, float] = defaultdict(float)
    if trips:
        for t in trips:
            out[local(t.start_ts).date().isoformat()] += t.distance_km or 0
        return {"days": {k: round(x, 1) for k, x in out.items()}, "estimated": False, "start": start.isoformat(), "end": end.isoformat()}
    pts = sorted(svc.odometer_points(v))
    for (d1, k1), (d2, k2) in zip(pts, pts[1:]):
        span = (d2 - d1).days
        if span <= 0 or k2 <= k1 or d2 < start:
            continue
        per = (k2 - k1) / span
        for i in range(1, span + 1):
            d = d1 + timedelta(days=i)
            if start <= d <= end:
                out[d.isoformat()] += per
    return {"days": {k: round(x, 1) for k, x in out.items()}, "estimated": True, "start": start.isoformat(), "end": end.isoformat()}
