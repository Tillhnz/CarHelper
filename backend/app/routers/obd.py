"""OBD: Geräteschlüssel verwalten, Messpunkte annehmen, Fahrten und Live-Werte zeigen."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import notify, obd
from ..clock import utcnow
from ..config import settings
from ..database import get_db
from ..models import ObdSample, Trip, User, Vehicle
from ..schemas import TripIn
from ..security import current_user
from ..views import obd_brief, own, own_vehicle, trip_out, utc

router = APIRouter(prefix="/api", tags=["obd"])
MAX_BODY = 1_000_000


@router.post("/vehicles/{vid}/obd/token")
def create_token(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Erzeugt einen neuen Schlüssel. Ein alter wird damit ungültig. Der Schlüssel erscheint nur dieses eine Mal."""
    v = own_vehicle(db, user, vid, need="owner")
    token = obd.new_token()
    v.obd_token_hash = obd.hash_token(token)
    v.obd_token_hint = token[-4:]
    db.commit()
    return {"token": token, "ingest_path": "/api/obd/ingest", "obd": obd_brief(v)}


@router.delete("/vehicles/{vid}/obd/token", status_code=204)
def revoke_token(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid, need="owner")
    v.obd_token_hash = v.obd_token_hint = None
    db.commit()


def _device_vehicle(request: Request, db: Session) -> Vehicle:
    auth = request.headers.get("authorization", "")
    token = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("x-device-token", "")
    token = token or request.query_params.get("token", "")
    if not token:
        raise HTTPException(401, "Geräteschlüssel fehlt")
    v = db.scalar(select(Vehicle).where(Vehicle.obd_token_hash == obd.hash_token(token)))
    if v is None:
        raise HTTPException(401, "Geräteschlüssel ungültig")
    return v


@router.post("/obd/ingest")
async def ingest(request: Request, db: Session = Depends(get_db)):
    """Nimmt Messpunkte eines OBD-Adapters an (WiCAN Pro HTTPS, eigenes Skript, Home Assistant)."""
    if not settings.obd_enabled:
        raise HTTPException(503, "OBD-Empfang ist abgeschaltet (OBD_ENABLED=false)")
    v = _device_vehicle(request, db)
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise HTTPException(413, "Zu viele Daten auf einmal")
    try:
        import json
        body = json.loads(raw or b"{}")
    except ValueError:
        raise HTTPException(400, "Kein gültiges JSON")
    result = obd.ingest(db, v, body)
    if result["stored"]:
        notify.battery_check(db, v)
    return result


@router.get("/vehicles/{vid}/obd")
def obd_overview(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    since = utcnow() - timedelta(hours=24)
    samples = db.scalars(select(ObdSample).where(ObdSample.vehicle_id == v.id, ObdSample.ts >= since)
                         .order_by(ObdSample.ts.desc()).limit(2000)).all()
    battery = [{"ts": utc(s.ts), "v": s.data.get("battery_v")} for s in reversed(samples) if s.data.get("battery_v") is not None]
    step = max(1, len(battery) // 200)
    return {"obd": obd_brief(v), "battery_24h": battery[::step], "samples_24h": len(samples),
            "server_hint": settings.public_url.rstrip("/") + "/api/obd/ingest"}


@router.get("/vehicles/{vid}/trips")
def list_trips(vid: int, limit: int = 100, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    # Einzelne Messpunkte (Motor kurz an) sind keine Fahrt
    rows = db.scalars(select(Trip).where(Trip.vehicle_id == v.id, Trip.samples >= 2).order_by(Trip.start_ts.desc())
                      .limit(max(1, min(limit, 1000)))).all()
    return [trip_out(t) for t in rows]


@router.put("/trips/{tid}")
def update_trip(tid: int, data: TripIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = own(db, user, Trip, tid)
    t.purpose, t.note = data.purpose, data.note
    db.commit()
    return trip_out(t)


@router.delete("/trips/{tid}", status_code=204)
def delete_trip(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own(db, user, Trip, tid))
    db.commit()
