from datetime import datetime, timedelta


def _token(client, auth, vid):
    r = client.post(f"/api/vehicles/{vid}/obd/token", headers=auth)
    assert r.status_code == 200
    return r.json()["token"]


def test_ingest_requires_token(client):
    assert client.post("/api/obd/ingest", json={"autopid_data": {"SPEED": 1}}).status_code == 401
    assert client.post("/api/obd/ingest", json={}, headers={"Authorization": "Bearer falsch"}).status_code == 401


def test_wican_payload_trips_and_odometer(client, auth, sharan):
    vid = sharan["id"]
    dev = {"Authorization": f"Bearer {_token(client, auth, vid)}"}
    t0 = datetime(2026, 12, 1, 8, 0, 0)
    pts = []
    for i in range(13):  # 12 Minuten mit 60 km/h, Kilometerstand fehlt -> Strecke aus Geschwindigkeit
        pts.append({"ts": (t0 + timedelta(minutes=i)).isoformat() + "Z", "values": {"SPEED": 60, "ENGINE_RPM": 1900}})
    r = client.post("/api/obd/ingest", headers=dev, json=pts)
    assert r.json()["stored"] == 13
    # neue Fahrt nach Pause, diesmal im WiCAN-Format mit Kilometerstand
    t1 = t0 + timedelta(hours=2)
    for i in range(3):
        body = {"ts": (t1 + timedelta(minutes=i)).isoformat() + "Z",
                "autopid_data": {"SPEED": 30, "RPM": 1200, "ODOMETER": 201000 + i, "BATT_VOLT": 14.1}}
        client.post("/api/obd/ingest", headers=dev, json=body)
    trips = client.get(f"/api/vehicles/{vid}/trips", headers=auth).json()
    assert len(trips) == 2
    newest, first = trips
    assert abs(first["distance_km"] - 12.0) < 0.01
    assert newest["distance_km"] == 2.0 and newest["start_km"] == 201000
    v = client.get(f"/api/vehicles/{vid}", headers=auth).json()
    assert v["odometer"] == 201002
    r = client.put(f"/api/trips/{first['id']}", headers=auth, json={"purpose": "beruflich"})
    assert r.json()["purpose"] == "beruflich"


def test_battery_warning_when_parked(client, auth, sharan):
    vid = sharan["id"]
    dev = {"Authorization": f"Bearer {_token(client, auth, vid)}"}
    client.post("/api/obd/ingest", headers=dev, json={"BATTERY_VOLTAGE": 11.8, "SPEED": 0, "RPM": 0})
    o = client.get(f"/api/vehicles/{vid}/obd", headers=auth).json()
    assert o["obd"]["battery"] == "due" and o["obd"]["online"]
    c = client.get("/api/cockpit", headers=auth).json()
    assert c["vehicle"]["obd"]["battery"] == "due"


def test_revoke_token(client, auth, sharan):
    vid = sharan["id"]
    tok = _token(client, auth, vid)
    client.delete(f"/api/vehicles/{vid}/obd/token", headers=auth)
    assert client.post("/api/obd/ingest", json={"SPEED": 1}, headers={"Authorization": f"Bearer {tok}"}).status_code == 401
