"""Paperless-ngx: neue Belege mit dem Auto-Tag abholen und als Vorschläge in den Eingang legen.

Abgeholt wird regelmäßig (alle 10 Minuten) und sofort, wenn ein Paperless-Workflow den Webhook aufruft.
Gebraucht werden nur Adresse, API-Token und der Name des Tags, mit dem Auto-Belege markiert sind.
"""
from __future__ import annotations

import logging
from datetime import datetime

import httpx
from sqlalchemy.orm import Session

from .. import inbox
from ..clock import utcnow
from ..models import User
from . import parsers

log = logging.getLogger("carhelper.paperless")
TIMEOUT = 15


class PaperlessError(Exception):
    pass


def _client(user: User) -> httpx.Client:
    if not (user.paperless_url and user.paperless_token):
        raise PaperlessError("Paperless ist nicht eingerichtet")
    return httpx.Client(base_url=user.paperless_url.rstrip("/"), timeout=TIMEOUT,
                        headers={"Authorization": f"Token {user.paperless_token}", "Accept": "application/json"})


def _request(c: httpx.Client, path: str, params: dict | None) -> httpx.Response:
    try:
        return c.get(path, params=params)
    except httpx.HTTPError as e:
        raise PaperlessError(f"Paperless nicht erreichbar: {e.__class__.__name__}") from e


def _negotiate(c: httpx.Client, path: str, params: dict | None, first: httpx.Response) -> httpx.Response:
    """Paperless lehnt die angefragte API-Version mit 406 ab (alte Versionen werden nach und nach entfernt).

    Gelesen werden nur id, title, content und created – die sind in allen Versionen gleich. Also die Version
    nehmen, die der Server selbst nennt, sonst von neu nach alt durchprobieren.
    """
    candidates = [v for v in (first.headers.get("X-Api-Version"),) if v and v.isdigit()]
    candidates += [str(v) for v in range(20, 0, -1) if str(v) not in candidates]
    r = first
    for v in candidates:
        c.headers["Accept"] = f"application/json; version={v}"
        r = _request(c, path, params)
        if r.status_code != 406:
            log.info("Paperless: API-Version %s", v)
            return r
    return r


def _get(c: httpx.Client, path: str, params: dict | None = None) -> dict:
    r = _request(c, path, params)
    if r.status_code == 406:
        r = _negotiate(c, path, params, r)
    if r.status_code == 406:
        raise PaperlessError("Paperless akzeptiert keine API-Version, die CarHelper kennt")
    if r.status_code in (401, 403):
        raise PaperlessError("Paperless lehnt den Token ab")
    if r.status_code >= 400:
        raise PaperlessError(f"Paperless antwortet mit {r.status_code}")
    return r.json()


def test(user: User) -> dict:
    with _client(user) as c:
        tags = _get(c, "/api/tags/", {"name__iexact": user.paperless_tag or "Auto", "page_size": 1})
        docs = _get(c, "/api/documents/", {"tags__name__iexact": user.paperless_tag or "Auto", "page_size": 1})
    return {"tag_found": bool(tags.get("count")), "documents": docs.get("count", 0)}


def doc_url(user: User, doc_id: int) -> str:
    return f"{user.paperless_url.rstrip('/')}/documents/{doc_id}/details"


def _local_to_utc(day: str, hm: str | None) -> datetime:
    from zoneinfo import ZoneInfo
    from ..config import settings
    local = datetime.fromisoformat(f"{day}T{hm or '12:00'}").replace(tzinfo=ZoneInfo(settings.timezone))
    return local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


def import_document(db: Session, user: User, doc: dict) -> bool:
    text = "\n".join(x for x in (doc.get("title"), doc.get("content")) if x)
    if not text.strip():
        return False
    res = parsers.parse_document(text)
    vehicle, certain = inbox.match_vehicle(user, text)
    data, notes = res["data"], list(res["notes"])
    if res["kind"] == "fuel" and data.get("odometer") is None:
        notes.append("Kilometerstand fehlt")
    created = doc.get("created") or doc.get("created_date")
    happened = None
    if data.get("date"):
        happened = _local_to_utc(data["date"], data.get("time"))
    elif created:
        try:
            happened = datetime.fromisoformat(str(created)[:19])
            data["date"] = happened.date().isoformat()
        except ValueError:
            pass
    s = inbox.add(db, user, kind=res["kind"], source="paperless", data=data, notes=notes, vehicle=vehicle, certain=certain,
                  document_url=doc_url(user, doc["id"]), external_id=f"paperless:{doc['id']}", happened_at=happened)
    return s is not None


def _tagged(c: httpx.Client, user: User, above: int, max_pages: int = 20) -> list[dict]:
    """Dokumente mit dem Auto-Tag und einer ID über `above`, älteste zuerst."""
    out, page = [], 1
    while page <= max_pages:
        data = _get(c, "/api/documents/", {"tags__name__iexact": user.paperless_tag or "Auto", "ordering": "-id",
                                           "page_size": 50, "page": page})
        batch = data.get("results", [])
        out += [d for d in batch if d["id"] > above]
        if not data.get("next") or any(d["id"] <= above for d in batch):
            break
        page += 1
    return sorted(out, key=lambda d: d["id"])


def sync(db: Session, user: User, doc_id: int | None = None, backfill: bool = False) -> int:
    """Holt neue Belege. Beim ersten Mal nur den Stand merken, ältere Belege nur auf Wunsch (backfill)."""
    n = 0
    with _client(user) as c:
        if doc_id:
            doc = _get(c, f"/api/documents/{doc_id}/")
            n += import_document(db, user, doc)
        else:
            if backfill:
                user.paperless_last_id = 0
            if user.paperless_last_id is None:
                latest = _tagged(c, user, -1, max_pages=1)
                user.paperless_last_id = max((d["id"] for d in latest), default=0)
            else:
                for doc in _tagged(c, user, user.paperless_last_id):
                    n += import_document(db, user, doc)
                    user.paperless_last_id = max(user.paperless_last_id or 0, doc["id"])
    user.paperless_checked = utcnow()
    db.commit()
    return n
