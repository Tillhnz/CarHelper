"""Hintergrundarbeiten: Home Assistant abfragen, Paperless abholen, wiederkehrende Kosten buchen."""
from __future__ import annotations

import logging
import threading
import time

from sqlalchemy import select

from . import inbox, obd
from .clock import utcnow
from .config import settings
from .database import SessionLocal
from .integrations import homeassistant, paperless
from .models import User

log = logging.getLogger("carhelper.jobs")
_COMPARE = ("odometer_km", "fuel_pct", "battery_v", "speed_kmh", "running", "lat", "lon")


def poll_ha_user(db, user: User) -> int:
    n = 0
    for v in user.vehicles:
        if v.sold_date or not v.ha_entities:
            continue
        try:
            values = homeassistant.read_vehicle(user, v)
        except homeassistant.HAError as e:
            log.info("HA %s: %s", user.email, e)
            return n
        if not values:
            continue
        last = v.obd_latest or {}
        same = all(last.get(k) == values.get(k) for k in _COMPARE if k in values)
        if same and not obd.engine_running(values) and v.obd_last_seen:
            v.obd_last_seen = utcnow()  # nichts Neues: nur „gesehen“ merken, keinen Messpunkt speichern
            db.commit()
            continue
        obd.ingest(db, v, {"values": values}, source="ha")
        n += 1
    return n


def run_ha() -> None:
    with SessionLocal() as db:
        for user in db.scalars(select(User).where(User.ha_url.is_not(None), User.ha_token.is_not(None))).all():
            poll_ha_user(db, user)


def run_paperless() -> None:
    with SessionLocal() as db:
        for user in db.scalars(select(User).where(User.paperless_url.is_not(None), User.paperless_token.is_not(None))).all():
            try:
                paperless.sync(db, user)
            except paperless.PaperlessError as e:
                log.info("Paperless %s: %s", user.email, e)


def run_recurring() -> None:
    with SessionLocal() as db:
        inbox.book_recurring(db)


def run_geocode() -> None:
    from . import logbook
    with SessionLocal() as db:
        for user in db.scalars(select(User).where(User.geocode.is_(True))).all():
            logbook.label_trips(db, user)


def _loop():
    last_paperless = last_recurring = last_geo = 0.0
    while True:
        now = time.monotonic()
        for name, fn, due in (
            ("ha", run_ha, True),
            ("paperless", run_paperless, now - last_paperless >= settings.paperless_poll_minutes * 60),
            ("recurring", run_recurring, now - last_recurring >= 3600),
            ("geocode", run_geocode, now - last_geo >= 300),
        ):
            if not due:
                continue
            try:
                fn()
            except Exception:
                log.exception("Hintergrundarbeit %s", name)
            if name == "paperless":
                last_paperless = now
            if name == "recurring":
                last_recurring = now
            if name == "geocode":
                last_geo = now
        time.sleep(max(15, settings.ha_poll_seconds))


def start_background() -> None:
    if settings.jobs_enabled:
        threading.Thread(target=_loop, daemon=True, name="jobs").start()
