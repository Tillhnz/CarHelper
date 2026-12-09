"""Automatisierung: Eingang, Verbindungen (Paperless, Home Assistant, Tankerkönig), wiederkehrende Kosten, Scan."""
import re
import secrets
import threading
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import access, catalog, inbox
from ..database import SessionLocal, get_db
from ..integrations import homeassistant, ocr, paperless, parsers, tankerkoenig
from ..models import RecurringCost, Suggestion, User
from ..security import current_user
from ..views import iso, own, own_vehicle, utc

router = APIRouter(prefix="/api", tags=["automation"])


# ---------- Verbindungen ----------

def _url(v: str | None) -> str | None:
    if v is None or not v.strip():
        return None
    v = v.strip().rstrip("/")
    if not v.lower().startswith(("http://", "https://")):
        raise ValueError("Die Adresse muss mit http:// oder https:// beginnen")
    return v


class IntegrationsIn(BaseModel):
    auto_accept: bool = True
    paperless_url: str | None = Field(None, max_length=300)
    paperless_token: str | None = Field(None, max_length=200)  # leer lassen = unverändert
    paperless_tag: str | None = Field(None, max_length=100)
    ha_url: str | None = Field(None, max_length=300)
    ha_token: str | None = Field(None, max_length=400)
    tk_key: str | None = Field(None, max_length=64)
    geocode: bool | None = None  # None = unverändert
    clear: list[Literal["paperless", "ha", "tk"]] = []

    @field_validator("paperless_url", "ha_url")
    @classmethod
    def urls(cls, v):
        return _url(v)


def integrations_out(u: User, request: Request | None = None) -> dict:
    base = str(request.base_url).rstrip("/") if request else ""
    from ..config import settings
    public = settings.public_url.rstrip("/") if settings.public_url and "localhost" not in settings.public_url else base
    return {
        "auto_accept": u.auto_accept is not False,
        "paperless": {"url": u.paperless_url, "tag": u.paperless_tag or "Auto", "token_set": bool(u.paperless_token),
                      "checked": utc(u.paperless_checked),
                      "webhook": f"{public}/api/paperless/webhook/{u.paperless_hook}" if u.paperless_hook else None},
        "ha": {"url": u.ha_url, "token_set": bool(u.ha_token)},
        "tk": {"key_set": bool(u.tk_key)},
        "geocode": bool(u.geocode),
        "ocr": ocr.available(),
    }


@router.get("/integrations")
def get_integrations(request: Request, user: User = Depends(current_user)):
    return integrations_out(user, request)


@router.put("/integrations")
def save_integrations(data: IntegrationsIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.auto_accept = data.auto_accept
    if data.geocode is not None:
        user.geocode = data.geocode
    if "paperless" in data.clear:
        user.paperless_url = user.paperless_token = user.paperless_hook = None
        user.paperless_last_id = None
    else:
        if data.paperless_url != user.paperless_url:
            user.paperless_last_id = None  # neue Quelle: ab jetzt neue Belege
        user.paperless_url = data.paperless_url
        user.paperless_tag = (data.paperless_tag or "").strip() or None
        if data.paperless_token:
            user.paperless_token = data.paperless_token.strip()
        if user.paperless_url and not user.paperless_hook:
            user.paperless_hook = secrets.token_urlsafe(24)
    if "ha" in data.clear:
        user.ha_url = user.ha_token = None
    else:
        user.ha_url = data.ha_url
        if data.ha_token:
            user.ha_token = data.ha_token.strip()
    if "tk" in data.clear:
        user.tk_key = None
    elif data.tk_key:
        user.tk_key = data.tk_key.strip()
    db.commit()
    return integrations_out(user, request)


@router.post("/integrations/paperless/test")
def paperless_test(user: User = Depends(current_user)):
    try:
        return paperless.test(user)
    except paperless.PaperlessError as e:
        raise HTTPException(502, str(e))


@router.post("/integrations/paperless/sync")
def paperless_sync(backfill: bool = False, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        first = user.paperless_last_id is None and not backfill
        n = paperless.sync(db, user, backfill=backfill)
        if first:
            n = paperless.sync(db, user)
        return {"imported": n}
    except paperless.PaperlessError as e:
        raise HTTPException(502, str(e))


@router.post("/paperless/webhook/{hook}", status_code=202)
async def paperless_webhook(hook: str, request: Request, db: Session = Depends(get_db)):
    """Aufruf aus einem Paperless-Workflow („Dokument hinzugefügt“ → Webhook). Holt den Beleg im Hintergrund."""
    user = db.scalar(select(User).where(User.paperless_hook == hook)) if len(hook) >= 16 else None
    if user is None:
        raise HTTPException(404, "Unbekannt")
    raw = (await request.body())[:20000].decode("utf-8", "ignore")
    m = re.search(r"/documents/(\d+)", raw) or re.search(r'"(?:doc_?id|document_id|id)"\s*:\s*"?(\d+)', raw)
    doc_id = int(m.group(1)) if m else None
    uid = user.id

    def work():
        with SessionLocal() as s:
            u = s.get(User, uid)
            try:
                paperless.sync(s, u, doc_id=doc_id) if doc_id else paperless.sync(s, u)
            except paperless.PaperlessError:
                pass
    threading.Thread(target=work, daemon=True).start()
    return {"queued": True, "document": doc_id}


@router.post("/integrations/ha/test")
def ha_test(user: User = Depends(current_user)):
    try:
        return homeassistant.test(user)
    except homeassistant.HAError as e:
        raise HTTPException(502, str(e))


@router.get("/integrations/ha/entities")
def ha_entities(user: User = Depends(current_user)):
    try:
        return {"fields": homeassistant.FIELDS, "entities": homeassistant.entities(user)}
    except homeassistant.HAError as e:
        raise HTTPException(502, str(e))


class HaMappingIn(BaseModel):
    entities: dict[Literal["odometer", "fuel", "battery", "speed", "running", "location"], str | None]


@router.put("/vehicles/{vid}/ha")
def save_ha_mapping(vid: int, data: HaMappingIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid, need="owner")  # die Entitäten gehören zum Home Assistant des Besitzers
    clean = {k: e.strip() for k, e in data.entities.items() if e and e.strip()}
    v.ha_entities = clean or None
    db.commit()
    if clean and user.ha_url:
        from ..jobs import poll_ha_user
        try:
            poll_ha_user(db, user)
        except Exception:
            pass
    return {"entities": v.ha_entities or {}}


@router.post("/integrations/tk/test")
def tk_test(user: User = Depends(current_user)):
    if not user.tk_key:
        raise HTTPException(400, "Kein Tankerkönig-Schlüssel hinterlegt")
    try:
        return {"ok": tankerkoenig.test(user.tk_key)}
    except tankerkoenig.TKError as e:
        raise HTTPException(502, str(e))


# ---------- Eingang ----------

def suggestion_out(s: Suggestion, user: User) -> dict:
    v = next((x for x in access.vehicles_for(user) if x.id == s.vehicle_id), None)
    return {
        "id": s.id, "kind": s.kind, "source": s.source, "status": s.status, "title": s.title, "data": s.data,
        "notes": s.notes or [], "complete": bool(s.complete), "document_url": s.document_url,
        "vehicle_id": s.vehicle_id, "vehicle_name": v.name if v else None, "plate": v.plate if v else None,
        "happened_at": utc(s.happened_at), "created_at": utc(s.created_at), "entry_type": s.entry_type, "entry_id": s.entry_id,
    }


@router.get("/inbox")
def list_inbox(status: str = "open", user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Suggestion).where(Suggestion.user_id == user.id)
    if status != "all":
        q = q.where(Suggestion.status == status)
    rows = db.scalars(q.order_by(Suggestion.created_at.desc()).limit(200)).all()
    return [suggestion_out(s, user) for s in rows]


@router.get("/inbox/count")
def inbox_count(user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.scalar(select(func.count()).select_from(Suggestion).where(Suggestion.user_id == user.id, Suggestion.status == "open"))
    return {"open": n or 0}


def _own_suggestion(db: Session, user: User, sid: int) -> Suggestion:
    s = db.get(Suggestion, sid)
    if s is None or s.user_id != user.id:
        raise HTTPException(404, "Nicht gefunden")
    return s


class AcceptIn(BaseModel):
    vehicle_id: int | None = None
    data: dict | None = None


@router.post("/inbox/{sid}/accept")
def accept(sid: int, body: AcceptIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _own_suggestion(db, user, sid)
    if s.status != "open":
        raise HTTPException(409, "Schon erledigt")
    if body.vehicle_id:
        own_vehicle(db, user, body.vehicle_id)
    try:
        entry_type, entry_id = inbox.accept(db, user, s, body.data, body.vehicle_id)
    except (ValueError, KeyError) as e:
        db.rollback()
        raise HTTPException(422, str(e))
    db.commit()
    return suggestion_out(s, user)


class LinkIn(BaseModel):
    entry_type: Literal["fuel", "service", "expense", "vehicle"]
    entry_id: int


@router.post("/inbox/{sid}/link")
def link(sid: int, body: LinkIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Nach dem Speichern im Formular: Vorschlag als erledigt markieren und mit dem Eintrag verknüpfen."""
    s = _own_suggestion(db, user, sid)
    s.status, s.entry_type, s.entry_id = "accepted", body.entry_type, body.entry_id
    db.commit()
    return suggestion_out(s, user)


@router.post("/inbox/{sid}/dismiss")
def dismiss(sid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _own_suggestion(db, user, sid)
    s.status = "dismissed"
    db.commit()
    return suggestion_out(s, user)


@router.post("/inbox/{sid}/reopen")
def reopen(sid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _own_suggestion(db, user, sid)
    if s.status == "dismissed":
        s.status = "open"
        db.commit()
    return suggestion_out(s, user)


# ---------- Wiederkehrende Kosten ----------

class RecurringIn(BaseModel):
    category: Literal["versicherung", "steuer", "reparatur", "teile", "reifen", "pflege", "parken", "maut",
                      "pruefung", "camping", "sonstiges"]
    amount: float = Field(gt=0, le=1_000_000)
    interval_months: int = Field(12, ge=1, le=60)
    next_date: date
    note: str | None = Field(None, max_length=300)
    active: bool = True


def recurring_out(r: RecurringCost) -> dict:
    return {"id": r.id, "vehicle_id": r.vehicle_id, "category": r.category,
            "category_label": catalog.EXPENSE_CATEGORIES.get(r.category, r.category), "amount": r.amount,
            "interval_months": r.interval_months, "next_date": iso(r.next_date), "note": r.note, "active": r.active is not False}


@router.get("/vehicles/{vid}/recurring")
def list_recurring(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    return [recurring_out(r) for r in sorted(v.recurring, key=lambda r: r.next_date)]


@router.post("/vehicles/{vid}/recurring", status_code=201)
def create_recurring(vid: int, data: RecurringIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    r = RecurringCost(vehicle_id=v.id, **data.model_dump())
    db.add(r)
    db.commit()
    inbox.book_recurring(db)
    db.refresh(r)
    return recurring_out(r)


@router.put("/recurring/{rid}")
def update_recurring(rid: int, data: RecurringIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = own(db, user, RecurringCost, rid)
    for k, val in data.model_dump().items():
        setattr(r, k, val)
    db.commit()
    inbox.book_recurring(db)
    db.refresh(r)
    return recurring_out(r)


@router.delete("/recurring/{rid}", status_code=204)
def delete_recurring(rid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(own(db, user, RecurringCost, rid))
    db.commit()


# ---------- Fahrzeugschein scannen ----------

MAX_IMAGE = 15_000_000


@router.post("/scan/registration")
async def scan_registration(file: UploadFile = File(...), user: User = Depends(current_user)):
    if not ocr.available():
        raise HTTPException(503, "Texterkennung ist auf diesem Server nicht installiert")
    data = await file.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE:
        raise HTTPException(413, "Das Bild ist zu groß (höchstens 15 MB)")
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(415, "Bitte ein Foto (JPG oder PNG) wählen")
    suffix = ".png" if "png" in (file.content_type or "") else ".jpg"
    import asyncio
    try:
        text = await asyncio.to_thread(ocr.image_to_text, data, suffix)
    except RuntimeError as e:
        raise HTTPException(500, str(e))
    res = parsers.parse_registration(text)
    return {"data": res["data"], "notes": res["notes"], "chars": len(text)}


@router.post("/scan/text")
def scan_text(body: dict, user: User = Depends(current_user)):
    """Erkannten Text deuten (zum Ausprobieren und für Tests)."""
    text = str(body.get("text", ""))[:50000]
    return parsers.parse_document(text)

