"""Fahrtenbuch, eigene Orte, Export und Heatmaps."""
from __future__ import annotations

from datetime import date as Date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from .. import logbook
from ..database import get_db
from ..models import Place, Trip, User
from ..security import current_user
from ..views import own, own_vehicle

router = APIRouter(prefix="/api", tags=["logbook"])

Purpose = Literal["privat", "beruflich", "arbeitsweg"]


@router.get("/vehicles/{vid}/logbook")
def get_logbook(vid: int, year: int | None = None, month: int | None = None, user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    start, end = logbook.period(year, month)
    trips = logbook.trips_in(db, v, start, end)
    rows = [logbook.trip_row(t, user.places) for t in reversed(trips)]
    years = sorted({logbook.local(t.start_ts).year for t in logbook.trips_in(db, v, None, None)}, reverse=True)
    return {"trips": rows, "totals": logbook.totals(rows), "years": years, "lock_days": logbook.LOCK_DAYS,
            "geocode": bool(user.geocode)}


@router.get("/vehicles/{vid}/logbook.csv")
def export_csv(vid: int, year: int | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    start, end = logbook.period(year, None)
    rows = [logbook.trip_row(t, user.places) for t in logbook.trips_in(db, v, start, end)]
    name = f"Fahrtenbuch-{v.name}-{year or 'alle'}.csv".replace(" ", "-")
    return Response(logbook.csv_export(rows, v), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


class TripCreate(BaseModel):
    date: Date
    start_time: str = Field(pattern=r"^\d{1,2}:\d{2}$")
    end_time: str = Field(pattern=r"^\d{1,2}:\d{2}$")
    start_km: int | None = Field(None, ge=0, le=5_000_000)
    end_km: int | None = Field(None, ge=0, le=5_000_000)
    distance_km: float | None = Field(None, ge=0, le=5000)
    start_place: str | None = Field(None, max_length=200)
    end_place: str | None = Field(None, max_length=200)
    purpose: Purpose | None = None
    note: str | None = Field(None, max_length=300)
    partner: str | None = Field(None, max_length=200)
    driver: str | None = Field(None, max_length=80)

    @model_validator(mode="after")
    def check(self):
        if self.start_km is not None and self.end_km is not None and self.end_km < self.start_km:
            raise ValueError("Der km-Stand am Ende ist kleiner als am Anfang")
        if self.distance_km is None and (self.start_km is None or self.end_km is None):
            raise ValueError("Bitte km-Stand am Anfang und Ende oder die Strecke angeben")
        return self


@router.post("/vehicles/{vid}/trips", status_code=201)
def create_trip(vid: int, data: TripCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    start = logbook.to_utc(data.date, data.start_time)
    end = logbook.to_utc(data.date, data.end_time)
    if end < start:
        raise HTTPException(422, "Das Ende liegt vor dem Beginn")
    dist = data.distance_km if data.distance_km is not None else data.end_km - data.start_km
    t = Trip(vehicle_id=v.id, start_ts=start, end_ts=end, start_km=data.start_km, end_km=data.end_km, distance_km=dist,
             samples=0, source="manual", start_place=data.start_place, end_place=data.end_place, purpose=data.purpose,
             note=data.note, partner=data.partner, driver=data.driver or user.name, geocoded=True)
    db.add(t)
    db.commit()
    return logbook.trip_row(t, user.places)


class TripEdit(BaseModel):
    purpose: Purpose | None = None
    note: str | None = Field(None, max_length=300)
    partner: str | None = Field(None, max_length=200)
    driver: str | None = Field(None, max_length=80)
    start_place: str | None = Field(None, max_length=200)
    end_place: str | None = Field(None, max_length=200)
    start_km: float | None = Field(None, ge=0, le=5_000_000)
    end_km: float | None = Field(None, ge=0, le=5_000_000)


@router.patch("/trips/{tid}")
def edit_trip(tid: int, data: TripEdit, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = own(db, user, Trip, tid)
    logbook.apply_changes(t, data.model_dump(exclude_unset=True))
    db.commit()
    return logbook.trip_row(t, user.places)


class BulkPurpose(BaseModel):
    ids: list[int] = Field(max_length=500)
    purpose: Purpose | None


@router.post("/vehicles/{vid}/trips/purpose")
def bulk_purpose(vid: int, data: BulkPurpose, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    n = 0
    for t in v.trips:
        if t.id in data.ids:
            logbook.apply_changes(t, {"purpose": data.purpose})
            n += 1
    db.commit()
    return {"changed": n}


@router.post("/trips/{tid}/merge-next")
def merge_next(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = own(db, user, Trip, tid)
    if logbook.merge_next(db, t) is None:
        raise HTTPException(404, "Keine folgende Fahrt")
    db.commit()
    return logbook.trip_row(t, user.places)


@router.get("/trips/{tid}/track")
def trip_track(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = own(db, user, Trip, tid)
    if not t.track and logbook.backfill_track(db, t):
        db.commit()
    return {"track": t.track or []}


# ---------- Orte ----------

class PlaceIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    address: str | None = Field(None, max_length=200)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    radius_m: int = Field(150, ge=30, le=5000)
    purpose: Purpose | None = None


def _own_place(db: Session, user: User, pid: int) -> Place:
    p = db.get(Place, pid)
    if p is None or p.user_id != user.id:
        raise HTTPException(404, "Nicht gefunden")
    return p


def place_out(p: Place) -> dict:
    return {"id": p.id, "name": p.name, "address": p.address, "lat": p.lat, "lon": p.lon, "radius_m": p.radius_m,
            "purpose": p.purpose}


@router.get("/places")
def list_places(user: User = Depends(current_user)):
    return [place_out(p) for p in sorted(user.places, key=lambda p: p.name.lower())]


@router.post("/places", status_code=201)
def create_place(data: PlaceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = Place(user_id=user.id, **data.model_dump())
    db.add(p)
    db.commit()
    return place_out(p)


@router.put("/places/{pid}")
def update_place(pid: int, data: PlaceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _own_place(db, user, pid)
    for k, val in data.model_dump().items():
        setattr(p, k, val)
    db.commit()
    return place_out(p)


@router.delete("/places/{pid}", status_code=204)
def delete_place(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_own_place(db, user, pid))
    db.commit()


# ---------- Heatmaps ----------

@router.get("/vehicles/{vid}/heatmap")
def heatmap(vid: int, days: int = 365, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    return logbook.heat_points(db, v, max(0, min(days, 3650)))


@router.get("/vehicles/{vid}/activity")
def activity(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    return logbook.km_per_day(db, v)


class GeocodeIn(BaseModel):
    on: bool


@router.put("/logbook/geocode")
def set_geocode(data: GeocodeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.geocode = data.on
    db.commit()
    return {"geocode": bool(user.geocode)}
