"""Fahrzeuge mit anderen Konten teilen, Einladungen, Passwort-Links und die Kontenverwaltung für Admins."""
from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import access, ratelimit
from ..clock import utcnow
from ..database import get_db
from ..models import AuthToken, User, Vehicle, VehicleShare
from ..security import create_token, current_user, hash_password, require_admin
from ..views import iso, own_vehicle

router = APIRouter(prefix="/api", tags=["sharing"])

Role = Literal["edit", "view"]


def display(u: User) -> str:
    return u.name or u.email.split("@")[0]


# ---------- Teilen ----------

def share_out(s: VehicleShare) -> dict:
    return {"id": s.id, "user_id": s.user_id, "email": s.user.email, "name": s.user.name, "role": s.role,
            "since": iso(s.created_at)}


@router.get("/vehicles/{vid}/members")
def members(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Wer das Fahrzeug nutzt: Besitzer und geteilte Konten. Auch für die Fahrerauswahl im Fahrtenbuch."""
    v = own_vehicle(db, user, vid)
    out = [{"user_id": v.user.id, "email": v.user.email, "name": display(v.user), "role": "owner", "me": v.user.id == user.id}]
    out += [{**share_out(s), "name": display(s.user), "me": s.user_id == user.id}
            for s in sorted(v.shares, key=lambda s: s.created_at)]
    return {"members": out, "my_role": access.role_for(user, v)}


class ShareIn(BaseModel):
    email: EmailStr
    role: Role = "edit"


@router.post("/vehicles/{vid}/shares", status_code=201)
def add_share(vid: int, data: ShareIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid, need="owner")
    other = db.scalar(select(User).where(User.email == data.email.lower()))
    if other is None or other.active is False:
        # Nicht verraten, welche Adressen es gibt, aber den Weg zeigen
        raise HTTPException(404, "Kein Konto mit dieser E-Mail. Lade die Person über einen Einladungslink ein.")
    if other.id == user.id:
        raise HTTPException(422, "Das Fahrzeug gehört dir schon.")
    s = next((x for x in v.shares if x.user_id == other.id), None)
    if s:
        s.role = data.role
    else:
        s = VehicleShare(vehicle_id=v.id, user_id=other.id, role=data.role)
        v.shares.append(s)
    db.commit()
    return share_out(s)


class ShareEdit(BaseModel):
    role: Role


@router.put("/vehicles/{vid}/shares/{sid}")
def edit_share(vid: int, sid: int, data: ShareEdit, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid, need="owner")
    s = next((x for x in v.shares if x.id == sid), None)
    if s is None:
        raise HTTPException(404, "Nicht gefunden")
    s.role = data.role
    db.commit()
    return share_out(s)


@router.delete("/vehicles/{vid}/shares/{sid}", status_code=204)
def remove_share(vid: int, sid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Der Besitzer nimmt das Teilen zurück, oder jemand verlässt ein mit ihm geteiltes Fahrzeug."""
    v = db.get(Vehicle, vid)
    s = next((x for x in (v.shares if v else []) if x.id == sid), None)
    if s is None or (v.user_id != user.id and s.user_id != user.id):
        raise HTTPException(404, "Nicht gefunden")
    if s.user.last_vehicle_id == v.id:
        s.user.last_vehicle_id = None
    v.shares.remove(s)
    db.delete(s)
    db.commit()


# ---------- Name ----------

class NameIn(BaseModel):
    name: str | None = Field(None, max_length=80)


@router.put("/me/name")
def set_name(data: NameIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.name = (data.name or "").strip() or None
    db.commit()
    return {"name": user.name}


# ---------- Einmal-Links ----------

def _hash(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def _new_token(db: Session, **kw) -> tuple[AuthToken, str]:
    raw = secrets.token_urlsafe(24)
    t = AuthToken(token_hash=_hash(raw), **kw)
    db.add(t)
    db.flush()
    return t, raw


def find_token(db: Session, raw: str, kind: str) -> AuthToken:
    t = db.scalar(select(AuthToken).where(AuthToken.token_hash == _hash(raw or ""), AuthToken.kind == kind))
    if t is None or t.used_at is not None or t.expires_at < utcnow():
        raise HTTPException(410, "Dieser Link ist abgelaufen oder wurde schon benutzt.")
    return t


def _link(request: Request, path: str) -> str:
    from ..config import settings
    base = settings.public_url.rstrip("/") if settings.public_url and "localhost" not in settings.public_url \
        else str(request.base_url).rstrip("/")
    return f"{base}{path}"


def invite_out(t: AuthToken, db: Session) -> dict:
    v = db.get(Vehicle, t.vehicle_id) if t.vehicle_id else None
    used_by = db.get(User, t.used_by) if t.used_by else None
    return {"id": t.id, "note": t.note, "created": iso(t.created_at), "expires": iso(t.expires_at), "used": iso(t.used_at),
            "used_by": used_by.email if used_by else None, "vehicle": v.name if v else None, "share_role": t.share_role,
            "expired": t.used_at is None and t.expires_at < utcnow()}


class InviteIn(BaseModel):
    note: str | None = Field(None, max_length=120)
    vehicle_id: int | None = None
    share_role: Role = "edit"
    days: int = Field(7, ge=1, le=60)


@router.post("/admin/invites", status_code=201)
def create_invite(data: InviteIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if data.vehicle_id:
        own_vehicle(db, admin, data.vehicle_id, need="owner")
    t, raw = _new_token(db, kind="invite", created_by=admin.id, note=(data.note or "").strip() or None,
                        vehicle_id=data.vehicle_id, share_role=data.share_role if data.vehicle_id else None,
                        expires_at=utcnow() + timedelta(days=data.days))
    db.commit()
    return {**invite_out(t, db), "link": _link(request, f"/login?invite={raw}")}


@router.get("/admin/invites")
def list_invites(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuthToken).where(AuthToken.kind == "invite").order_by(AuthToken.created_at.desc()).limit(50)).all()
    return [invite_out(t, db) for t in rows]


@router.delete("/admin/invites/{iid}", status_code=204)
def revoke_invite(iid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    t = db.get(AuthToken, iid)
    if t is None or t.kind != "invite":
        raise HTTPException(404, "Nicht gefunden")
    db.delete(t)
    db.commit()


@router.get("/auth/invite/{raw}")
def check_invite(raw: str, db: Session = Depends(get_db)):
    """Für die Anmeldeseite: Ist die Einladung gültig, und kommt ein Fahrzeug mit?"""
    t = find_token(db, raw, "invite")
    v = db.get(Vehicle, t.vehicle_id) if t.vehicle_id else None
    inviter = db.get(User, t.created_by) if t.created_by else None
    return {"valid": True, "vehicle": v.name if v else None, "from": display(inviter) if inviter else None}


def redeem_invite(db: Session, raw: str, user: User) -> None:
    t = find_token(db, raw, "invite")
    t.used_at, t.used_by = utcnow(), user.id
    if t.vehicle_id:
        v = db.get(Vehicle, t.vehicle_id)
        if v and v.user_id != user.id and not any(s.user_id == user.id for s in v.shares):
            v.shares.append(VehicleShare(vehicle_id=v.id, user_id=user.id, role=t.share_role or "edit"))


@router.post("/auth/invite/{raw}/accept")
def accept_invite(raw: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Wer schon ein Konto hat, nimmt eine Einladung mit Fahrzeug damit an."""
    t = find_token(db, raw, "invite")
    if not t.vehicle_id:
        raise HTTPException(409, "Du hast schon ein Konto. Diese Einladung ist für ein neues Konto gedacht.")
    v = db.get(Vehicle, t.vehicle_id)
    redeem_invite(db, raw, user)
    db.commit()
    return {"vehicle_id": v.id if v else None, "vehicle": v.name if v else None}


class ResetIn(BaseModel):
    token: str = Field(max_length=100)
    password: str = Field(min_length=10, max_length=200)


@router.post("/auth/reset")
def reset_password(data: ResetIn, request: Request, db: Session = Depends(get_db)):
    ratelimit.check_register(ratelimit.client_ip(request))
    t = find_token(db, data.token, "reset")
    u = db.get(User, t.user_id)
    if u is None:
        raise HTTPException(410, "Dieser Link ist abgelaufen oder wurde schon benutzt.")
    u.password_hash = hash_password(data.password)
    u.token_version = (u.token_version or 0) + 1
    t.used_at, t.used_by = utcnow(), u.id
    db.commit()
    return {"access_token": create_token(u), "token_type": "bearer", "email": u.email}


# ---------- Konten (nur Admins) ----------

def account_out(u: User, db: Session, me: User) -> dict:
    owned = len(u.vehicles)
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "active": u.active is not False,
            "created": iso(u.created_at), "vehicles": owned, "shared": len(u.shares), "me": u.id == me.id}


@router.get("/admin/users")
def list_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [account_out(u, db, admin) for u in db.scalars(select(User).order_by(User.created_at)).all()]


def _other_admins(db: Session, u: User) -> int:
    return db.scalar(select(func.count()).select_from(User).where(User.role == "admin", User.id != u.id,
                                                                     User.active.is_not(False))) or 0


class AccountEdit(BaseModel):
    active: bool | None = None
    role: Literal["admin", "user"] | None = None


@router.put("/admin/users/{uid}")
def edit_user(uid: int, data: AccountEdit, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "Nicht gefunden")
    if u.id == admin.id and (data.active is False or data.role == "user"):
        raise HTTPException(409, "Dich selbst kannst du hier nicht sperren oder herabstufen.")
    if data.role == "user" and u.role == "admin" and not _other_admins(db, u):
        raise HTTPException(409, "Es muss einen Administrator geben.")
    if data.active is not None and data.active != (u.active is not False):
        u.active = data.active
        u.token_version = (u.token_version or 0) + 1  # gesperrt: sofort abgemeldet
    if data.role:
        u.role = data.role
    db.commit()
    return account_out(u, db, admin)


@router.post("/admin/users/{uid}/reset")
def reset_link(uid: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "Nicht gefunden")
    for old in db.scalars(select(AuthToken).where(AuthToken.kind == "reset", AuthToken.user_id == u.id,
                                                  AuthToken.used_at.is_(None))).all():
        db.delete(old)  # nur der neueste Link gilt
    _, raw = _new_token(db, kind="reset", created_by=admin.id, user_id=u.id, expires_at=utcnow() + timedelta(hours=48))
    db.commit()
    return {"link": _link(request, f"/login?reset={raw}"), "hours": 48}


@router.delete("/admin/users/{uid}", status_code=204)
def delete_user(uid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "Nicht gefunden")
    if u.id == admin.id:
        raise HTTPException(409, "Dein eigenes Konto löschst du unter Einstellungen.")
    db.delete(u)  # eigene Fahrzeuge samt Einträgen und Freigaben laufen über die Kaskade mit
    db.commit()
