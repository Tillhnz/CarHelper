"""Einträge: Werkstatt/Wartung, Tanken, Kosten, Kilometerstand, Fehlercodes – und das Logbuch über alles."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import access, catalog
from .. import services as svc
from ..database import get_db
from ..models import (
    DtcEntry,
    Expense,
    FuelEntry,
    OdometerReading,
    ServiceEvent,
    ServiceItem,
    ServiceLink,
    User,
    Vehicle,
)
from ..schemas import DtcIn, ExpenseIn, FuelIn, ReadingIn, ServiceIn
from ..security import current_user
from ..views import (
    dtc_out,
    expense_out,
    fuel_out,
    iso,
    own,
    own_vehicle,
    reading_out,
    service_out,
)

router = APIRouter(prefix="/api", tags=["entries"])


def _touch(user: User, v: Vehicle) -> None:
    user.last_vehicle_id = v.id


def _odo_warning(v: Vehicle, d, km: int | None, exclude=None) -> str | None:
    """Hinweis, wenn ein neuer Stand niedriger ist als ein früherer (Tippfehler?)."""
    if km is None:
        return None
    earlier = [p for p in svc.odometer_points(v) if p[0] <= d and p != exclude]
    if earlier and km < max(p[1] for p in earlier):
        top = max(p[1] for p in earlier)
        return f"Der Kilometerstand ist niedriger als ein früherer Eintrag ({top:,} km).".replace(",", ".")
    return None


# ---------- Werkstatt / Wartung ----------

def _set_links(db: Session, v: Vehicle, ev: ServiceEvent, item_ids: list[int]) -> None:
    valid = {i.id for i in v.items}
    bad = [i for i in item_ids if i not in valid]
    if bad:
        raise HTTPException(422, "Ein Wartungspunkt gehört nicht zu diesem Fahrzeug.")
    for lk in list(ev.links):
        db.delete(lk)
    db.flush()
    for iid in dict.fromkeys(item_ids):
        db.add(ServiceLink(event_id=ev.id, item_id=iid))
        item = db.get(ServiceItem, iid)
        item.notified_status = None


@router.get("/vehicles/{vid}/services")
def list_services(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    return [service_out(s) for s in sorted(v.services, key=lambda s: (s.date, s.id), reverse=True)]


@router.post("/vehicles/{vid}/services", status_code=201)
def create_service(vid: int, data: ServiceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    warn = _odo_warning(v, data.date, data.odometer)
    ev = ServiceEvent(vehicle_id=v.id, **data.model_dump(exclude={"item_ids"}))
    db.add(ev)
    db.flush()
    _set_links(db, v, ev, data.item_ids)
    _touch(user, v)
    db.commit()
    db.refresh(ev)
    return {**service_out(ev), "warning": warn}


@router.put("/services/{eid}")
def update_service(eid: int, data: ServiceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ev = own(db, user, ServiceEvent, eid)
    for k, val in data.model_dump(exclude={"item_ids"}).items():
        setattr(ev, k, val)
    _set_links(db, ev.vehicle, ev, data.item_ids)
    db.commit()
    db.refresh(ev)
    return service_out(ev)


@router.delete("/services/{eid}", status_code=204)
def delete_service(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own(db, user, ServiceEvent, eid))
    db.commit()


# ---------- Tanken ----------

@router.get("/vehicles/{vid}/fuel")
def list_fuel(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    segs = {s["entry_id"]: s for s in svc.consumption_segments(v.fuel_entries)}
    rows = sorted(v.fuel_entries, key=lambda f: (f.date, f.odometer), reverse=True)
    return {"entries": [fuel_out(f, segs) for f in rows], "summary": {
        k: val for k, val in svc.consumption_summary(v).items() if k != "segments"}}


@router.post("/vehicles/{vid}/fuel", status_code=201)
def create_fuel(vid: int, data: FuelIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    warn = _odo_warning(v, data.date, data.odometer)
    f = FuelEntry(vehicle_id=v.id, **data.model_dump())
    db.add(f)
    _touch(user, v)
    db.commit()
    db.refresh(v)
    segs = {s["entry_id"]: s for s in svc.consumption_segments(v.fuel_entries)}
    return {**fuel_out(f, segs), "warning": warn}


@router.put("/fuel/{fid}")
def update_fuel(fid: int, data: FuelIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    f = own(db, user, FuelEntry, fid)
    for k, val in data.model_dump().items():
        setattr(f, k, val)
    db.commit()
    segs = {s["entry_id"]: s for s in svc.consumption_segments(f.vehicle.fuel_entries)}
    return fuel_out(f, segs)


@router.delete("/fuel/{fid}", status_code=204)
def delete_fuel(fid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own(db, user, FuelEntry, fid))
    db.commit()


# ---------- Kosten ----------

@router.get("/vehicles/{vid}/expenses")
def list_expenses(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    return [expense_out(e) for e in sorted(v.expenses, key=lambda e: (e.date, e.id), reverse=True)]


@router.post("/vehicles/{vid}/expenses", status_code=201)
def create_expense(vid: int, data: ExpenseIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    e = Expense(vehicle_id=v.id, **data.model_dump())
    db.add(e)
    _touch(user, v)
    db.commit()
    return expense_out(e)


@router.put("/expenses/{eid}")
def update_expense(eid: int, data: ExpenseIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    e = own(db, user, Expense, eid)
    for k, val in data.model_dump().items():
        setattr(e, k, val)
    db.commit()
    return expense_out(e)


@router.delete("/expenses/{eid}", status_code=204)
def delete_expense(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own(db, user, Expense, eid))
    db.commit()


# ---------- Kilometerstand ----------

@router.get("/vehicles/{vid}/readings")
def list_readings(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    return [reading_out(r) for r in sorted(v.readings, key=lambda r: (r.date, r.km), reverse=True)]


@router.post("/vehicles/{vid}/readings", status_code=201)
def create_reading(vid: int, data: ReadingIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    warn = _odo_warning(v, data.date, data.km)
    r = OdometerReading(vehicle_id=v.id, source="manual", **data.model_dump())
    db.add(r)
    _touch(user, v)
    db.commit()
    return {**reading_out(r), "warning": warn}


@router.delete("/readings/{rid}", status_code=204)
def delete_reading(rid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own(db, user, OdometerReading, rid))
    db.commit()


# ---------- Fehlercodes ----------

@router.get("/vehicles/{vid}/dtcs")
def list_dtcs(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    order = {"open": 0, "ignored": 1, "fixed": 2}
    return [dtc_out(d) for d in sorted(v.dtcs, key=lambda d: (order.get(d.status, 3), -d.date.toordinal()))]


@router.post("/vehicles/{vid}/dtcs", status_code=201)
def create_dtc(vid: int, data: DtcIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    d = DtcEntry(vehicle_id=v.id, **{**data.model_dump(), "code": data.code.strip().upper()})
    db.add(d)
    _touch(user, v)
    db.commit()
    return dtc_out(d)


@router.put("/dtcs/{did}")
def update_dtc(did: int, data: DtcIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = own(db, user, DtcEntry, did)
    for k, val in data.model_dump().items():
        setattr(d, k, val)
    d.code = d.code.strip().upper()
    db.commit()
    return dtc_out(d)


@router.delete("/dtcs/{did}", status_code=204)
def delete_dtc(did: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own(db, user, DtcEntry, did))
    db.commit()


# ---------- Logbuch ----------

@router.get("/log")
def logbook(vehicle_id: int | None = None, type: str | None = None, limit: int = 200,
            user: User = Depends(current_user), db: Session = Depends(get_db)):
    vehicles = [own_vehicle(db, user, vehicle_id)] if vehicle_id else list(access.vehicles_for(user))
    rows = []
    for v in vehicles:
        segs = {s["entry_id"]: s for s in svc.consumption_segments(v.fuel_entries)}
        base = {"vehicle_id": v.id, "vehicle_name": v.name, "plate": v.plate}
        for f in v.fuel_entries:
            seg = segs.get(f.id)
            detail = f"{seg['l_per_100']:.1f} l/100 km".replace(".", ",") if seg else ("Teilbetankung" if not f.full else None)
            rows.append({**base, "type": "fuel", "id": f.id, "date": f.date, "odometer": f.odometer,
                         "title": f"{f.liters:.2f} l".replace(".", ","), "amount": f.total_cost, "detail": detail,
                         "sub": f.station})
        for s in v.services:
            rows.append({**base, "type": "service", "id": s.id, "date": s.date, "odometer": s.odometer,
                         "title": s.title, "amount": s.cost, "detail": ", ".join(lk.item.title for lk in s.links) or None,
                         "sub": s.workshop})
        for e in v.expenses:
            rows.append({**base, "type": "expense", "id": e.id, "date": e.date, "odometer": e.odometer,
                         "title": catalog.EXPENSE_CATEGORIES.get(e.category, e.category), "amount": e.amount,
                         "detail": e.note, "sub": None})
        for r in v.readings:
            if r.source == "manual":
                rows.append({**base, "type": "reading", "id": r.id, "date": r.date, "odometer": r.km,
                             "title": "Kilometerstand", "amount": None, "detail": r.note, "sub": None})
        for d in v.dtcs:
            rows.append({**base, "type": "dtc", "id": d.id, "date": d.date, "odometer": d.odometer, "title": d.code,
                         "amount": None, "detail": d.description or catalog.describe_dtc(d.code)["description"],
                         "sub": {"open": "offen", "fixed": "behoben", "ignored": "ignoriert"}.get(d.status)})
    if type:
        rows = [r for r in rows if r["type"] == type]
    rows.sort(key=lambda r: (r["date"], r["odometer"] or 0), reverse=True)
    return [{**r, "date": iso(r["date"])} for r in rows[: max(1, min(limit, 2000))]]
