"""Wer darf welches Fahrzeug sehen und ändern.

Rollen: owner (angelegt, darf alles), edit (geteilt, darf eintragen und ändern), view (geteilt, nur ansehen).
Lesen oder Schreiben ergibt sich aus der HTTP-Methode der laufenden Anfrage: So gilt die Prüfung für jeden
Endpunkt, ohne dass ihn jemand vergessen kann. Was nur der Besitzer darf (löschen, teilen, OBD-Schlüssel),
prüfen die Endpunkte zusätzlich mit need="owner".
"""
from __future__ import annotations

from contextvars import ContextVar

from fastapi import HTTPException

from .models import User, Vehicle

request_method: ContextVar[str] = ContextVar("request_method", default="GET")
ROLE_LABEL = {"owner": "Besitzer", "edit": "Darf eintragen", "view": "Nur ansehen"}


def role_for(user: User, v: Vehicle) -> str | None:
    if v.user_id == user.id:
        return "owner"
    for s in v.shares:
        if s.user_id == user.id:
            return s.role
    return None


def vehicles_for(user: User, write: bool = False) -> list[Vehicle]:
    """Eigene und geteilte Fahrzeuge. write=True: nur solche, in die der Nutzer eintragen darf."""
    own = list(user.vehicles)
    shared = [s.vehicle for s in user.shares if not write or s.role == "edit"]
    return own + [v for v in shared if v.id not in {o.id for o in own}]


def check(user: User, v: Vehicle | None, need: str | None = None) -> Vehicle:
    if v is None:
        raise HTTPException(404, "Fahrzeug nicht gefunden")
    role = role_for(user, v)
    if role is None:
        raise HTTPException(404, "Fahrzeug nicht gefunden")
    need = need or ("read" if request_method.get() in ("GET", "HEAD", "OPTIONS") else "write")
    if need == "owner" and role != "owner":
        raise HTTPException(403, "Das darf nur, wer das Fahrzeug angelegt hat.")
    if need == "write" and role == "view":
        raise HTTPException(403, "Dieses Fahrzeug ist nur zum Ansehen mit dir geteilt.")
    return v
