from datetime import date, datetime, timedelta

import httpx

from app.integrations import parsers

RECEIPT = """ARAL Tankstelle
Wandsbeker Chaussee 12, 22089 Hamburg
Beleg-Nr. 4711          04.12.2026 18:42
Säule 3  Diesel
48,12 l x 1,679 EUR/l
Summe EUR                80,79
Girocard                 80,79
MwSt 19%  12,90
"""

INVOICE = """Autohaus Nord GmbH
Rechnung Nr. 2026-1188     Rechnungsdatum 20.11.2026
Fahrzeug: VW Sharan  Kennzeichen HH-CH 212
km-Stand: 194.000
Inspektion nach Herstellervorgabe
Motoröl 5W-30 4,6 l
Ölfilter
Pollenfilter erneuert
Bremsflüssigkeit erneuert
Gesamtbetrag EUR 412,80
"""

INSURANCE = """HUK-COBURG
Beitragsrechnung Kfz-Versicherung
Haftpflicht und Teilkasko, HH-CH 212
Datum 02.11.2026
Jahresbeitrag 612,40 EUR
"""

REGISTRATION = """Zulassungsbescheinigung Teil I
A HH-CH 212
B 14.03.2012
E WVWZZZ7NZCV012345
D.1 VOLKSWAGEN
P.3 DIESEL
P.2/P.4 103 / 4200
5 PKW MEHRZWECKFAHRZEUG
"""


def test_parse_fuel_receipt():
    r = parsers.parse_document(RECEIPT, today=date(2026, 12, 7))
    assert r["kind"] == "fuel"
    d = r["data"]
    assert d["liters"] == 48.12 and d["total_cost"] == 80.79 and d["date"] == "2026-12-04" and d["station"] == "ARAL"


def test_parse_invoice_items_and_km():
    r = parsers.parse_document(INVOICE, today=date(2026, 12, 7))
    assert r["kind"] == "service"
    d = r["data"]
    assert d["odometer"] == 194000 and d["cost"] == 412.80 and d["date"] == "2026-11-20"
    assert {"inspection", "oil", "cabin_filter", "brake_fluid"} <= set(d["item_keys"])
    assert d["title"] == "Inspektion"


def test_parse_insurance_and_registration():
    r = parsers.parse_document(INSURANCE, today=date(2026, 12, 7))
    assert r["kind"] == "expense" and r["data"]["category"] == "versicherung" and r["data"]["amount"] == 612.40
    assert r["data"]["recurring_months"] == 12
    v = parsers.parse_document(REGISTRATION, today=date(2026, 12, 7))
    assert v["kind"] == "vehicle"
    assert v["data"]["vin"] == "WVWZZZ7NZCV012345" and v["data"]["plate"] == "HH-CH 212"
    assert v["data"]["make"] == "VW" and v["data"]["fuel"] == "diesel" and v["data"]["power_kw"] == 103
    assert v["data"]["first_registration"] == "2012-03-14" and v["data"]["body"] == "van"


def _paperless(monkeypatch, docs):
    from app.integrations import paperless

    def handler(request: httpx.Request):
        path = request.url.path
        if path == "/api/documents/":
            return httpx.Response(200, json={"count": len(docs), "next": None, "results": sorted(docs, key=lambda d: -d["id"])})
        if path.startswith("/api/documents/"):
            did = int(path.strip("/").split("/")[-1])
            return httpx.Response(200, json=next(d for d in docs if d["id"] == did))
        if path == "/api/tags/":
            return httpx.Response(200, json={"count": 1, "results": [{"id": 1, "name": "Auto"}]})
        return httpx.Response(404)

    monkeypatch.setattr(paperless, "_client", lambda user: httpx.Client(base_url="http://paperless.test", transport=httpx.MockTransport(handler)))


def test_paperless_flow_auto_accept_and_inbox(client, auth, sharan, monkeypatch):
    vid = sharan["id"]
    r = client.put("/api/integrations", headers=auth, json={"auto_accept": True, "paperless_url": "http://paperless.test",
                                                           "paperless_token": "abc", "paperless_tag": "Auto"})
    assert r.status_code == 200 and r.json()["paperless"]["webhook"]
    docs = [{"id": 5, "title": "alt", "content": "alter Beleg", "created": "2025-01-01"}]
    _paperless(monkeypatch, docs)
    assert client.post("/api/integrations/paperless/sync", headers=auth).json()["imported"] == 0  # nur Stand merken
    docs += [{"id": 6, "title": "Inspektion", "content": INVOICE, "created": "2026-11-20"},
             {"id": 7, "title": "Tankbeleg", "content": RECEIPT, "created": "2026-12-04"},
             {"id": 8, "title": "Versicherung", "content": INSURANCE, "created": "2026-11-02"}]
    assert client.post("/api/integrations/paperless/sync", headers=auth).json()["imported"] == 3
    # Rechnung und Versicherung sind vollständig und werden übernommen, der Tankbeleg wartet auf den km-Stand
    plan = client.get(f"/api/vehicles/{vid}/plan", headers=auth).json()["items"]
    oil = next(i for i in plan if i["key"] == "oil")
    assert oil["last_km"] == 194000
    rec = client.get(f"/api/vehicles/{vid}/recurring", headers=auth).json()
    assert rec[0]["category"] == "versicherung" and rec[0]["next_date"] == "2027-11-02"
    open_ = client.get("/api/inbox", headers=auth).json()
    assert len(open_) == 1 and open_[0]["kind"] == "fuel" and "Kilometerstand fehlt" in open_[0]["notes"]
    r = client.post(f"/api/inbox/{open_[0]['id']}/accept", headers=auth, json={"data": {"odometer": 195100}})
    assert r.status_code == 200 and r.json()["status"] == "accepted"
    fuel = client.get(f"/api/vehicles/{vid}/fuel", headers=auth).json()["entries"]
    assert fuel[0]["liters"] == 48.12 and fuel[0]["odometer"] == 195100
    # derselbe Beleg kommt nicht zweimal
    assert client.post("/api/integrations/paperless/sync?backfill=true", headers=auth).json()["imported"] == 1  # nur der alte Beleg


def test_refuel_from_obd_merges_with_receipt(client, auth, sharan, monkeypatch):
    vid = sharan["id"]
    v = client.get(f"/api/vehicles/{vid}", headers=auth).json()
    client.put(f"/api/vehicles/{vid}", headers=auth, json={**{k: v[k] for k in ("name", "body", "fuel", "transmission")}, "tank_liters": 70})
    client.put("/api/integrations", headers=auth, json={"auto_accept": True, "tk_key": "x", "paperless_url": "http://paperless.test", "paperless_token": "abc"})
    from app.integrations import tankerkoenig
    monkeypatch.setattr(tankerkoenig, "nearest", lambda *a, **k: {"station": "ARAL Hamburg", "price": 1.679, "dist_km": 0.1})
    tok = client.post(f"/api/vehicles/{vid}/obd/token", headers=auth).json()["token"]
    dev = {"Authorization": f"Bearer {tok}"}
    t = datetime(2026, 12, 4, 18, 30)
    client.post("/api/obd/ingest", headers=dev, json={"ts": t.isoformat() + "Z", "values": {"FUEL": 20, "ODOMETER": 195300, "lat": 53.57, "lon": 10.06}})
    client.post("/api/obd/ingest", headers=dev, json={"ts": (t + timedelta(minutes=12)).isoformat() + "Z", "values": {"FUEL": 89, "ODOMETER": 195300, "lat": 53.57, "lon": 10.06}})
    inbox = client.get("/api/inbox", headers=auth).json()
    ev = next(s for s in inbox if s["source"] == "obd")
    assert ev["data"]["liters"] == 48.3 and ev["data"]["station"] == "ARAL Hamburg" and not ev["complete"]
    # Der Beleg kommt: zusammenführen, vollständig, automatisch übernommen
    _paperless(monkeypatch, [{"id": 1, "title": "Tankbeleg", "content": RECEIPT, "created": "2026-12-04"}])
    client.post("/api/integrations/paperless/sync?backfill=true", headers=auth)
    assert client.get("/api/inbox", headers=auth).json() == []
    fuel = client.get(f"/api/vehicles/{vid}/fuel", headers=auth).json()["entries"]
    assert fuel[0]["liters"] == 48.12 and fuel[0]["odometer"] == 195300 and fuel[0]["total_cost"] == 80.79


def test_recurring_books_and_invoice_updates_it(client, auth, sharan):
    vid = sharan["id"]
    r = client.post(f"/api/vehicles/{vid}/recurring", headers=auth, json={"category": "steuer", "amount": 289, "interval_months": 12, "next_date": "2025-06-01"})
    assert r.json()["next_date"] == "2027-06-01"  # 2025 und 2026 nachgebucht
    exp = client.get(f"/api/vehicles/{vid}/expenses", headers=auth).json()
    assert sorted(e["date"] for e in exp if e["category"] == "steuer") == ["2025-06-01", "2026-06-01"]


def test_ha_mapping_and_poll(client, auth, sharan, monkeypatch):
    vid = sharan["id"]
    client.put("/api/integrations", headers=auth, json={"auto_accept": True, "ha_url": "http://ha.test:8123", "ha_token": "t"})
    from app.integrations import homeassistant
    states = {"sensor.sharan_km": {"state": "201500", "attributes": {"unit_of_measurement": "km"}},
              "sensor.sharan_batt": {"state": "12.6", "attributes": {"unit_of_measurement": "V"}},
              "device_tracker.sharan": {"state": "home", "attributes": {"latitude": 53.5, "longitude": 10.0}}}

    def handler(request):
        eid = request.url.path.rsplit("/", 1)[-1]
        if request.url.path == "/api/states":
            return httpx.Response(200, json=[{"entity_id": k, **v} for k, v in states.items()])
        return httpx.Response(200, json={"entity_id": eid, **states[eid]})

    monkeypatch.setattr(homeassistant, "_client", lambda user: httpx.Client(base_url="http://ha.test", transport=httpx.MockTransport(handler)))
    ents = client.get("/api/integrations/ha/entities", headers=auth).json()["entities"]
    assert {e["entity_id"] for e in ents} == set(states)
    client.put(f"/api/vehicles/{vid}/ha", headers=auth, json={"entities": {"odometer": "sensor.sharan_km", "battery": "sensor.sharan_batt", "location": "device_tracker.sharan"}})
    v = client.get(f"/api/vehicles/{vid}", headers=auth).json()
    assert v["odometer"] == 201500 and v["obd"]["latest"]["battery_v"] == 12.6


def test_webhook_unknown_hook(client):
    assert client.post("/api/paperless/webhook/xxxxxxxxxxxxxxxxxxxx", json={}).status_code == 404


def test_scan_registration_photo(client, auth):
    import io

    import pytest
    from app.integrations import ocr
    if not ocr.available():
        pytest.skip("Tesseract fehlt")
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1400, 700), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 40)
    except OSError:
        font = ImageFont.load_default(size=40)
    for i, line in enumerate(REGISTRATION.strip().splitlines()):
        d.text((40, 30 + i * 75), line, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    r = client.post("/api/scan/registration", headers=auth, files={"file": ("schein.png", buf.getvalue(), "image/png")})
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert len(data.get("vin", "")) == 17 and data["vin"].startswith("WVWZZZ") and data.get("make") == "VW"
    assert data.get("plate") == "HH-CH 212" and data.get("first_registration") == "2012-03-14"


def test_update_endpoints(client, auth, monkeypatch):
    from fastapi import HTTPException

    from app import updatewatch
    from app.routers import admin
    me = client.get("/api/me", headers=auth).json()
    calls = []

    def fake(method, path, timeout=90):
        calls.append((method, path))
        if path.startswith("/status"):
            return {"version": {"commit": "abc123", "date": "2026-12-08", "subject": "x"}, "behind": 2,
                    "changes": ["2026-12-09  Bump httpx", "2026-12-09  Neues Design"], "job": {"state": "idle"}}
        return {"ok": True}

    monkeypatch.setattr(admin, "_updater", fake)
    if me["is_admin"]:
        r = client.get("/api/admin/update?check=true", headers=auth)
        assert r.json()["behind"] == 2
        assert client.post("/api/admin/update", headers=auth).status_code == 202
        assert admin.hint_from_status(fake("GET", "/status"))["security"] is True
    else:
        assert client.get("/api/admin/update", headers=auth).status_code == 403
    sent = []
    assert updatewatch.describe(["2026-12-09  Bump httpx"], 1)[0] is True
    monkeypatch.setattr(admin, "_updater", lambda *a, **k: (_ for _ in ()).throw(HTTPException(503, "weg")))
    assert updatewatch.run_once(send=lambda *a: sent.append(a)) is False


def test_paperless_api_version_negotiation():
    """Neuere Paperless-Versionen lehnen alte API-Versionen mit 406 ab; CarHelper sucht sich eine passende."""
    import httpx
    from app.integrations import paperless
    seen = []

    def handler(req):
        accept = req.headers.get("accept", "")
        seen.append(accept)
        if accept != "application/json; version=12":
            return httpx.Response(406, json={"detail": "Invalid version in \"Accept\" header."}, headers={"X-Api-Version": "12"})
        return httpx.Response(200, json={"count": 1, "results": []})

    with httpx.Client(base_url="http://p.test", headers={"Accept": "application/json"}, transport=httpx.MockTransport(handler)) as c:
        assert paperless._get(c, "/api/tags/")["count"] == 1
        assert paperless._get(c, "/api/documents/")["count"] == 1  # Version bleibt gemerkt
    assert seen == ["application/json", "application/json; version=12", "application/json; version=12"]

    def never(req):
        return httpx.Response(406, json={})
    with httpx.Client(base_url="http://p.test", transport=httpx.MockTransport(never)) as c:
        try:
            paperless._get(c, "/api/tags/")
            assert False
        except paperless.PaperlessError as e:
            assert "API-Version" in str(e)
