"""Datenmodell. Alles hängt an einem Fahrzeug, das Fahrzeug an einem Konto."""
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .clock import utcnow
from .database import Base


def _now() -> datetime:
    return utcnow()


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str | None] = mapped_column(String(80))  # Anzeigename, z. B. als Fahrer im Fahrtenbuch
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10), default="user")
    active: Mapped[bool | None] = mapped_column(Boolean, default=True)
    token_version: Mapped[int | None] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    ntfy_topic: Mapped[str | None] = mapped_column(String(200))
    reminders: Mapped[bool | None] = mapped_column(Boolean, default=True)
    last_vehicle_id: Mapped[int | None] = mapped_column(Integer)  # für „Erfassen“ vorausgewählt
    # Verbindungen (Schlüssel werden nie an die Oberfläche zurückgegeben)
    auto_accept: Mapped[bool | None] = mapped_column(Boolean, default=True)
    paperless_url: Mapped[str | None] = mapped_column(String(300))
    paperless_token: Mapped[str | None] = mapped_column(String(200))
    paperless_tag: Mapped[str | None] = mapped_column(String(100))
    paperless_last_id: Mapped[int | None] = mapped_column(Integer)
    paperless_hook: Mapped[str | None] = mapped_column(String(64), index=True)  # Schlüssel für den Webhook
    paperless_checked: Mapped[datetime | None] = mapped_column(DateTime)
    ha_url: Mapped[str | None] = mapped_column(String(300))
    ha_token: Mapped[str | None] = mapped_column(String(400))
    tk_key: Mapped[str | None] = mapped_column(String(64))
    geocode: Mapped[bool | None] = mapped_column(Boolean, default=False)  # Adressen über OpenStreetMap ermitteln

    vehicles: Mapped[list["Vehicle"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    suggestions: Mapped[list["Suggestion"]] = relationship(cascade="all, delete-orphan")
    places: Mapped[list["Place"]] = relationship(cascade="all, delete-orphan")
    shares: Mapped[list["VehicleShare"]] = relationship(back_populates="user", cascade="all, delete-orphan",
                                                        foreign_keys="VehicleShare.user_id")


class VehicleShare(Base):
    """Ein Fahrzeug, das ein anderes Konto mitbenutzt. role: edit (eintragen) oder view (nur ansehen)."""
    __tablename__ = "vehicle_shares"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(10), default="edit")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    vehicle: Mapped["Vehicle"] = relationship(back_populates="shares")
    user: Mapped[User] = relationship(back_populates="shares", foreign_keys=[user_id])


class AuthToken(Base):
    """Einmal-Link: Einladung (neues Konto, optional mit geteiltem Fahrzeug) oder Passwort neu setzen."""
    __tablename__ = "auth_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))  # invite | reset
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))  # bei reset
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"))  # bei invite
    share_role: Mapped[str | None] = mapped_column(String(10))
    note: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
    used_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class Place(Base):
    """Eigener Ort fürs Fahrtenbuch (Zuhause, Büro …). Fahrten, die dort beginnen oder enden, tragen den Namen."""
    __tablename__ = "places"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    address: Mapped[str | None] = mapped_column(String(200))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    radius_m: Mapped[int] = mapped_column(Integer, default=150)
    purpose: Mapped[str | None] = mapped_column(String(12))  # Fahrten dorthin bekommen diesen Zweck vorgeschlagen


class Vehicle(Base):
    __tablename__ = "vehicles"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    make: Mapped[str | None] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(80))
    variant: Mapped[str | None] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(String(20), default="kombi")
    fuel: Mapped[str] = mapped_column(String(20), default="benzin")
    transmission: Mapped[str] = mapped_column(String(20), default="manuell")
    icon: Mapped[str | None] = mapped_column(String(20))
    year: Mapped[int | None] = mapped_column(Integer)
    first_registration: Mapped[date | None] = mapped_column(Date)
    plate: Mapped[str | None] = mapped_column(String(20))
    vin: Mapped[str | None] = mapped_column(String(17))
    engine_code: Mapped[str | None] = mapped_column(String(20))
    power_kw: Mapped[int | None] = mapped_column(Integer)
    tank_liters: Mapped[float | None] = mapped_column(Float)
    purchase_date: Mapped[date | None] = mapped_column(Date)
    purchase_price: Mapped[float | None] = mapped_column(Float)
    purchase_km: Mapped[int | None] = mapped_column(Integer)
    sold_date: Mapped[date | None] = mapped_column(Date)
    sale_price: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int | None] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    # OBD: Schlüssel nur als SHA-256-Wert, die letzten Werte zum schnellen Anzeigen
    obd_token_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    obd_token_hint: Mapped[str | None] = mapped_column(String(8))
    obd_last_seen: Mapped[datetime | None] = mapped_column(DateTime)
    obd_latest: Mapped[dict | None] = mapped_column(JSON)
    obd_battery_notified: Mapped[str | None] = mapped_column(String(10))
    # Home Assistant: welche Entität liefert welchen Wert (odometer, fuel, battery, location, speed, running)
    ha_entities: Mapped[dict | None] = mapped_column(JSON)
    # Modelldatenbank: {model, engine, gearbox, regime, awd}, Grundlage für vorgeschlagene Intervalle
    profile: Mapped[dict | None] = mapped_column(JSON)

    user: Mapped[User] = relationship(back_populates="vehicles")
    items: Mapped[list["ServiceItem"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    services: Mapped[list["ServiceEvent"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    fuel_entries: Mapped[list["FuelEntry"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    expenses: Mapped[list["Expense"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    readings: Mapped[list["OdometerReading"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    tire_sets: Mapped[list["TireSet"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    dtcs: Mapped[list["DtcEntry"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    trips: Mapped[list["Trip"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    samples: Mapped[list["ObdSample"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    recurring: Mapped[list["RecurringCost"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    suggestions: Mapped[list["Suggestion"]] = relationship(cascade="all, delete-orphan", overlaps="suggestions")
    shares: Mapped[list["VehicleShare"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")


class OdometerReading(Base):
    """Kilometerstand ohne anderen Anlass (Lücken füllen) oder als Tageswert aus OBD."""
    __tablename__ = "odometer_readings"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    km: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(10), default="manual")
    note: Mapped[str | None] = mapped_column(String(300))
    vehicle: Mapped[Vehicle] = relationship(back_populates="readings")


class ServiceItem(Base):
    """Ein Punkt im Wartungsplan (Ölwechsel, HU, Zahnriemen …) mit Intervall nach km und/oder Monaten."""
    __tablename__ = "service_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    key: Mapped[str] = mapped_column(String(30), default="custom")
    title: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(10), default="service")  # service | deadline
    interval_km: Mapped[int | None] = mapped_column(Integer)
    interval_months: Mapped[int | None] = mapped_column(Integer)
    # Ausgangspunkt ohne Werkstatt-Eintrag (z. B. „zuletzt gemacht bei 180.000 km“)
    base_date: Mapped[date | None] = mapped_column(Date)
    base_km: Mapped[int | None] = mapped_column(Integer)
    # Feste Fälligkeit, z. B. HU laut Plakette. Gilt, solange kein späterer Eintrag existiert.
    due_date: Mapped[date | None] = mapped_column(Date)
    hint: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool | None] = mapped_column(Boolean, default=True)
    position: Mapped[int | None] = mapped_column(Integer, default=0)
    notified_status: Mapped[str | None] = mapped_column(String(10))

    vehicle: Mapped[Vehicle] = relationship(back_populates="items")
    links: Mapped[list["ServiceLink"]] = relationship(back_populates="item", cascade="all, delete-orphan")


class ServiceEvent(Base):
    """Ein Werkstattbesuch oder eine eigene Wartung. Erledigt einen oder mehrere Planpunkte."""
    __tablename__ = "service_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    odometer: Mapped[int | None] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    workshop: Mapped[str | None] = mapped_column(String(120))
    cost: Mapped[float | None] = mapped_column(Float)
    note: Mapped[str | None] = mapped_column(Text)
    document_url: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    vehicle: Mapped[Vehicle] = relationship(back_populates="services")
    links: Mapped[list["ServiceLink"]] = relationship(back_populates="event", cascade="all, delete-orphan")


class ServiceLink(Base):
    __tablename__ = "service_links"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("service_events.id"), index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("service_items.id"), index=True)
    event: Mapped[ServiceEvent] = relationship(back_populates="links")
    item: Mapped[ServiceItem] = relationship(back_populates="links")


class FuelEntry(Base):
    __tablename__ = "fuel_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    odometer: Mapped[int] = mapped_column(Integer)
    liters: Mapped[float] = mapped_column(Float)
    total_cost: Mapped[float | None] = mapped_column(Float)
    full: Mapped[bool] = mapped_column(Boolean, default=True)
    missed: Mapped[bool] = mapped_column(Boolean, default=False)  # davor wurde eine Tankung nicht erfasst
    station: Mapped[str | None] = mapped_column(String(120))
    note: Mapped[str | None] = mapped_column(String(300))
    vehicle: Mapped[Vehicle] = relationship(back_populates="fuel_entries")


class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    category: Mapped[str] = mapped_column(String(20))
    amount: Mapped[float] = mapped_column(Float)
    odometer: Mapped[int | None] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(String(300))
    document_url: Mapped[str | None] = mapped_column(String(500))
    vehicle: Mapped[Vehicle] = relationship(back_populates="expenses")


class TireSet(Base):
    __tablename__ = "tire_sets"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    season: Mapped[str] = mapped_column(String(10), default="sommer")  # sommer | winter | ganzjahr
    brand: Mapped[str | None] = mapped_column(String(60))
    model: Mapped[str | None] = mapped_column(String(80))
    size: Mapped[str | None] = mapped_column(String(30))
    dot: Mapped[str | None] = mapped_column(String(4))  # KKJJ: Kalenderwoche und Jahr der Herstellung
    on_rims: Mapped[bool | None] = mapped_column(Boolean, default=False)
    storage: Mapped[str | None] = mapped_column(String(120))
    retired: Mapped[bool | None] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(String(300))
    vehicle: Mapped[Vehicle] = relationship(back_populates="tire_sets")
    mounts: Mapped[list["TireMount"]] = relationship(back_populates="tire_set", cascade="all, delete-orphan",
                                                     order_by="TireMount.from_date")
    treads: Mapped[list["TireTread"]] = relationship(back_populates="tire_set", cascade="all, delete-orphan",
                                                     order_by="TireTread.date")


class TireMount(Base):
    __tablename__ = "tire_mounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    tire_set_id: Mapped[int] = mapped_column(ForeignKey("tire_sets.id"), index=True)
    from_date: Mapped[date] = mapped_column(Date)
    from_km: Mapped[int | None] = mapped_column(Integer)
    to_date: Mapped[date | None] = mapped_column(Date)
    to_km: Mapped[int | None] = mapped_column(Integer)
    tire_set: Mapped[TireSet] = relationship(back_populates="mounts")


class TireTread(Base):
    __tablename__ = "tire_treads"
    id: Mapped[int] = mapped_column(primary_key=True)
    tire_set_id: Mapped[int] = mapped_column(ForeignKey("tire_sets.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    mm: Mapped[float] = mapped_column(Float)  # geringste gemessene Profiltiefe
    tire_set: Mapped[TireSet] = relationship(back_populates="treads")


class DtcEntry(Base):
    __tablename__ = "dtc_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    code: Mapped[str] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(String(300))
    module: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | fixed | ignored
    source: Mapped[str] = mapped_column(String(10), default="manual")  # manual | carly | obd
    odometer: Mapped[int | None] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(Text)
    vehicle: Mapped[Vehicle] = relationship(back_populates="dtcs")


class ObdSample(Base):
    __tablename__ = "obd_samples"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, index=True)
    data: Mapped[dict] = mapped_column(JSON)
    vehicle: Mapped[Vehicle] = relationship(back_populates="samples")


class Trip(Base):
    __tablename__ = "trips"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    start_ts: Mapped[datetime] = mapped_column(DateTime, index=True)
    end_ts: Mapped[datetime] = mapped_column(DateTime)
    start_km: Mapped[float | None] = mapped_column(Float)
    end_km: Mapped[float | None] = mapped_column(Float)
    distance_km: Mapped[float] = mapped_column(Float, default=0.0)
    max_speed: Mapped[float | None] = mapped_column(Float)
    samples: Mapped[int] = mapped_column(Integer, default=0)
    purpose: Mapped[str | None] = mapped_column(String(12))  # privat | beruflich | arbeitsweg
    note: Mapped[str | None] = mapped_column(String(300))  # Reisezweck
    source: Mapped[str] = mapped_column(String(10), default="obd")
    # Fahrtenbuch
    start_lat: Mapped[float | None] = mapped_column(Float)
    start_lon: Mapped[float | None] = mapped_column(Float)
    end_lat: Mapped[float | None] = mapped_column(Float)
    end_lon: Mapped[float | None] = mapped_column(Float)
    start_place: Mapped[str | None] = mapped_column(String(200))
    end_place: Mapped[str | None] = mapped_column(String(200))
    partner: Mapped[str | None] = mapped_column(String(200))  # besuchte Firma oder Person
    driver: Mapped[str | None] = mapped_column(String(80))
    track: Mapped[list | None] = mapped_column(JSON)  # [[lat, lon], …] ausgedünnt, für Karte und Heatmap
    geocoded: Mapped[bool | None] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=_now)
    vehicle: Mapped[Vehicle] = relationship(back_populates="trips")
    changes: Mapped[list["TripChange"]] = relationship(cascade="all, delete-orphan", order_by="TripChange.ts")


class TripChange(Base):
    """Nachträgliche Änderung an einer Fahrt. Ein Fahrtenbuch muss Änderungen erkennbar machen."""
    __tablename__ = "trip_changes"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)
    field: Mapped[str] = mapped_column(String(20))
    old: Mapped[str | None] = mapped_column(String(300))
    new: Mapped[str | None] = mapped_column(String(300))


class RecurringCost(Base):
    """Kosten, die regelmäßig anfallen (Versicherung, Steuer, Stellplatz). Werden am Stichtag selbst gebucht."""
    __tablename__ = "recurring_costs"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    category: Mapped[str] = mapped_column(String(20))
    amount: Mapped[float] = mapped_column(Float)
    interval_months: Mapped[int] = mapped_column(Integer, default=12)
    next_date: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(String(300))
    active: Mapped[bool | None] = mapped_column(Boolean, default=True)
    vehicle: Mapped[Vehicle] = relationship(back_populates="recurring")


class Suggestion(Base):
    """Ein erkannter, noch nicht bestätigter Eintrag im Eingang (aus Paperless, OBD oder Home Assistant)."""
    __tablename__ = "suggestions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12))  # fuel | service | expense | vehicle
    source: Mapped[str] = mapped_column(String(12))  # paperless | obd | ha | scan
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)  # open | accepted | dismissed
    data: Mapped[dict] = mapped_column(JSON)
    notes: Mapped[list | None] = mapped_column(JSON)  # was fehlt oder unsicher ist
    complete: Mapped[bool | None] = mapped_column(Boolean, default=False)
    title: Mapped[str | None] = mapped_column(String(200))
    document_url: Mapped[str | None] = mapped_column(String(500))
    external_id: Mapped[str | None] = mapped_column(String(80), index=True)  # z. B. paperless:123
    happened_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    entry_type: Mapped[str | None] = mapped_column(String(12))
    entry_id: Mapped[int | None] = mapped_column(Integer)


class AppSetting(Base):
    """Einfache Schlüssel-Wert-Ablage für den Server (z. B. welche Version zuletzt gemeldet wurde)."""
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text)
