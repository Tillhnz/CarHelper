"""Erinnerungen per ntfy: fällige Wartungen, Fristen und eine schwache Batterie.

Jeder Planpunkt wird je Stufe (bald, fällig) nur einmal gemeldet. Ist er wieder in Ordnung, wird die nächste
Fälligkeit neu gemeldet. Gesendet wird einmal am Tag ab REMINDER_HOUR (Ortszeit), die Batterie sofort.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import obd
from . import services as svc
from .config import settings
from .database import SessionLocal
from .models import User, Vehicle

log = logging.getLogger("carhelper.notify")
RANK = {"soon": 1, "due": 2}
TEXT = {"soon": "bald fällig", "due": "fällig"}
CHECK_INTERVAL_S = 900


def send_ntfy(topic: str, title: str, message: str, priority: str = "default") -> bool:
    try:
        # JSON-Variante: Umlaute in Titel und Text gehen ohne Header-Kodierung durch
        r = httpx.post(settings.ntfy_server.rstrip("/"), timeout=10, json={
            "topic": topic, "title": title, "message": message, "tags": ["car"],
            "priority": {"default": 3, "high": 4}.get(priority, 3),
        })
        return r.status_code < 300
    except httpx.HTTPError:
        return False


def collect(db: Session, user: User, record: bool = True) -> list[str]:
    """Zeilen für alle Punkte, deren Stufe seit der letzten Meldung schlechter geworden ist."""
    lines = []
    for v in user.vehicles:
        if v.sold_date:
            continue
        for item, st in svc.plan(v):
            now, seen = RANK.get(st.status, 0), RANK.get(item.notified_status or "", 0)
            if now > seen:
                when = f" (bis {st.effective_date.strftime('%d.%m.%Y')})" if st.effective_date and st.status == "soon" else ""
                lines.append(f"{v.name}: {item.title} {TEXT[st.status]}{when}")
            if record and now != seen:
                item.notified_status = st.status if now else None
    if record:
        db.commit()
    return lines


def battery_check(db: Session, vehicle: Vehicle) -> None:
    """Nach einem OBD-Messpunkt: schwache Ruhespannung einmal melden, bis sie sich erholt."""
    state = obd.battery_state(vehicle.obd_latest)
    if state is None:
        return
    user = vehicle.user
    if state in ("soon", "due") and vehicle.obd_battery_notified != state:
        if settings.reminders_enabled and user.ntfy_topic and user.reminders is not False:
            volt = vehicle.obd_latest.get("battery_v")
            send_ntfy(user.ntfy_topic, f"{vehicle.name}: Batterie schwach",
                      f"Ruhespannung {volt:.1f} V. {'Bitte bald laden.' if state == 'soon' else 'Startprobleme möglich, jetzt laden.'}",
                      "high" if state == "due" else "default")
        vehicle.obd_battery_notified = state
        db.commit()
    elif state == "ok" and vehicle.obd_battery_notified:
        vehicle.obd_battery_notified = None
        db.commit()


def run_once(now: datetime | None = None) -> int:
    sent = 0
    with SessionLocal() as db:
        for user in db.scalars(select(User).where(User.ntfy_topic.is_not(None))).all():
            if user.reminders is False:
                continue
            lines = collect(db, user)
            if lines and send_ntfy(user.ntfy_topic, "CarHelper: Das steht an", "\n".join(lines)):
                sent += 1
    return sent


def _loop():
    last_day = None
    while True:
        try:
            local = datetime.now(ZoneInfo(settings.timezone))
            if local.hour >= settings.reminder_hour and last_day != local.date():
                run_once()
                last_day = local.date()
            if settings.obd_enabled and local.hour == 3:
                with SessionLocal() as db:
                    obd.prune(db, settings.obd_retention_days)
        except Exception:
            log.exception("Erinnerungen")
        time.sleep(CHECK_INTERVAL_S)


def start_background() -> None:
    if settings.reminders_enabled:
        threading.Thread(target=_loop, daemon=True, name="reminders").start()
