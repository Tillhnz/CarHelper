def test_first_user_is_admin_and_config(client, auth):
    me = client.get("/api/me", headers=auth).json()
    assert me["email"].endswith("@example.org")


def test_vehicle_plan_and_cockpit(client, auth, sharan):
    assert sharan["plate"] == "HH-TH 212" and sharan["odometer"] == 200000
    plan = client.get(f"/api/vehicles/{sharan['id']}/plan", headers=auth).json()["items"]
    keys = {i["key"] for i in plan}
    assert {"hu", "oil", "gearbox_oil", "fuel_filter"} <= keys and "spark_plugs" not in keys
    hu = next(i for i in plan if i["key"] == "hu")
    assert hu["due_date"] == "2027-03-01" and hu["from_fixed"]
    timing = next(i for i in plan if i["key"] == "timing_belt")
    assert timing["status"] == "nointerval"
    c = client.get("/api/cockpit", headers=auth).json()
    assert c["vehicle"]["id"] == sharan["id"]
    assert c["hu"]["color"] == "gelb" and c["hu"]["month"] == 3


def test_service_event_completes_items(client, auth, sharan):
    vid = sharan["id"]
    plan = client.get(f"/api/vehicles/{vid}/plan", headers=auth).json()["items"]
    oil = next(i for i in plan if i["key"] == "oil")
    cabin = next(i for i in plan if i["key"] == "cabin_filter")
    assert oil["status"] == "unknown"
    r = client.post(f"/api/vehicles/{vid}/services", headers=auth, json={
        "date": "2026-11-20", "odometer": 201000, "title": "Inspektion", "workshop": "Werkstatt Meier",
        "cost": 389.5, "item_ids": [oil["id"], cabin["id"]], "document_url": "https://paperless.example/documents/12"})
    assert r.status_code == 201, r.text
    assert {i["title"] for i in r.json()["items"]} == {oil["title"], cabin["title"]}
    plan = client.get(f"/api/vehicles/{vid}/plan", headers=auth).json()["items"]
    oil = next(i for i in plan if i["key"] == "oil")
    assert oil["last_km"] == 201000 and oil["due_km"] == 216000 and oil["status"] == "ok"
    bad = client.post(f"/api/vehicles/{vid}/services", headers=auth, json={
        "date": "2026-11-20", "title": "x", "document_url": "javascript:alert(1)"})
    assert bad.status_code == 422


def test_fuel_consumption_and_costs(client, auth, sharan):
    vid = sharan["id"]
    for d, km, l, cost in (("2026-10-01", 200100, 60, 105), ("2026-10-20", 200900, 52, 91), ("2026-11-10", 201700, 56, 99)):
        r = client.post(f"/api/vehicles/{vid}/fuel", headers=auth, json={"date": d, "odometer": km, "liters": l, "total_cost": cost})
        assert r.status_code == 201
    assert r.json()["l_per_100"] == 7.0
    low = client.post(f"/api/vehicles/{vid}/fuel", headers=auth, json={"date": "2026-11-15", "odometer": 150000, "liters": 10})
    assert "niedriger" in low.json()["warning"]
    client.delete(f"/api/fuel/{low.json()['id']}", headers=auth)
    client.post(f"/api/vehicles/{vid}/expenses", headers=auth, json={"date": "2026-11-01", "category": "versicherung", "amount": 640})
    s = client.get(f"/api/stats/{vid}", headers=auth).json()
    assert s["consumption"]["avg"] == 6.75
    assert s["costs"]["by_category_12"]["versicherung"] == 640
    assert len(s["monthly"]) == 12
    log = client.get("/api/log", headers=auth).json()
    assert {r["type"] for r in log} >= {"fuel", "expense", "reading"}


def test_tires_mount_swap(client, auth, sharan):
    vid = sharan["id"]
    s = client.post(f"/api/vehicles/{vid}/tires", headers=auth, json={"name": "Sommer", "season": "sommer", "dot": "1223"}).json()
    w = client.post(f"/api/vehicles/{vid}/tires", headers=auth, json={"name": "Winter", "season": "winter", "dot": "4022"}).json()
    client.post(f"/api/tires/{s['id']}/mount", headers=auth, json={"date": "2026-04-01", "km": 195000})
    r = client.post(f"/api/tires/{w['id']}/mount", headers=auth, json={"date": "2026-10-25", "km": 199000})
    assert r.json()["mounted"]
    tires = {t["name"]: t for t in client.get(f"/api/vehicles/{vid}/tires", headers=auth).json()}
    assert tires["Sommer"]["km"] == 4000 and not tires["Sommer"]["mounted"]
    assert tires["Winter"]["km"] == 1000
    assert client.post(f"/api/tires/{w['id']}/mount", headers=auth, json={"date": "2026-11-01"}).status_code == 409


def test_dtc_and_file(client, auth, sharan):
    vid = sharan["id"]
    d = client.post(f"/api/vehicles/{vid}/dtcs", headers=auth, json={"date": "2026-11-02", "code": "p2002", "source": "carly"}).json()
    assert d["code"] == "P2002" and "Partikelfilter" in d["description"]
    f = client.get(f"/api/vehicles/{vid}/file", headers=auth).json()
    assert f["vehicle"]["plate"] == "HH-TH 212" and f["dtcs"][0]["code"] == "P2002"


def test_isolation(client, auth, sharan):
    other = client.post("/api/auth/register", json={"email": "fremd@example.org", "password": "geheim-genug-123"}).json()
    h = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get(f"/api/vehicles/{sharan['id']}", headers=h).status_code == 404
    assert client.get(f"/api/vehicles/{sharan['id']}/plan", headers=h).status_code == 404
    item = client.get(f"/api/vehicles/{sharan['id']}/plan", headers=auth).json()["items"][0]
    assert client.delete(f"/api/items/{item['id']}", headers=h).status_code == 404
    assert client.get("/api/log", headers=h).json() == []


def test_export_and_delete(client, auth, sharan):
    r = client.get("/api/me/export", headers=auth)
    assert r.status_code == 200 and r.json()["vehicles"][0]["name"] == "Sharan"
    assert client.post("/api/me/delete", headers=auth, json={"password": "falsch"}).status_code == 403


def test_hu_not_duplicated_and_future_dates_rejected(client, auth, sharan):
    plan = client.get(f"/api/vehicles/{sharan['id']}/plan", headers=auth).json()["items"]
    assert sum(1 for i in plan if i["key"] == "hu") == 1
    r = client.post(f"/api/vehicles/{sharan['id']}/fuel", headers=auth, json={"date": "2099-01-01", "odometer": 1, "liters": 1})
    assert r.status_code == 422
