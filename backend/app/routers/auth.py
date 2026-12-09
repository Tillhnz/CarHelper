import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import notify, ratelimit
from ..clock import utcnow
from ..config import settings
from ..database import get_db
from ..models import User
from ..schemas import (
    LoginIn,
    PasswordChangeIn,
    PasswordConfirmIn,
    RegisterIn,
    SettingsIn,
)
from ..security import create_token, current_user, hash_password, verify_password
from ..views import iso

router = APIRouter(prefix="/api", tags=["auth"])
log = logging.getLogger("carhelper")

_DUMMY_HASH = hash_password("dummy-password-for-timing")


def user_out(u: User) -> dict:
    return {
        "id": u.id, "email": u.email, "name": u.name, "role": u.role, "is_admin": u.role == "admin",
        "ntfy_topic": u.ntfy_topic, "ntfy_server": settings.ntfy_server, "reminders": u.reminders is not False,
        "reminders_enabled": settings.reminders_enabled, "last_vehicle_id": u.last_vehicle_id,
    }


@router.get("/frame-policy", include_in_schema=False)
def frame_policy():
    """Fragt der Webserver bei jedem Seitenaufruf ab: Wer darf CarHelper einbetten? Leer = niemand."""
    value = settings.frame_ancestors.strip()
    return Response(status_code=204, headers={"X-CH-Frame-Ancestors": "'self' " + value} if value else {})


@router.get("/config")
def public_config(db: Session = Depends(get_db)):
    first = db.scalar(select(User.id).limit(1)) is None
    return {"allow_registration": settings.allow_registration or first, "first_user": first}


@router.post("/auth/register", status_code=201)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    ratelimit.check_register(ratelimit.client_ip(request))
    from .sharing import find_token, redeem_invite
    first_user = db.scalar(select(User.id).limit(1)) is None
    if data.invite:
        find_token(db, data.invite, "invite")  # wirft, wenn ungültig
    elif not first_user and not settings.allow_registration:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Die Registrierung ist geschlossen. Du brauchst einen Einladungslink.")
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Für diese E-Mail gibt es schon ein Konto.")
    user = User(email=email, password_hash=hash_password(data.password), token_version=0,
                role="admin" if first_user else "user", active=True, name=(data.name or "").strip() or None)
    db.add(user)
    db.flush()
    if data.invite:
        redeem_invite(db, data.invite, user)
    db.commit()
    return {"access_token": create_token(user), "token_type": "bearer"}


@router.post("/auth/login")
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    email, ip = data.email.lower(), ratelimit.client_ip(request)
    ratelimit.check_login(email, ip)
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(data.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok:
        ratelimit.record_failure(email, ip)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-Mail oder Passwort falsch")
    ratelimit.record_success(email)
    if user.active is False:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Dieses Konto ist gesperrt.")
    return {"access_token": create_token(user), "token_type": "bearer"}


def _check_password(user: User, password: str, request: Request) -> None:
    ip = ratelimit.client_ip(request)
    ratelimit.check_login(user.email, ip)
    if not verify_password(password, user.password_hash):
        ratelimit.record_failure(user.email, ip)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Passwort falsch")


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.put("/auth/password")
def change_password(data: PasswordChangeIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _check_password(user, data.current_password, request)
    user.password_hash = hash_password(data.new_password)
    user.token_version = (user.token_version or 0) + 1
    db.commit()
    return {"access_token": create_token(user), "token_type": "bearer"}


@router.post("/auth/logout-all")
def logout_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.token_version = (user.token_version or 0) + 1
    db.commit()
    return {"access_token": create_token(user), "token_type": "bearer"}


@router.put("/settings")
def save_settings(data: SettingsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.ntfy_topic = data.ntfy_topic
    user.reminders = data.reminders
    db.commit()
    return user_out(user)


@router.post("/settings/ntfy-test", status_code=204)
def ntfy_test(user: User = Depends(current_user)):
    if not user.ntfy_topic:
        raise HTTPException(400, "Trag zuerst ein ntfy-Thema ein.")
    if not notify.send_ntfy(user.ntfy_topic, "CarHelper", "Testnachricht: Erinnerungen kommen hier an."):
        raise HTTPException(502, f"ntfy hat nicht geantwortet ({settings.ntfy_server}). Prüfe Server und Thema.")


@router.post("/me/delete", status_code=204)
def delete_account(data: PasswordConfirmIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _check_password(user, data.password, request)
    others = db.scalar(select(func.count()).select_from(User).where(User.id != user.id)) or 0
    admins = db.scalar(select(func.count()).select_from(User).where(User.role == "admin", User.id != user.id)) or 0
    if user.role == "admin" and others and not admins:
        raise HTTPException(409, "Du bist der letzte Administrator. Ernenne zuerst jemand anderen.")
    db.delete(user)  # Fahrzeuge und alle Einträge laufen über die Kaskade mit
    db.commit()


@router.get("/me/export")
def export(user: User = Depends(current_user)):
    """Alle eigenen Daten als JSON."""
    from .. import services as svc
    from ..views import (
        dtc_out,
        expense_out,
        fuel_out,
        item_out,
        reading_out,
        service_out,
        tire_out,
        trip_out,
        vehicle_full,
    )
    out = {"exported_at": utcnow().isoformat() + "Z", "email": user.email, "vehicles": []}
    for v in user.vehicles:
        odo, _ = svc.current_odometer(v)
        out["vehicles"].append({
            **vehicle_full(v),
            "plan": [item_out(i, st) for i, st in svc.plan(v)],
            "services": [service_out(s) for s in v.services],
            "fuel": [fuel_out(f) for f in v.fuel_entries],
            "expenses": [expense_out(e) for e in v.expenses],
            "readings": [reading_out(r) for r in v.readings],
            "tires": [tire_out(t, odo) for t in v.tire_sets],
            "dtcs": [dtc_out(d) for d in v.dtcs],
            "trips": [trip_out(t) for t in v.trips],
            "recurring": [{"category": r.category, "amount": r.amount, "interval_months": r.interval_months,
                           "next_date": iso(r.next_date), "note": r.note} for r in v.recurring],
        })
    headers = {"Content-Disposition": f'attachment; filename="carhelper-{iso(utcnow().date())}.json"'}
    import json
    return Response(json.dumps(out, ensure_ascii=False, indent=1), media_type="application/json", headers=headers)
