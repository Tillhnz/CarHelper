"""Auswertung je Fahrzeug: Verbrauch, Kosten je Monat, Kosten je km."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import catalog
from .. import services as svc
from ..database import get_db
from ..models import User
from ..security import current_user
from ..views import own_vehicle

router = APIRouter(prefix="/api", tags=["stats"])


@router.get("/stats/{vid}")
def stats(vid: int, months: int = 12, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = own_vehicle(db, user, vid)
    months = max(3, min(months, 60))
    cons = svc.consumption_summary(v)
    costs = svc.cost_summary(v)
    return {
        "consumption": cons,
        "costs": costs,
        "category_labels": {**catalog.EXPENSE_CATEGORIES, "tanken": "Tanken", "werkstatt": "Werkstatt und Wartung"},
        "monthly": svc.monthly_costs(v, months),
        "km_per_day": round(svc.km_per_day(v), 1) if svc.km_per_day(v) else None,
    }
