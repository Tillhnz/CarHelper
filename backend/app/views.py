"""Zugriffsprüfung und Ausgabeformate."""
from datetime import date, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from . import access, catalog, obd
from . import services as svc
from .clock import utcnow
from .models import (
    DtcEntry,
    Expense,
    FuelEntry,
    OdometerReading,
    ServiceEvent,
    ServiceItem,
    TireSet,
    Trip,
    User,
    Vehicle,
)


def own_vehicle(db: Session, user: User, vehicle_id: int, need: str | None = None) -> Vehicle:
    """Fahrzeug, auf das der Nutzer Zugriff hat (eigen oder geteilt). need: read, write, owner;
    ohne Angabe folgt es der HTTP-Methode (siehe access.py)."""
    return access.check(user, db.get(Vehicle, vehicle_id), need)


def own(db: Session, user: User, model, obj_id: int):
    """Objekt eines eigenen Fahrzeugs (Eintrag, Planpunkt, Reifensatz …)."""
    obj = db.get(model, obj_id)
    vehicle = getattr(obj, "vehicle", None) if obj is not None else None
    if vehicle is None and obj is not None and hasattr(obj, "tire_set"):
        vehicle = obj.tire_set.vehicle
    if obj is None or vehicle is None or access.role_for(user, vehicle) is None:
        raise HTTPException(404, "Nicht gefunden")
    access.check(user, vehicle)
    return obj


def iso(d):
    return d.isoformat() if isinstance(d, (date, datetime)) else d


def utc(dt: datetime | None) -> str | None:
    return dt.isoformat() + "Z" if dt else None


def vehicle_brief(v: Vehicle, user: User | None = None) -> dict:
    odo, odo_date = svc.current_odometer(v)
    extra = {}
    if user is not None:
        role = access.role_for(user, v)
        extra = {"access": role, "shared_by": (v.user.name or v.user.email) if role != "owner" else None,
                 "shared": bool(v.shares)}
    return {**extra,
        "id": v.id, "name": v.name, "make": v.make, "model": v.model, "variant": v.variant, "body": v.body, "icon": v.icon,
        "body_label": catalog.BODIES.get(v.body, v.body), "fuel": v.fuel, "fuel_label": catalog.FUELS.get(v.fuel, v.fuel),
        "transmission": v.transmission, "year": v.year, "plate": v.plate, "sold": v.sold_date is not None,
        "odometer": odo, "odometer_date": iso(odo_date),
    }


def vehicle_full(v: Vehicle, user: User | None = None) -> dict:
    base = vehicle_brief(v, user)
    base.update({
        "first_registration": iso(v.first_registration), "vin": v.vin, "engine_code": v.engine_code,
        "power_kw": v.power_kw, "tank_liters": v.tank_liters, "purchase_date": iso(v.purchase_date),
        "purchase_price": v.purchase_price, "purchase_km": v.purchase_km, "sold_date": iso(v.sold_date),
        "sale_price": v.sale_price, "notes": v.notes, "km_per_day": _r(svc.km_per_day(v), 1),
        "obd": obd_brief(v), "ha_entities": v.ha_entities or {}, "profile": v.profile,
    })
    return base


def _r(x, n):
    return round(x, n) if x is not None else None


def item_out(item: ServiceItem, st: svc.ItemStatus) -> dict:
    return {
        "id": item.id, "key": item.key, "title": item.title, "kind": item.kind,
        "interval_km": item.interval_km, "interval_months": item.interval_months,
        "base_date": iso(item.base_date), "base_km": item.base_km, "due_date_fixed": iso(item.due_date),
        "hint": item.hint, "active": item.active is not False, "position": item.position,
        "history": len(item.links), **st.as_dict(),
    }


def service_out(e: ServiceEvent) -> dict:
    return {
        "id": e.id, "vehicle_id": e.vehicle_id, "date": iso(e.date), "odometer": e.odometer, "title": e.title,
        "workshop": e.workshop, "cost": e.cost, "note": e.note, "document_url": e.document_url,
        "items": [{"id": lk.item.id, "title": lk.item.title} for lk in e.links],
    }


def fuel_out(f: FuelEntry, segs: dict | None = None) -> dict:
    seg = (segs or {}).get(f.id)
    return {
        "id": f.id, "vehicle_id": f.vehicle_id, "date": iso(f.date), "odometer": f.odometer, "liters": f.liters,
        "total_cost": f.total_cost, "price_per_l": round(f.total_cost / f.liters, 3) if f.total_cost and f.liters else None,
        "full": f.full, "missed": f.missed, "station": f.station, "note": f.note,
        "l_per_100": seg["l_per_100"] if seg else None, "distance": seg["distance"] if seg else None,
    }


def expense_out(e: Expense) -> dict:
    return {
        "id": e.id, "vehicle_id": e.vehicle_id, "date": iso(e.date), "category": e.category,
        "category_label": catalog.EXPENSE_CATEGORIES.get(e.category, e.category), "amount": e.amount,
        "odometer": e.odometer, "note": e.note, "document_url": e.document_url,
    }


def reading_out(r: OdometerReading) -> dict:
    return {"id": r.id, "vehicle_id": r.vehicle_id, "date": iso(r.date), "km": r.km, "source": r.source, "note": r.note}


def dtc_out(d: DtcEntry) -> dict:
    info = catalog.describe_dtc(d.code)
    return {
        "id": d.id, "vehicle_id": d.vehicle_id, "date": iso(d.date), "code": d.code,
        "description": d.description or info["description"], "module": d.module, "status": d.status,
        "source": d.source, "odometer": d.odometer, "note": d.note, "info": info,
    }


def tire_out(t: TireSet, odo: int | None) -> dict:
    return {
        "id": t.id, "vehicle_id": t.vehicle_id, "name": t.name, "season": t.season, "brand": t.brand,
        "model": t.model, "size": t.size, "dot": t.dot, "on_rims": bool(t.on_rims), "storage": t.storage,
        "retired": bool(t.retired), "note": t.note,
        "mounts": [{"id": m.id, "from_date": iso(m.from_date), "from_km": m.from_km, "to_date": iso(m.to_date),
                    "to_km": m.to_km} for m in t.mounts],
        "treads": [{"id": x.id, "date": iso(x.date), "mm": x.mm} for x in t.treads],
        **svc.tire_status(t, odo),
    }


def trip_out(t: Trip) -> dict:
    dur = (t.end_ts - t.start_ts).total_seconds()
    return {
        "id": t.id, "vehicle_id": t.vehicle_id, "start": utc(t.start_ts), "end": utc(t.end_ts),
        "duration_s": int(dur), "distance_km": round(t.distance_km, 1), "start_km": _r(t.start_km, 0),
        "end_km": _r(t.end_km, 0), "max_speed": _r(t.max_speed, 0),
        "avg_speed": round(t.distance_km / dur * 3600, 0) if dur > 60 else None,
        "purpose": t.purpose, "note": t.note, "source": t.source,
        "running": utcnow() - t.end_ts < obd.TRIP_GAP,
    }


def obd_brief(v: Vehicle) -> dict:
    latest = v.obd_latest or None
    seen = v.obd_last_seen
    online = bool(seen and utcnow() - seen < timedelta(minutes=10))
    return {
        "configured": bool(v.obd_token_hash), "token_hint": v.obd_token_hint, "last_seen": utc(seen),
        "online": online, "latest": latest, "battery": obd.battery_state(latest) if latest else None,
        "running": bool(online and latest and obd.engine_running(latest)),
    }
