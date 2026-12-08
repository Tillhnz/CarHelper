"""Home Assistant als Sammelstelle: Werte aus HA-Entitäten (WiCAN, FordPass, Handy-App) wie OBD-Messpunkte verarbeiten.

Je Fahrzeug wird festgelegt, welche Entität welchen Wert liefert. CarHelper fragt sie regelmäßig ab und gibt
sie in dieselbe Verarbeitung wie den OBD-Empfang: Kilometerstand, Fahrten, Tankerkennung, Batteriewächter.
"""
from __future__ import annotations

import logging

import httpx

from ..models import User, Vehicle

log = logging.getLogger("carhelper.ha")
TIMEOUT = 10
FIELDS = {
    "odometer": "Kilometerstand", "fuel": "Tankfüllstand (%)", "battery": "Bordspannung (V)", "speed": "Geschwindigkeit",
    "running": "Fährt / Motor an (Schalter oder Sensor)", "location": "Standort (device_tracker)",
}
_DOMAINS = ("sensor.", "binary_sensor.", "device_tracker.", "input_number.", "input_boolean.")


class HAError(Exception):
    pass


def _client(user: User) -> httpx.Client:
    if not (user.ha_url and user.ha_token):
        raise HAError("Home Assistant ist nicht eingerichtet")
    return httpx.Client(base_url=user.ha_url.rstrip("/"), timeout=TIMEOUT,
                        headers={"Authorization": f"Bearer {user.ha_token}"})


def _get(c: httpx.Client, path: str):
    try:
        r = c.get(path)
    except httpx.HTTPError as e:
        raise HAError(f"Home Assistant nicht erreichbar: {e.__class__.__name__}") from e
    if r.status_code == 401:
        raise HAError("Home Assistant lehnt den Token ab")
    if r.status_code >= 400:
        raise HAError(f"Home Assistant antwortet mit {r.status_code}")
    return r.json()


def test(user: User) -> dict:
    with _client(user) as c:
        cfg = _get(c, "/api/config")
    return {"name": cfg.get("location_name"), "version": cfg.get("version")}


def entities(user: User) -> list[dict]:
    with _client(user) as c:
        states = _get(c, "/api/states")
    out = []
    for s in states:
        eid = s.get("entity_id", "")
        if not eid.startswith(_DOMAINS):
            continue
        a = s.get("attributes", {})
        out.append({"entity_id": eid, "name": a.get("friendly_name") or eid, "state": s.get("state"),
                    "unit": a.get("unit_of_measurement")})
    return sorted(out, key=lambda e: e["name"].lower())


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def read_vehicle(user: User, v: Vehicle) -> dict:
    """Aktuelle Werte für ein Fahrzeug, schon auf die CarHelper-Namen abgebildet."""
    mapping = {k: e for k, e in (v.ha_entities or {}).items() if e}
    if not mapping:
        return {}
    values: dict[str, float] = {}
    with _client(user) as c:
        for key, eid in mapping.items():
            try:
                st = _get(c, f"/api/states/{eid}")
            except HAError as e:
                log.info("HA %s: %s", eid, e)
                continue
            state, attrs = st.get("state"), st.get("attributes", {})
            if state in ("unavailable", "unknown", None):
                continue
            unit = (attrs.get("unit_of_measurement") or "").lower()
            if key == "location":
                lat, lon = _num(attrs.get("latitude")), _num(attrs.get("longitude"))
                if lat is not None and lon is not None:
                    values["lat"], values["lon"] = lat, lon
                if _num(attrs.get("speed")) is not None and "speed" not in mapping:
                    values["speed_kmh"] = _num(attrs.get("speed"))
            elif key == "running":
                values["running"] = 1.0 if str(state).lower() in ("on", "true", "home_driving", "driving", "1") else 0.0
            else:
                x = _num(state)
                if x is None:
                    continue
                if key == "odometer":
                    values["odometer_km"] = x * 1.609344 if unit in ("mi", "miles") else x
                elif key == "speed":
                    values["speed_kmh"] = x * 1.609344 if unit in ("mph",) else x
                elif key == "fuel":
                    values["fuel_pct"] = x
                elif key == "battery":
                    values["battery_v"] = x
    return values
