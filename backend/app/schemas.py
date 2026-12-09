"""Eingaben der API. Ausgaben sind schlichte Wörterbücher (siehe routers)."""
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

Body = Literal["kleinwagen", "limousine", "kombi", "suv", "van", "transporter", "camper", "sonstiges"]
Fuel = Literal["benzin", "diesel", "hybrid", "elektro", "lpg", "cng"]
Gear = Literal["manuell", "automatik"]
Icon = Literal["limousine", "kombi", "kleinwagen", "sportwagen", "suv", "van", "transporter", "camper"]


def _not_future(v: date) -> date:
    if v > date.today() + timedelta(days=1):
        raise ValueError("Das Datum liegt in der Zukunft")
    return v


def _url(v: str | None) -> str | None:
    if v is None or not v.strip():
        return None
    v = v.strip()
    if not v.lower().startswith(("http://", "https://")):
        raise ValueError("Der Link muss mit http:// oder https:// beginnen")
    return v


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)
    invite: str | None = Field(None, max_length=100)  # Einladungslink: erlaubt die Registrierung auch, wenn sie zu ist
    name: str | None = Field(None, max_length=80)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=200)


class PasswordConfirmIn(BaseModel):
    password: str


class SettingsIn(BaseModel):
    ntfy_topic: str | None = Field(None, max_length=200)
    reminders: bool = True

    @field_validator("ntfy_topic")
    @classmethod
    def topic(cls, v):
        if v is None or not v.strip():
            return None
        v = v.strip()
        if not all(c.isalnum() or c in "-_" for c in v):
            raise ValueError("Das Thema darf nur Buchstaben, Ziffern, - und _ enthalten")
        return v


class VehicleIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    make: str | None = Field(None, max_length=80)
    model: str | None = Field(None, max_length=80)
    variant: str | None = Field(None, max_length=120)
    body: Body = "kombi"
    fuel: Fuel = "benzin"
    transmission: Gear = "manuell"
    icon: Icon | None = None  # Symbol; leer = passend zur Bauform
    year: int | None = Field(None, ge=1900, le=2100)
    first_registration: date | None = None
    plate: str | None = Field(None, max_length=20)
    vin: str | None = Field(None, max_length=17)
    engine_code: str | None = Field(None, max_length=20)
    power_kw: int | None = Field(None, ge=1, le=2000)
    tank_liters: float | None = Field(None, gt=0, le=1000)
    purchase_date: date | None = None
    purchase_price: float | None = Field(None, ge=0)
    purchase_km: int | None = Field(None, ge=0, le=5_000_000)
    sold_date: date | None = None
    sale_price: float | None = Field(None, ge=0)
    notes: str | None = Field(None, max_length=5000)

    @field_validator("plate")
    @classmethod
    def plate_upper(cls, v):
        return v.strip().upper() if v and v.strip() else None

    @field_validator("vin")
    @classmethod
    def vin_upper(cls, v):
        return v.strip().upper() if v and v.strip() else None


class VehicleCreate(VehicleIn):
    current_km: int | None = Field(None, ge=0, le=5_000_000)
    default_plan: bool = True
    hu_due: date | None = None  # Fälligkeit laut Plakette
    profile: dict | None = None  # Modelldatenbank: {model, engine, gearbox, regime, awd}


class ItemIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    kind: Literal["service", "deadline"] = "service"
    interval_km: int | None = Field(None, ge=1, le=1_000_000)
    interval_months: int | None = Field(None, ge=1, le=240)
    base_date: date | None = None
    base_km: int | None = Field(None, ge=0, le=5_000_000)
    due_date: date | None = None
    hint: str | None = Field(None, max_length=2000)
    active: bool = True


class ServiceIn(BaseModel):
    date: date
    odometer: int | None = Field(None, ge=0, le=5_000_000)
    title: str = Field(min_length=1, max_length=200)
    workshop: str | None = Field(None, max_length=120)
    cost: float | None = Field(None, ge=0, le=1_000_000)
    note: str | None = Field(None, max_length=5000)
    document_url: str | None = Field(None, max_length=500)
    item_ids: list[int] = []

    @field_validator("document_url")
    @classmethod
    def doc_url(cls, v):
        return _url(v)

    @field_validator("date")
    @classmethod
    def not_future(cls, v):
        return _not_future(v)


class FuelIn(BaseModel):
    date: date
    odometer: int = Field(ge=0, le=5_000_000)
    liters: float = Field(gt=0, le=2000)
    total_cost: float | None = Field(None, ge=0, le=100_000)
    full: bool = True
    missed: bool = False
    station: str | None = Field(None, max_length=120)
    note: str | None = Field(None, max_length=300)

    @field_validator("date")
    @classmethod
    def not_future(cls, v):
        return _not_future(v)


class ExpenseIn(BaseModel):
    date: date
    category: Literal["versicherung", "steuer", "reparatur", "teile", "reifen", "pflege", "parken", "maut",
                      "pruefung", "camping", "sonstiges"]
    amount: float = Field(gt=0, le=1_000_000)
    odometer: int | None = Field(None, ge=0, le=5_000_000)
    note: str | None = Field(None, max_length=300)
    document_url: str | None = Field(None, max_length=500)

    @field_validator("document_url")
    @classmethod
    def doc_url(cls, v):
        return _url(v)

    @field_validator("date")
    @classmethod
    def not_future(cls, v):
        return _not_future(v)


class ReadingIn(BaseModel):
    date: date
    km: int = Field(ge=0, le=5_000_000)
    note: str | None = Field(None, max_length=300)

    @field_validator("date")
    @classmethod
    def not_future(cls, v):
        return _not_future(v)


class TireSetIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    season: Literal["sommer", "winter", "ganzjahr"] = "sommer"
    brand: str | None = Field(None, max_length=60)
    model: str | None = Field(None, max_length=80)
    size: str | None = Field(None, max_length=30)
    dot: str | None = Field(None, pattern=r"^\d{4}$")
    on_rims: bool = False
    storage: str | None = Field(None, max_length=120)
    retired: bool = False
    note: str | None = Field(None, max_length=300)

    @field_validator("dot", mode="before")
    @classmethod
    def empty_dot(cls, v):
        return v.strip() if isinstance(v, str) and v.strip() else None


class MountIn(BaseModel):
    date: date
    km: int | None = Field(None, ge=0, le=5_000_000)

    @field_validator("date")
    @classmethod
    def not_future(cls, v):
        return _not_future(v)


class TreadIn(BaseModel):
    date: date
    mm: float = Field(ge=0, le=20)

    @field_validator("date")
    @classmethod
    def not_future(cls, v):
        return _not_future(v)


class DtcIn(BaseModel):
    date: date
    code: str = Field(min_length=1, max_length=20)
    description: str | None = Field(None, max_length=300)
    module: str | None = Field(None, max_length=80)
    status: Literal["open", "fixed", "ignored"] = "open"
    source: Literal["manual", "carly", "obd", "paperless", "scan"] = "manual"
    odometer: int | None = Field(None, ge=0, le=5_000_000)
    note: str | None = Field(None, max_length=5000)

    @field_validator("date")
    @classmethod
    def not_future(cls, v):
        return _not_future(v)


class TripIn(BaseModel):
    purpose: Literal["privat", "beruflich", "arbeitsweg"] | None = None
    note: str | None = Field(None, max_length=300)
