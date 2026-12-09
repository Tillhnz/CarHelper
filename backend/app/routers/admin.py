"""Verwaltung: Updates aus der App einspielen und Sicherungen anlegen (nur Administratoren).

Die eigentliche Arbeit macht der Update-Dienst (Container „updater“). Er ist nur im internen Netz erreichbar und
nur mit einem Token, das aus SECRET_KEY abgeleitet ist.
"""
import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.request

from fastapi import APIRouter, Depends, HTTPException

from ..config import settings
from ..models import User
from ..security import current_user

router = APIRouter(prefix="/api/admin", tags=["admin"])
SECURITY = re.compile(r"\b(bump|sicherheit|security|cve-|lücke|vulnerab|dependabot)\b", re.I)


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Nur für Administratoren")
    return user


def _updater(method: str, path: str, timeout: float = 90):
    """Spricht den Update-Dienst an. Wirft HTTPException mit verständlicher Meldung."""
    if not settings.updater_url:
        raise HTTPException(503, "Der Update-Dienst ist nicht eingerichtet. Führe einmalig ./install.sh update im Terminal aus.")
    token = hashlib.sha256(("updater:" + settings.secret_key).encode()).hexdigest()
    req = urllib.request.Request(settings.updater_url.rstrip("/") + path, method=method, headers={"X-Updater-Token": token},
                                 data=b"" if method == "POST" else None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("error", "")
        except ValueError:
            msg = ""
        raise HTTPException(409 if e.code == 409 else 502, msg or f"Der Update-Dienst antwortet mit Fehler {e.code}.")
    except (urllib.error.URLError, OSError):
        raise HTTPException(503, "Der Update-Dienst ist nicht erreichbar. Führe einmalig ./install.sh update im Terminal aus, danach geht es hier per Knopf.")


@router.get("/update")
def update_status(check: bool = False, admin: User = Depends(require_admin)):
    """Installierte Version, ob eine neuere da ist (mit check=true) und Stand eines laufenden Updates."""
    return _updater("GET", "/status" + ("?check=1" if check else ""))


@router.post("/update", status_code=202)
def start_update(admin: User = Depends(require_admin)):
    return _updater("POST", "/update")


# ---------- Hinweis unten in der Ecke ----------

_hint_lock = threading.Lock()
_hint = {"data": None, "checked": 0.0, "running": False}


def hint_from_status(st: dict) -> dict | None:
    if not st.get("behind"):
        return None
    changes = [c.split("  ", 1)[-1] for c in (st.get("changes") or [])][:8]
    return {"count": st["behind"], "changes": changes, "id": (st.get("changes") or [str(st["behind"])])[0],
            "security": any(SECURITY.search(c) for c in changes)}


def _refresh_hint() -> None:
    try:
        data = hint_from_status(_updater("GET", "/status?check=1", timeout=120))
    except Exception:  # kein Update-Dienst: kein Hinweis
        data = None
    with _hint_lock:
        _hint.update(data=data, checked=time.time(), running=False)


@router.get("/update/hint")
def update_hint(admin: User = Depends(require_admin)):
    """Gibt es eine neuere Version? Geprüft wird höchstens stündlich im Hintergrund."""
    if _hint["checked"] == 0 and not _hint["running"]:
        _refresh_hint()  # erster Aufruf nach dem Start: gleich prüfen, damit der Hinweis nicht eine Stunde wartet
    with _hint_lock:
        stale = time.time() - _hint["checked"] > 3600 and not _hint["running"]
        if stale:
            _hint["running"] = True
        data = _hint["data"]
    if stale:
        threading.Thread(target=_refresh_hint, daemon=True, name="update-hint").start()
    return data or {"count": 0}


# ---------- Sicherungen (liegen auf dem Server und werden bewusst nicht ausgeliefert) ----------

@router.get("/backups")
def list_backups(admin: User = Depends(require_admin)):
    return _updater("GET", "/backups")


@router.post("/backups", status_code=201)
def create_backup(admin: User = Depends(require_admin)):
    return _updater("POST", "/backups", timeout=300)
