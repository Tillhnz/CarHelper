"""OBD-Messpunkte annehmen: Formate erkennen, Namen vereinheitlichen, Fahrten erkennen, Batterie überwachen."""
from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .clock import utcnow
from . import logbook
from .models import ObdSample, OdometerReading, Trip, Vehicle

TRIP_GAP = timedelta(minutes=5)
MAX_STEP_S = 60  # längere Lücken zwischen zwei Messpunkten werden nicht als Strecke integriert
MIN_INTERVAL = timedelta(seconds=1)
BATTERY_SOON, BATTERY_LOW = 12.2, 11.9

# Normierter Name -> Schreibweisen, wie Geräte sie liefern (klein, ohne Sonderzeichen)
ALIASES = {
    "speed_kmh": ["speed", "vehiclespeed", "vss", "spd", "kmh", "speedkmh", "vehspeed"],
    "rpm": ["rpm", "enginerpm", "enginespeed", "engrpm"],
    "coolant_c": ["coolant", "coolanttemp", "coolanttmp", "ect", "enginecoolanttemp", "enginecoolanttemperature", "coolanttemperature"],
    "battery_v": ["battery", "batteryvoltage", "battvolt", "battvoltage", "batt", "voltage", "vbat", "vbatt",
                  "controlmodulevoltage", "12v", "battery12v", "auxbattery", "batteryv"],
    "running": ["running", "ignition", "engineon", "driving", "zuendung"],
    "odometer_km": ["odometer", "odo", "mileage", "kmstand", "odometerkm", "totaldistance"],
    "fuel_pct": ["fuel", "fuellevel", "fueltanklevel", "fueltank", "fuelpct", "fuellevelinput"],
    "ambient_c": ["ambient", "ambienttemp", "ambientairtemp", "ambienttemperature", "outsidetemp"],
    "intake_c": ["intaketemp", "iat", "intakeairtemp"],
    "load_pct": ["load", "engineload", "calculatedengineload"],
    "lat": ["lat", "latitude", "gpslat"],
    "lon": ["lon", "lng", "longitude", "gpslon", "gpslng"],
}
_LOOKUP = {alias: name for name, aliases in ALIASES.items() for alias in aliases}
_KEY = re.compile(r"[^a-z0-9]")
MAX_EXTRA = 40


def new_token() -> str:
    return "ch_" + secrets.token_urlsafe(24)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.replace(",", "."))
        except ValueError:
            return None
    return None


def normalize(values: dict) -> dict:
    """Bekannte Werte auf feste Namen, übrige Zahlenwerte unter ihrem bereinigten Namen (begrenzt)."""
    out: dict[str, float] = {}
    extra = 0
    for raw_key, raw_val in values.items():
        if isinstance(raw_val, dict):  # manche Geräte liefern {"value": 12.4, "unit": "V"}
            raw_val = raw_val.get("value")
        val = _num(raw_val)
        if val is None or val != val:  # NaN
            continue
        key = _KEY.sub("", str(raw_key).lower())
        name = _LOOKUP.get(key)
        if name:
            out.setdefault(name, val)
        elif extra < MAX_EXTRA and key:
            out.setdefault("x_" + key[:40], val)
            extra += 1
    return out


def _parse_ts(v) -> datetime | None:
    if v is None:
        return None
    try:
        if isinstance(v, (int, float)):
            sec = v / 1000 if v > 1e11 else v
            return datetime.fromtimestamp(sec, tz=timezone.utc).replace(tzinfo=None)
        dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt
    except (ValueError, OverflowError, OSError):
        return None


def parse_payload(body) -> list[tuple[datetime | None, dict]]:
    """Erkennt WiCAN (autopid_data), {"ts", "values"} und flache Objekte, einzeln oder als Liste."""
    items = body if isinstance(body, list) else [body]
    out = []
    for it in items[:500]:
        if not isinstance(it, dict):
            continue
        ts = _parse_ts(it.get("ts") or it.get("timestamp") or it.get("time"))
        if isinstance(it.get("autopid_data"), dict):
            values = it["autopid_data"]
        elif isinstance(it.get("values"), dict):
            values = it["values"]
        else:
            values = {k: v for k, v in it.items() if k not in ("ts", "timestamp", "time", "config", "status")}
        data = normalize(values)
        if data:
            out.append((ts, data))
    return out


def engine_running(d: dict) -> bool:
    return (d.get("rpm") or 0) > 300 or (d.get("speed_kmh") or 0) > 0 or d.get("running") == 1


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    from math import asin, cos, radians, sin, sqrt
    p1, p2 = radians(lat1), radians(lat2)
    a = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin(radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(a))


REFUEL_JUMP = 15  # Prozentpunkte Füllstand, ab denen ein Anstieg als Tanken zählt


def battery_state(d: dict | None) -> str | None:
    """Ruhespannung bewerten. Bei laufendem Motor lädt die Lichtmaschine, dann sagt der Wert nichts."""
    if not d or d.get("battery_v") is None or engine_running(d):
        return None
    v = d["battery_v"]
    return "due" if v < BATTERY_LOW else "soon" if v < BATTERY_SOON else "ok"


def _open_trip(db: Session, vehicle: Vehicle) -> Trip | None:
    return db.scalar(select(Trip).where(Trip.vehicle_id == vehicle.id, Trip.source == "obd")
                     .order_by(Trip.end_ts.desc()).limit(1))


def _track_trip(db: Session, vehicle: Vehicle, ts: datetime, d: dict, prev_ts: datetime | None, prev: dict | None):
    if not engine_running(d):
        return
    trip = _open_trip(db, vehicle)
    odo = d.get("odometer_km")
    speed = d.get("speed_kmh") or 0.0
    if trip is None or ts - trip.end_ts > TRIP_GAP or ts < trip.start_ts:
        trip = Trip(vehicle_id=vehicle.id, start_ts=ts, end_ts=ts, start_km=odo, end_km=odo,
                    distance_km=0.0, max_speed=speed, samples=1, source="obd")
        logbook.record_point(trip, d.get("lat"), d.get("lon"))
        db.add(trip)
        db.flush()  # die Sitzung spült nicht selbst; der nächste Messpunkt muss die Fahrt finden
        return
    if ts <= trip.end_ts:
        return
    step = (ts - trip.end_ts).total_seconds()
    if odo is not None and trip.start_km is not None:
        trip.end_km = odo
        trip.distance_km = max(0.0, odo - trip.start_km)
    else:
        if trip.start_km is None and odo is not None:
            trip.start_km = odo - trip.distance_km
            trip.end_km = odo
        elif "speed_kmh" not in d and d.get("lat") is not None and (prev or {}).get("lat") is not None:
            hop = haversine_km(prev["lat"], prev["lon"], d["lat"], d["lon"])
            if hop < 50:  # Sprünge durch schlechten Empfang ignorieren
                trip.distance_km += hop
        elif step <= MAX_STEP_S:
            prev_speed = (prev or {}).get("speed_kmh") if prev_ts == trip.end_ts else None
            avg = (speed + prev_speed) / 2 if prev_speed is not None else speed
            trip.distance_km += avg * step / 3600
    trip.end_ts = ts
    trip.max_speed = max(trip.max_speed or 0.0, speed)
    trip.samples += 1
    logbook.record_point(trip, d.get("lat"), d.get("lon"))


def ingest(db: Session, vehicle: Vehicle, body, now: datetime | None = None, source: str = "obd") -> dict:
    now = now or utcnow()
    points = parse_payload(body)
    stored = skipped = 0
    last_ts = vehicle.obd_last_seen
    last_data = dict(vehicle.obd_latest or {})
    for ts, data in sorted(points, key=lambda p: p[0] or now):
        ts = ts or now
        if ts > now + timedelta(minutes=5):  # Uhr des Geräts falsch: Empfangszeit nehmen
            ts = now
        if last_ts and timedelta(0) <= ts - last_ts < MIN_INTERVAL:
            skipped += 1
            continue
        db.add(ObdSample(vehicle_id=vehicle.id, ts=ts, data=data))
        _track_trip(db, vehicle, ts, data, last_ts, last_data)
        before, after = last_data.get("fuel_pct"), data.get("fuel_pct")
        if before is not None and after is not None and after - before >= REFUEL_JUMP and (last_ts is None or ts >= last_ts):
            try:
                _refuel(db, vehicle, ts, before, after, {**last_data, **data}, source)
            except Exception:  # Tankerkennung ist ein Komfort und darf den Empfang nie stören
                import logging
                logging.getLogger("carhelper.obd").exception("Tankerkennung")
        if last_ts is None or ts >= last_ts:
            merged = {**last_data, **data} if last_ts and ts - last_ts < TRIP_GAP else dict(data)
            last_ts, last_data = ts, merged
        stored += 1
    if stored:
        vehicle.obd_last_seen = last_ts
        vehicle.obd_latest = last_data
        odo = last_data.get("odometer_km")
        if odo is not None:
            _daily_reading(db, vehicle, last_ts.date(), int(odo))
    db.commit()
    return {"stored": stored, "skipped": skipped}


def _daily_reading(db: Session, vehicle: Vehicle, day, km: int) -> None:
    r = db.scalar(select(OdometerReading).where(OdometerReading.vehicle_id == vehicle.id,
                                                OdometerReading.source == "obd", OdometerReading.date == day))
    if r is None:
        db.add(OdometerReading(vehicle_id=vehicle.id, date=day, km=km, source="obd"))
    elif km > r.km:
        r.km = km


def prune(db: Session, days: int) -> int:
    cutoff = utcnow() - timedelta(days=days)
    res = db.execute(delete(ObdSample).where(ObdSample.ts < cutoff))
    db.commit()
    return res.rowcount or 0


def _refuel(db: Session, vehicle: Vehicle, ts: datetime, before: float, after: float, d: dict, source: str) -> None:
    """Füllstand ist deutlich gestiegen: Tankung als Vorschlag anlegen, Menge geschätzt, Preis von Tankerkönig."""
    from . import inbox, services as svc
    from .integrations import tankerkoenig
    user = vehicle.user
    notes = []
    liters = round(vehicle.tank_liters * (after - before) / 100, 1) if vehicle.tank_liters else None
    if liters is None:
        notes.append("Tankinhalt fehlt in den Fahrzeugdaten, Menge unbekannt")
    else:
        notes.append("Menge aus dem Füllstand geschätzt")
    odo = d.get("odometer_km")
    if odo is None:
        known, when = svc.current_odometer(vehicle)
        odo = known if when and (ts.date() - when).days <= 1 else None
    if odo is None:
        notes.append("Kilometerstand fehlt")
    data = {"date": ts.date().isoformat(), "odometer": int(odo) if odo is not None else None, "liters": liters,
            "full": after >= 95, "estimated": True, "level_before": round(before), "level_after": round(after)}
    if user.tk_key and d.get("lat") is not None and d.get("lon") is not None:
        try:
            st = tankerkoenig.nearest(user.tk_key, d["lat"], d["lon"], tankerkoenig.fuel_type(vehicle.fuel))
            if st:
                data["station"], data["price_per_l"] = st["station"], st["price"]
                if liters:
                    data["total_cost"] = round(liters * st["price"], 2)
                notes.append("Preis von Tankerkönig")
        except tankerkoenig.TKError as e:
            notes.append(str(e))
    inbox.add(db, user, kind="fuel", source=source, data=data, notes=notes, vehicle=vehicle, certain=True,
              happened_at=ts, external_id=f"{source}-refuel:{vehicle.id}:{ts.isoformat()}")
