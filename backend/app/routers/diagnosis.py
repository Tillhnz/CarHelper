"""Diagnose-Bericht (Carly) hochladen, Vorschau zeigen, ausgewählte Fehlercodes übernehmen."""
from __future__ import annotations

import asyncio
from datetime import date as Date
from urllib.parse import urlparse

import httpx

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import diagnosis
from .. import services as svc
from ..database import get_db
from ..integrations import carly
from ..models import User
from ..security import current_user
from ..views import own_vehicle

router = APIRouter(prefix="/api", tags=["diagnosis"])

MAX_FILE = 20_000_000


@router.post("/vehicles/{vid}/diagnosis/read")
async def read_report(vid: int, file: UploadFile = File(...), user: User = Depends(current_user),
                      db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    data = await file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Die Datei ist zu groß (höchstens 20 MB)")
    if not data:
        raise HTTPException(422, "Die Datei ist leer")
    try:
        res, how = await asyncio.to_thread(carly.read_report, data, file.content_type or "", file.filename or "", svc.today())
    except RuntimeError as e:
        raise HTTPException(422, str(e))
    return _preview(v, res, how)


ALLOWED_HOSTS = ("reports-html.mycarly.io",)


class LinkIn(BaseModel):
    url: str = Field(min_length=10, max_length=600)


@router.post("/vehicles/{vid}/diagnosis/read-link")
async def read_link(vid: int, body: LinkIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Carly teilt Berichte als Link. Nur Carlys eigene Berichtsseite wird abgerufen, nichts anderes."""
    v = own_vehicle(db, user, vid)
    u = urlparse(body.url.strip())
    if u.scheme != "https" or (u.hostname or "").lower() not in ALLOWED_HOSTS:
        raise HTTPException(422, "Das ist kein Link auf einen Carly-Bericht (reports-html.mycarly.io).")
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False) as c:
            r = await c.get(body.url.strip(), headers={"Accept-Language": "de"})
    except httpx.HTTPError as e:
        raise HTTPException(502, f"Carly nicht erreichbar: {e.__class__.__name__}") from e
    if r.status_code != 200 or len(r.content) > 3_000_000:
        raise HTTPException(422, "Der Bericht ließ sich nicht laden. Ist der Link noch gültig?")
    res = carly.parse_carly_html(r.text, svc.today())
    if res is None:
        raise HTTPException(422, "Die Seite sieht nicht wie ein Carly-Diagnosebericht aus.")
    return _preview(v, res, "carly-link")


def _preview(v, res: dict, how: str) -> dict:
    notes = []
    if res["vin"] and v.vin and res["vin"] != v.vin.upper():
        notes.append(f"Die FIN im Bericht ({res['vin']}) passt nicht zu diesem Fahrzeug.")
    km, _ = svc.current_odometer(v)
    if res["odometer"] and km and res["odometer"] < km - 500:
        notes.append("Der Kilometerstand im Bericht ist kleiner als der zuletzt eingetragene.")
    if not res["codes"]:
        notes.append("Im Bericht wurden keine Fehlercodes gefunden.")
    return {**res, "codes": diagnosis.mark_existing(v, res["codes"]), "notes": notes, "read_by": how}


class CodeIn(BaseModel):
    code: str = Field(min_length=2, max_length=20)
    description: str | None = Field(None, max_length=300)
    module: str | None = Field(None, max_length=80)
    status: str | None = Field(None, max_length=20)
    severity: str | None = Field(None, max_length=20)
    km: int | None = Field(None, ge=0, le=5_000_000)  # letztes Vorkommen


class ImportIn(BaseModel):
    codes: list[CodeIn] = Field(default_factory=list, max_length=300)
    date: Date | None = None
    odometer: int | None = Field(None, ge=0, le=5_000_000)
    close_missing: bool = False


@router.post("/vehicles/{vid}/diagnosis/import")
def import_report(vid: int, body: ImportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    res = diagnosis.import_codes(db, v, [c.model_dump() for c in body.codes], body.date, body.odometer,
                                 close_missing=body.close_missing)
    db.commit()
    return res
