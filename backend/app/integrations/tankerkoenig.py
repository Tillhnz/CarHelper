"""Tankerkönig (Daten der Markttransparenzstelle für Kraftstoffe): Tankstelle und Preis am Ort des Tankens.

Die Daten dienen nur der eigenen Auswertung und werden nicht weitergegeben (Nutzungsbedingungen).
"""
from __future__ import annotations

import httpx

API = "https://creativecommons.tankerkoenig.de/json/list.php"


class TKError(Exception):
    pass


def fuel_type(vehicle_fuel: str) -> str:
    return "diesel" if vehicle_fuel == "diesel" else "e5"


def nearest(key: str, lat: float, lon: float, fuel: str, radius_km: float = 1.5) -> dict | None:
    try:
        r = httpx.get(API, params={"lat": lat, "lng": lon, "rad": radius_km, "sort": "dist", "type": "all", "apikey": key}, timeout=8)
        data = r.json()
    except (httpx.HTTPError, ValueError) as e:
        raise TKError(f"Tankerkönig nicht erreichbar: {e.__class__.__name__}") from e
    if not data.get("ok"):
        raise TKError(data.get("message") or "Tankerkönig meldet einen Fehler")
    for st in data.get("stations", []):
        price = st.get(fuel)
        if isinstance(price, (int, float)) and price > 0:
            name = (st.get("brand") or st.get("name") or "").strip()
            place = (st.get("place") or "").strip().title()
            return {"station": f"{name} {place}".strip(), "price": float(price), "dist_km": st.get("dist")}
    return None


def test(key: str) -> bool:
    # Mitte Hamburg, nur um den Schlüssel zu prüfen
    return nearest(key, 53.5511, 9.9937, "diesel", 5) is not None
