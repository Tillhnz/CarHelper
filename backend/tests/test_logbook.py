from datetime import datetime, timedelta

from app import logbook
from app.models import Trip

HOME = (53.5750, 10.0700)
OFFICE = (53.5520, 9.9930)


def _token(client, auth, vid):
    return client.post(f"/api/vehicles/{vid}/obd/token", headers=auth).json()["token"]


def _drive(client, dev, t0, start, end, steps=12, odo0=None):
    pts = []
    for i in range(steps + 1):
        f = i / steps
        vals = {"SPEED": 50, "RPM": 1800, "LAT": start[0] + (end[0] - start[0]) * f, "LON": start[1] + (end[1] - start[1]) * f}
        if odo0 is not None:
            vals["ODOMETER"] = odo0 + i
        pts.append({"ts": (t0 + timedelta(minutes=i)).isoformat() + "Z", "values": vals})
    assert client.post("/api/obd/ingest", headers=dev, json=pts).status_code == 200


def test_trip_track_places_and_logbook(client, auth, sharan):
    vid = sharan["id"]
    dev = {"Authorization": f"Bearer {_token(client, auth, vid)}"}
    t0 = datetime(2026, 11, 2, 7, 30)
    _drive(client, dev, t0, HOME, OFFICE, odo0=200100)
    _drive(client, dev, t0 + timedelta(hours=9), OFFICE, HOME, odo0=200113)

    r = client.post("/api/places", headers=auth, json={"name": "Zuhause", "lat": HOME[0], "lon": HOME[1]})
    assert r.status_code == 201
    client.post("/api/places", headers=auth, json={"name": "Büro", "lat": OFFICE[0], "lon": OFFICE[1], "purpose": "arbeitsweg"})

    lb = client.get(f"/api/vehicles/{vid}/logbook?year=2026&month=11", headers=auth).json()
    assert len(lb["trips"]) == 2
    back, there = lb["trips"]  # neueste zuerst
    assert there["start_place"] == "Zuhause" and there["end_place"] == "Büro"
    assert there["suggested_purpose"] == "arbeitsweg" and there["purpose"] is None
    assert there["start"].startswith("2026-11-02T08:30")  # Ortszeit
    assert there["has_track"] and there["distance_km"] == 12
    assert lb["totals"]["offen"] == 24 and lb["years"] == [2026]

    # Zweck für beide setzen
    r = client.post(f"/api/vehicles/{vid}/trips/purpose", headers=auth, json={"ids": [there["id"], back["id"]], "purpose": "arbeitsweg"})
    assert r.json()["changed"] == 2
    lb = client.get(f"/api/vehicles/{vid}/logbook?year=2026", headers=auth).json()
    assert lb["totals"]["arbeitsweg"] == 24

    # Heatmap und Kalender
    h = client.get(f"/api/vehicles/{vid}/heatmap?days=3650", headers=auth).json()
    assert h["trips"] == 2 and len(h["points"]) > 10 and h["bounds"]
    a = client.get(f"/api/vehicles/{vid}/activity", headers=auth).json()
    assert a["estimated"] is False and a["days"].get("2026-11-02") == 24

    # Export
    r = client.get(f"/api/vehicles/{vid}/logbook.csv?year=2026", headers=auth)
    assert r.status_code == 200 and "Zuhause" in r.text and "Arbeitsweg" in r.text and r.text.startswith("﻿")


def test_late_changes_are_logged_and_merge(client, auth, sharan):
    vid = sharan["id"]
    r = client.post(f"/api/vehicles/{vid}/trips", headers=auth, json={
        "date": "2026-10-01", "start_time": "09:00", "end_time": "09:40", "start_km": 199000, "end_km": 199035,
        "start_place": "Hamburg", "end_place": "Lübeck", "purpose": "beruflich", "note": "Kundentermin", "partner": "Firma X"})
    assert r.status_code == 201, r.text
    t1 = r.json()
    assert t1["distance_km"] == 35 and t1["locked"] and t1["source"] == "manual"
    r = client.post(f"/api/vehicles/{vid}/trips", headers=auth, json={
        "date": "2026-10-01", "start_time": "10:00", "end_time": "10:20", "start_km": 199035, "end_km": 199050,
        "end_place": "Travemünde"})
    t2 = r.json()
    assert client.post(f"/api/vehicles/{vid}/trips", headers=auth, json={
        "date": "2026-10-01", "start_time": "10:00", "end_time": "09:00", "distance_km": 3}).status_code == 422

    r = client.patch(f"/api/trips/{t1['id']}", headers=auth, json={"note": "Kundentermin Firma X", "purpose": "beruflich"})
    ch = r.json()["changes"]
    assert len(ch) == 1 and ch[0]["field"] == "note" and ch[0]["old"] == "Kundentermin"

    r = client.post(f"/api/trips/{t1['id']}/merge-next", headers=auth)
    m = r.json()
    assert m["end_place"] == "Travemünde" and m["distance_km"] == 50 and m["end_km"] == 199050
    assert any(c["field"] == "merge" for c in m["changes"])
    ids = [t["id"] for t in client.get(f"/api/vehicles/{vid}/logbook", headers=auth).json()["trips"]]
    assert t2["id"] not in ids


def test_estimated_activity_from_odometer(client, auth, sharan):
    vid = sharan["id"]
    today = datetime.now().date()
    client.post(f"/api/vehicles/{vid}/readings", headers=auth, json={"date": (today - timedelta(days=10)).isoformat(), "km": 199000})
    a = client.get(f"/api/vehicles/{vid}/activity", headers=auth).json()
    assert a["estimated"] is True
    assert abs(sum(a["days"].values()) - 1000) < 1  # Sharan steht heute bei 200.000


def test_record_point_thins_track():
    t = Trip(vehicle_id=1, start_ts=datetime(2026, 1, 1), end_ts=datetime(2026, 1, 1), distance_km=0, samples=1)
    logbook.record_point(t, 53.0, 10.0)
    logbook.record_point(t, 53.0001, 10.0)  # 11 m: kein neuer Punkt
    assert len(t.track) == 1 and t.end_lat == 53.0001
    for i in range(1, logbook.TRACK_MAX + 10):
        logbook.record_point(t, 53.0 + i * 0.001, 10.0)
    assert len(t.track) <= logbook.TRACK_MAX
    logbook.record_point(t, 0, 0)  # ungültig
    assert t.end_lat != 0


def test_places_are_private(client, auth):
    r = client.post("/api/places", headers=auth, json={"name": "Zuhause", "lat": 53.5, "lon": 10.0})
    pid = r.json()["id"]
    other = client.post("/api/auth/register", json={"email": "fremd-orte@example.org", "password": "geheim-genug-123"}).json()
    h = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.delete(f"/api/places/{pid}", headers=h).status_code == 404
    assert client.get("/api/places", headers=h).json() == []
