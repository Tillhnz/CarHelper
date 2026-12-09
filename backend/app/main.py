import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from . import access, jobs, notify, updatewatch
from .config import settings
from .database import Base, engine, ensure_columns
from .routers import admin, auth, automation, diagnosis, entries, logbook as logbook_router, models_db, obd as obd_router, sharing, stats, tires, vehicles

log = logging.getLogger("carhelper")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.secret_key in ("dev-secret-change-me", "bitte-aendern") or len(settings.secret_key) < 16:
        log.warning("SECRET_KEY ist unsicher. Setze einen langen Zufallswert (openssl rand -hex 32).")
    Base.metadata.create_all(engine)
    ensure_columns()
    notify.start_background()
    jobs.start_background()
    updatewatch.start_background()
    yield


app = FastAPI(title="CarHelper", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1024)


@app.middleware("http")
async def guard(request, call_next):
    """API-Antworten enthalten persönliche Daten: nicht zwischenspeichern, Inhaltstyp nicht erraten lassen."""
    access.request_method.set(request.method)  # Lesen oder Schreiben für die Rechteprüfung
    try:
        response = await call_next(request)
    except Exception:
        log.exception("Unbehandelter Fehler bei %s %s", request.method, request.url.path)
        response = JSONResponse({"detail": "Interner Serverfehler"}, status_code=500)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


for r in (auth, vehicles, entries, tires, obd_router, stats, automation, admin, models_db, diagnosis, logbook_router, sharing):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
