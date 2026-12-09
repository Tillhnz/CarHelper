"""Modelldatenbank: Modelle suchen, Plan vorschlagen, Vorschlag mit dem bestehenden Plan vergleichen und übernehmen."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import modeldb
from ..database import get_db
from ..models import ServiceItem, User, Vehicle
from ..security import current_user
from ..views import own_vehicle

router = APIRouter(prefix="/api", tags=["models"])


class Profile(BaseModel):
    model: str = Field(min_length=1, max_length=60)
    engine: str | None = Field(None, max_length=60)
    gearbox: str | None = Field(None, max_length=30)
    regime: str | None = Field(None, max_length=30)
    awd: bool = False


class PlanRequest(BaseModel):
    profile: Profile
    year: int | None = Field(None, ge=1900, le=2100)


class ApplyRequest(BaseModel):
    profile: Profile
    keys: list[str] | None = None  # None = alle Änderungen
    vehicle_fields: bool = True


def _plan(profile: Profile, year: int | None) -> dict:
    try:
        return modeldb.suggest_plan(profile.model_dump(), year)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/models")
def list_models(_: User = Depends(current_user)):
    return {"models": modeldb.list_models(), "disclaimer": modeldb.DISCLAIMER}


@router.get("/models/{model_id}")
def model_detail(model_id: str, _: User = Depends(current_user)):
    d = modeldb.model_detail(model_id)
    if not d:
        raise HTTPException(404, "Modell nicht gefunden")
    return d


@router.post("/models/plan")
def plan(body: PlanRequest, _: User = Depends(current_user)):
    return _plan(body.profile, body.year)


@router.post("/models/guess")
def guess(body: dict, _: User = Depends(current_user)):
    g = modeldb.guess(body.get("make"), body.get("model"), body.get("variant"), body.get("year"),
                      body.get("engine_code"), body.get("fuel"), body.get("transmission"), body.get("body"))
    return {"profile": g}


def _year(v: Vehicle) -> int | None:
    return v.year or (v.first_registration.year if v.first_registration else None)


@router.get("/vehicles/{vid}/profile")
def get_profile(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    if v.profile:
        return {"profile": v.profile, "guessed": False}
    g = modeldb.guess(v.make, v.model, v.variant, _year(v), v.engine_code, v.fuel, v.transmission, v.body)
    return {"profile": g, "guessed": g is not None}


def _diff(v: Vehicle, sug: dict) -> list[dict]:
    have = {i.key: i for i in v.items if i.key != "custom"}
    rows = []
    for it in sug["items"]:
        cur = have.get(it["key"])
        new = {"interval_km": it.get("interval_km"), "interval_months": it.get("interval_months")}
        if cur is None:
            action = "add"
            old = None
        else:
            old = {"interval_km": cur.interval_km, "interval_months": cur.interval_months}
            if cur.active is False:
                action = "add"
            elif old == new:
                action = "same"
            else:
                action = "update"
        rows.append({"key": it["key"], "title": it["title"], "action": action, "current": old, "suggested": new,
                     "hint": it.get("hint"), "source": it.get("source")})
    for key in sug["removed"]:
        cur = have.get(key)
        if cur is not None and cur.active is not False:
            rows.append({"key": key, "title": cur.title, "action": "deactivate",
                         "current": {"interval_km": cur.interval_km, "interval_months": cur.interval_months},
                         "suggested": None, "hint": None, "source": None})
    return rows


def _vehicle_changes(v: Vehicle, sug: dict) -> dict:
    out = {}
    if v.fuel != sug["fuel"]:
        out["fuel"] = sug["fuel"]
    if v.transmission != sug["transmission"]:
        out["transmission"] = sug["transmission"]
    if sug["body"] == "camper" and v.body != "camper":
        out["body"] = "camper"
    return out


@router.post("/vehicles/{vid}/profile/preview")
def preview(vid: int, body: PlanRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    sug = _plan(body.profile, body.year or _year(v))
    return {"plan": sug, "rows": _diff(v, sug), "vehicle_changes": _vehicle_changes(v, sug)}


def apply_plan(db: Session, v: Vehicle, sug: dict, keys: set[str] | None) -> int:
    """Übernimmt Intervalle und Hinweise; Erledigt-Einträge, Ausgangspunkte und feste Termine bleiben."""
    by_key = {it["key"]: it for it in sug["items"]}
    have = {i.key: i for i in v.items if i.key != "custom"}
    pos = max((i.position or 0 for i in v.items), default=0)
    changed = 0
    for row in _diff(v, sug):
        if row["action"] == "same" or (keys is not None and row["key"] not in keys):
            continue
        cur = have.get(row["key"])
        if row["action"] == "deactivate":
            cur.active = False
            changed += 1
            continue
        it = by_key[row["key"]]
        if cur is None:
            pos += 1
            v.items.append(ServiceItem(key=it["key"], title=it["title"], kind=it.get("kind", "service"),
                                       interval_km=it.get("interval_km"), interval_months=it.get("interval_months"),
                                       hint=it.get("hint"), position=pos))
        else:
            cur.interval_km, cur.interval_months = it.get("interval_km"), it.get("interval_months")
            cur.active = True
            if it.get("hint"):
                cur.hint = it["hint"]
            if it["key"] in ("gearbox_oil", "awd_oil", "timing_belt"):
                cur.title = it["title"]
        changed += 1
    return changed


@router.post("/vehicles/{vid}/profile/apply")
def apply(vid: int, body: ApplyRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    sug = _plan(body.profile, _year(v))
    changed = apply_plan(db, v, sug, set(body.keys) if body.keys is not None else None)
    if body.vehicle_fields:
        for k, val in _vehicle_changes(v, sug).items():
            setattr(v, k, val)
    v.profile = body.profile.model_dump()
    db.commit()
    return {"changed": changed, "profile": v.profile}
