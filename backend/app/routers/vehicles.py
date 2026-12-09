"""Fahrzeuge, Wartungsplan, Cockpit und Akte."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import access, catalog, modeldb
from .. import services as svc
from ..database import get_db
from ..models import OdometerReading, ServiceItem, User, Vehicle
from ..schemas import ItemIn, VehicleCreate, VehicleIn
from ..security import current_user
from ..views import (
    dtc_out,
    expense_out,
    iso,
    item_out,
    own,
    own_vehicle,
    service_out,
    tire_out,
    vehicle_brief,
    vehicle_full,
)

router = APIRouter(prefix="/api", tags=["vehicles"])


def _vehicles(user: User) -> list[Vehicle]:
    # eigene zuerst, dann geteilte
    return sorted(access.vehicles_for(user), key=lambda v: (v.sold_date is not None, v.user_id != user.id, v.position or 0, v.id))


@router.get("/catalog")
def get_catalog(_: User = Depends(current_user)):
    return {"bodies": catalog.BODIES, "fuels": catalog.FUELS, "transmissions": catalog.TRANSMISSIONS,
            "expense_categories": catalog.EXPENSE_CATEGORIES}


@router.get("/dtc/describe/{code}")
def dtc_describe(code: str, _: User = Depends(current_user)):
    return catalog.describe_dtc(code)


@router.get("/vehicles")
def list_vehicles(user: User = Depends(current_user)):
    out = []
    for v in _vehicles(user):
        rows = svc.plan(v)
        b = vehicle_brief(v, user)
        b["due"] = sum(1 for _, st in rows if st.status == "due")
        b["soon"] = sum(1 for _, st in rows if st.status == "soon")
        nxt = next(((i, st) for i, st in rows if st.status in ("due", "soon", "ok")), None)
        b["next"] = {"title": nxt[0].title, **nxt[1].as_dict()} if nxt else None
        out.append(b)
    return out


def _add_plan(db: Session, v: Vehicle) -> list[ServiceItem]:
    have = {i.key for i in v.items}
    added = []
    for row in catalog.default_plan(v.fuel, v.transmission, v.body):
        if row["key"] in have:
            continue
        item = ServiceItem(**row)
        v.items.append(item)  # über die Beziehung, damit v.items sofort aktuell ist
        added.append(item)
    return added


@router.post("/vehicles", status_code=201)
def create_vehicle(data: VehicleCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    fields = data.model_dump(exclude={"current_km", "default_plan", "hu_due", "profile"})
    v = Vehicle(user_id=user.id, position=len(user.vehicles), **fields)
    db.add(v)
    db.flush()
    if data.current_km is not None:
        db.add(OdometerReading(vehicle_id=v.id, date=svc.today(), km=data.current_km, source="manual",
                               note="Beim Anlegen"))
    sug = None
    if data.profile and data.profile.get("model"):
        try:
            sug = modeldb.suggest_plan(data.profile, data.year or (data.first_registration.year if data.first_registration else None))
        except ValueError:
            sug = None
    if sug:
        v.profile = {k: data.profile.get(k) for k in ("model", "engine", "gearbox", "regime", "awd")}
    if data.default_plan and sug:
        for it in sug["items"]:
            v.items.append(ServiceItem(key=it["key"], title=it["title"], kind=it.get("kind", "service"),
                                       interval_km=it.get("interval_km"), interval_months=it.get("interval_months"),
                                       hint=it.get("hint"), position=it["position"]))
        db.flush()
    elif data.default_plan:
        _add_plan(db, v)
        db.flush()
    if data.hu_due:
        hu = next((i for i in v.items if i.key == "hu"), None)
        if hu is None:
            hu = ServiceItem(key="hu", title="Hauptuntersuchung (HU/AU)", kind="deadline", interval_months=24)
            v.items.append(hu)
        hu.due_date = data.hu_due
    user.last_vehicle_id = v.id
    db.commit()
    db.refresh(v)
    return vehicle_full(v, user)


@router.get("/vehicles/{vid}")
def get_vehicle(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return vehicle_full(own_vehicle(db, user, vid), user)


@router.put("/vehicles/{vid}")
def update_vehicle(vid: int, data: VehicleIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    for k, val in data.model_dump().items():
        setattr(v, k, val)
    db.commit()
    return vehicle_full(v, user)


@router.delete("/vehicles/{vid}", status_code=204)
def delete_vehicle(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid, need="owner")
    if user.last_vehicle_id == v.id:
        user.last_vehicle_id = None
    db.delete(v)
    db.commit()


@router.post("/vehicles/{vid}/select", status_code=204)
def select_vehicle(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.last_vehicle_id = own_vehicle(db, user, vid, need="read").id
    db.commit()


# ---------- Wartungsplan ----------

@router.get("/vehicles/{vid}/plan")
def get_plan(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    rows = [item_out(i, st) for i, st in svc.plan(v)]
    inactive = [item_out(i, svc.item_status(i, None, None)) for i in v.items if i.active is False]
    return {"items": rows, "inactive": inactive}


@router.post("/vehicles/{vid}/plan/defaults")
def add_defaults(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    added = _add_plan(db, v)
    db.commit()
    return {"added": len(added)}


@router.post("/vehicles/{vid}/items", status_code=201)
def create_item(vid: int, data: ItemIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    item = ServiceItem(vehicle_id=v.id, key="custom", position=len(v.items) + 100, **data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(v)
    return item_out(item, svc.item_status(item, *_odo_kpd(v)))


def _odo_kpd(v: Vehicle):
    return svc.current_odometer(v)[0], svc.km_per_day(v)


@router.put("/items/{iid}")
def update_item(iid: int, data: ItemIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = own(db, user, ServiceItem, iid)
    for k, val in data.model_dump().items():
        setattr(item, k, val)
    item.notified_status = None
    db.commit()
    return item_out(item, svc.item_status(item, *_odo_kpd(item.vehicle)))


@router.delete("/items/{iid}", status_code=204)
def delete_item(iid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = own(db, user, ServiceItem, iid)
    db.delete(item)
    db.commit()


# ---------- Cockpit ----------

@router.get("/cockpit")
def cockpit(vehicle_id: int | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    vehicles = _vehicles(user)
    if not vehicles:
        return {"vehicles": [], "vehicle": None}
    v = None
    if vehicle_id is not None:
        v = own_vehicle(db, user, vehicle_id)
    else:
        v = next((x for x in vehicles if x.id == user.last_vehicle_id), None) or vehicles[0]
    rows = svc.plan(v)
    odo, _ = svc.current_odometer(v)
    hu = next(((i, st) for i, st in rows if i.key == "hu"), None)
    hu_out = None
    if hu and hu[1].due_date:
        d = hu[1].due_date
        hu_out = {"id": hu[0].id, "date": d.isoformat(), "year": d.year, "month": d.month,
                  "color": svc.plakette_color(d.year), "status": hu[1].status, "days_left": hu[1].days_left}
    elif hu:
        hu_out = {"id": hu[0].id, "date": None, "status": hu[1].status}
    cons = svc.consumption_summary(v)
    tires = [tire_out(t, odo) for t in v.tire_sets if not t.retired]
    recent = sorted(
        [{"type": "fuel", "date": f.date, "title": f"{f.liters:.1f} l getankt".replace(".", ","), "amount": f.total_cost} for f in v.fuel_entries]
        + [{"type": "service", "date": s.date, "title": s.title, "amount": s.cost} for s in v.services]
        + [{"type": "expense", "date": e.date, "title": catalog.EXPENSE_CATEGORIES.get(e.category, e.category), "amount": e.amount} for e in v.expenses],
        key=lambda r: r["date"], reverse=True)[:5]
    return {
        "vehicles": [vehicle_brief(x, user) for x in vehicles],
        "vehicle": vehicle_full(v, user),
        "next": [item_out(i, st) for i, st in rows][:8],
        "counts": {s: sum(1 for _, st in rows if st.status == s) for s in ("due", "soon", "ok", "unknown", "nointerval")},
        "hu": hu_out,
        "consumption": {"last": cons["last"], "avg": cons["avg"], "recent_avg": cons.get("recent_avg"),
                        "spark": [s["l_per_100"] for s in cons["segments"][-12:]]},
        "costs": svc.cost_summary(v),
        "tires": next((t for t in tires if t["mounted"]), None),
        "tire_count": len(tires),
        "dtc_open": sum(1 for d in v.dtcs if d.status == "open"),
        "dtc_first": next(({"code": d.code, "description": dtc_out(d)["description"]}
                           for d in sorted(v.dtcs, key=lambda d: d.date, reverse=True) if d.status == "open"), None),
        "recent": [{**r, "date": iso(r["date"])} for r in recent],
        "inbox_open": sum(1 for s in user.suggestions if s.status == "open"),
    }


# ---------- Akte ----------

@router.get("/vehicles/{vid}/file")
def vehicle_file(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    odo, _ = svc.current_odometer(v)
    costs = svc.cost_summary(v)
    rows = svc.cost_rows(v)
    by_group = {g: round(sum(r["amount"] for r in rows if r["group"] == g), 2) for g in ("fuel", "service", "expense")}
    owned_km = (odo - v.purchase_km) if (odo is not None and v.purchase_km is not None) else None
    ownership = None
    if v.purchase_price is not None:
        value_loss = v.purchase_price - (v.sale_price or 0) if v.sale_price is not None else None
        total = (value_loss or 0) + costs["all_time"] if value_loss is not None else None
        ownership = {"value_loss": value_loss, "total": total,
                     "per_km": round(total / owned_km, 3) if total is not None and owned_km else None}
    return {
        "vehicle": vehicle_full(v, user),
        "generated": svc.today().isoformat(),
        "plan": [item_out(i, st) for i, st in svc.plan(v)],
        "services": [service_out(s) for s in sorted(v.services, key=lambda s: (s.date, s.id), reverse=True)],
        "tires": [tire_out(t, odo) for t in v.tire_sets],
        "dtcs": [dtc_out(d) for d in sorted(v.dtcs, key=lambda d: d.date, reverse=True)],
        "consumption": {k: val for k, val in svc.consumption_summary(v).items() if k != "segments"},
        "fuel_count": len(v.fuel_entries),
        "costs": {**costs, "by_group": by_group},
        "owned_km": owned_km,
        "ownership": ownership,
        "expenses": [expense_out(e) for e in sorted(v.expenses, key=lambda e: e.date, reverse=True)],
    }
