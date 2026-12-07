"""Reifensätze: anlegen, montieren (der bisherige Satz kommt automatisch runter), Profiltiefe messen."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import services as svc
from ..database import get_db
from ..models import TireMount, TireSet, TireTread, User
from ..schemas import MountIn, TireSetIn, TreadIn
from ..security import current_user
from ..views import own, own_vehicle, tire_out

router = APIRouter(prefix="/api", tags=["tires"])


def _out(t: TireSet) -> dict:
    return tire_out(t, svc.current_odometer(t.vehicle)[0])


@router.get("/vehicles/{vid}/tires")
def list_tires(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    odo = svc.current_odometer(v)[0]
    rows = [tire_out(t, odo) for t in v.tire_sets]
    return sorted(rows, key=lambda t: (t["retired"], not t["mounted"], t["name"].lower()))


@router.post("/vehicles/{vid}/tires", status_code=201)
def create_tire(vid: int, data: TireSetIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    t = TireSet(vehicle_id=v.id, **data.model_dump())
    db.add(t)
    db.commit()
    db.refresh(t)
    return _out(t)


@router.put("/tires/{tid}")
def update_tire(tid: int, data: TireSetIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = own(db, user, TireSet, tid)
    for k, val in data.model_dump().items():
        setattr(t, k, val)
    db.commit()
    return _out(t)


@router.delete("/tires/{tid}", status_code=204)
def delete_tire(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own(db, user, TireSet, tid))
    db.commit()


@router.post("/tires/{tid}/mount")
def mount(tid: int, data: MountIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = own(db, user, TireSet, tid)
    if any(m.to_date is None for m in t.mounts):
        raise HTTPException(409, "Dieser Satz ist schon montiert.")
    for other in t.vehicle.tire_sets:
        for m in other.mounts:
            if m.to_date is None:
                if data.date < m.from_date:
                    raise HTTPException(422, f"„{other.name}“ ist erst seit {m.from_date:%d.%m.%Y} montiert.")
                m.to_date, m.to_km = data.date, data.km
    t.retired = False
    db.add(TireMount(tire_set_id=t.id, from_date=data.date, from_km=data.km))
    db.commit()
    db.refresh(t)
    return _out(t)


@router.post("/tires/{tid}/unmount")
def unmount(tid: int, data: MountIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = own(db, user, TireSet, tid)
    m = next((m for m in t.mounts if m.to_date is None), None)
    if m is None:
        raise HTTPException(409, "Dieser Satz ist nicht montiert.")
    if data.date < m.from_date:
        raise HTTPException(422, "Das Datum liegt vor dem Montagetag.")
    m.to_date, m.to_km = data.date, data.km
    db.commit()
    return _out(t)


@router.delete("/tire-mounts/{mid}", status_code=204)
def delete_mount(mid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own(db, user, TireMount, mid))
    db.commit()


@router.post("/tires/{tid}/treads", status_code=201)
def add_tread(tid: int, data: TreadIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = own(db, user, TireSet, tid)
    db.add(TireTread(tire_set_id=t.id, date=data.date, mm=data.mm))
    db.commit()
    db.refresh(t)
    return _out(t)


@router.delete("/tire-treads/{xid}", status_code=204)
def delete_tread(xid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own(db, user, TireTread, xid))
    db.commit()
