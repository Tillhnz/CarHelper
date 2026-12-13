from datetime import date

import pytest

from app import modeldb
from app.integrations import carly, parsers


def test_database_is_consistent():
    for m in modeldb.MODELS:
        r = modeldb.get_model(m["id"])
        assert r["engines"] and r["gearboxes"], m["id"]
        for e in r["engines"]:
            assert e in modeldb.ENGINES, (m["id"], e)
            eng = modeldb.ENGINES[e]
            # ein Riemen ohne Intervall braucht einen Hinweis, sonst steht der Nutzer ohne Angabe da
            if eng["timing"] == "belt" and not eng.get("belt_km"):
                assert eng.get("note"), e
        for g in r["gearboxes"]:
            assert g in modeldb.GEARBOXES
        for x in r["regimes"]:
            assert x in modeldb.REGIMES
        for profile_engine in r["engines"]:
            plan = modeldb.suggest_plan({"model": m["id"], "engine": profile_engine, "gearbox": r["gearboxes"][-1]})
            keys = [i["key"] for i in plan["items"]]
            assert len(keys) == len(set(keys))


@pytest.mark.parametrize("make,model,year,code,expect_model,expect_engine", [
    ("VW", "Sharan", 2012, "CFFB", "vw-sharan-7n", "vw-7n-20tdi"),
    ("VOLKSWAGEN", "Sharan", 2005, "BVK", "vw-sharan-7m", "vw-7m-19tdi"),
    ("VW", "Multivan T5", 2006, "AXD", "vw-t5", "vw-t5-25tdi"),
    ("VW", "T6 California Ocean", 2017, "CXEB", "vw-t6-california", "vw-t6-20tdi"),
    ("Volkswagen", "Transporter T4", 1999, "AJT", "vw-t4", "vw-t4-25tdi"),
    ("Ford", "Transit Custom Nugget", 2019, "YMFS", "ford-nugget-1", "ford-20ecoblue"),
    ("Ford", "Tourneo Custom", 2014, "CYFF", "ford-custom-1", "ford-22tdci"),
    ("Mercedes-Benz", "Marco Polo", 2016, "OM651", "mb-447-marco-polo", "mb-om651"),
    ("Fiat", "Ducato", 2015, "F1AE3481E", "fiat-ducato-250", "fiat-23mj"),
])
def test_guess(make, model, year, code, expect_model, expect_engine):
    g = modeldb.guess(make, model, None, year, code)
    assert g["model"] == expect_model
    assert g["engine"] == expect_engine


def test_plan_nugget_ecoblue():
    p = modeldb.suggest_plan({"model": "ford-nugget-1", "engine": "ford-20ecoblue", "gearbox": "auto"}, 2019)
    by = {i["key"]: i for i in p["items"]}
    assert p["body"] == "camper" and p["transmission"] == "automatik"
    assert (by["timing_belt"]["interval_km"], by["timing_belt"]["interval_months"]) == (160000, 72)
    assert "Ölpumpenriemen" in by["timing_belt"]["hint"]
    assert by["oil"]["interval_km"] == 40000 and by["inspection"]["interval_months"] == 12  # 2018–2021: jährlich
    assert by["cabin_filter"]["interval_km"] == 60000
    assert "gas" in by and "seal" in by and "Aufstelldach" in by["seal"]["hint"]
    assert by["gearbox_oil"]["interval_km"] is None


def test_plan_chain_and_gear_remove_belt():
    p = modeldb.suggest_plan({"model": "vw-t5", "engine": "vw-t5-25tdi", "gearbox": "manual"})
    assert "timing_belt" not in [i["key"] for i in p["items"]] and "timing_belt" in p["removed"]
    p = modeldb.suggest_plan({"model": "ford-custom-1", "engine": "ford-22tdci", "gearbox": "manual", "regime": "ford-22"})
    assert "timing_belt" in p["removed"]


def test_plan_sharan_dsg_longlife_awd():
    p = modeldb.suggest_plan({"model": "vw-sharan-7n", "engine": "vw-7n-20tdi", "gearbox": "dq250", "regime": "vw-ll",
                              "awd": True})
    by = {i["key"]: i for i in p["items"]}
    assert by["timing_belt"]["interval_km"] == 210000
    assert by["gearbox_oil"]["interval_km"] == 60000 and "DSG" in by["gearbox_oil"]["title"]
    assert by["oil"]["interval_km"] == 30000 and by["oil"]["interval_months"] == 24
    assert by["awd_oil"]["interval_months"] == 36


def test_plan_t5_longlife_engine_override():
    p = modeldb.suggest_plan({"model": "vw-t5", "engine": "vw-t5-20tdi", "gearbox": "dq500", "regime": "vw-t5-ll"})
    by = {i["key"]: i for i in p["items"]}
    assert by["oil"]["interval_km"] == 40000


def test_plan_rejects_foreign_engine():
    with pytest.raises(ValueError):
        modeldb.suggest_plan({"model": "vw-t4", "engine": "ford-20ecoblue"})


def test_api_create_with_profile_and_apply(client, auth):
    r = client.get("/api/models", headers=auth)
    assert any(m["id"] == "ford-nugget-1" for m in r.json()["models"])
    d = client.get("/api/models/ford-nugget-1", headers=auth).json()
    assert {e["id"] for e in d["engines"]} == {"ford-22tdci", "ford-20ecoblue"}

    r = client.post("/api/vehicles", headers=auth, json={
        "name": "Nugget", "make": "Ford", "model": "Nugget", "body": "camper", "fuel": "diesel", "transmission": "automatik",
        "year": 2019, "profile": {"model": "ford-nugget-1", "engine": "ford-20ecoblue", "gearbox": "auto"}})
    assert r.status_code == 201, r.text
    v = r.json()
    assert v["profile"]["model"] == "ford-nugget-1"
    plan = client.get(f"/api/vehicles/{v['id']}/plan", headers=auth).json()["items"]
    belt = next(i for i in plan if i["key"] == "timing_belt")
    assert belt["interval_km"] == 160000

    # Motor war falsch: 2.2 TDCi hat Kette → Vergleich schlägt Abschalten vor
    prof = {"model": "ford-nugget-1", "engine": "ford-22tdci", "gearbox": "manual", "regime": "ford-22"}
    pre = client.post(f"/api/vehicles/{v['id']}/profile/preview", headers=auth, json={"profile": prof}).json()
    actions = {row["key"]: row["action"] for row in pre["rows"]}
    assert actions["timing_belt"] == "deactivate" and actions["oil"] == "update"
    assert pre["vehicle_changes"] == {"transmission": "manuell"}
    r = client.post(f"/api/vehicles/{v['id']}/profile/apply", headers=auth, json={"profile": prof, "keys": ["timing_belt", "oil"]})
    assert r.json()["changed"] == 2
    plan = client.get(f"/api/vehicles/{v['id']}/plan", headers=auth).json()
    by = {i["key"]: i for i in plan["items"] + plan["inactive"]}
    assert by["timing_belt"]["active"] is False
    assert by["oil"]["interval_km"] == 25000
    assert by["inspection"]["interval_km"] == 40000  # nicht ausgewählt, bleibt
    assert client.get(f"/api/vehicles/{v['id']}", headers=auth).json()["transmission"] == "manuell"


def test_api_profile_guess(client, auth, sharan):
    r = client.put(f"/api/vehicles/{sharan['id']}", headers=auth, json={**{k: sharan[k] for k in (
        "name", "make", "model", "variant", "body", "fuel", "transmission", "year", "plate")}, "engine_code": "CFFB"})
    assert r.status_code == 200, r.text
    g = client.get(f"/api/vehicles/{sharan['id']}/profile", headers=auth).json()
    assert g["guessed"] and g["profile"]["model"] == "vw-sharan-7n" and g["profile"]["gearbox"] == "dq250"


# ---------- Carly ----------

CARLY = """Carly – Diagnosebericht
VW Sharan 2.0 TDI (7N)
FIN: WVWZZZ7NZCV012345
Datum: 05.11.2026
Kilometerstand: 187.432 km

Motorelektronik (01)
P0401 00 - Abgasrückführung: Durchfluss zu gering
Status: sporadisch
P2002 - Partikelfilter Wirkungsgrad unter Schwellwert aktiv
Getriebeelektronik (02)
18010 - Spannungsversorgung Klemme 30 zu gering
Airbag (15)
Keine Fehler
Kombiinstrument (17)
U0121 Keine Kommunikation mit ABS
Seite 1 von 2
"""


def test_parse_carly():
    r = carly.parse_report(CARLY, date(2026, 12, 9))
    assert r["vin"] == "WVWZZZ7NZCV012345" and r["odometer"] == 187432 and r["date"] == "2026-11-05"
    codes = {c["code"]: c for c in r["codes"]}
    assert set(codes) == {"P0401", "P2002", "18010", "U0121"}
    assert codes["P0401"]["module"] == "Motorelektronik" and codes["P0401"]["status"] == "sporadisch"
    assert codes["P2002"]["description"] == "Partikelfilter Wirkungsgrad unter Schwellwert"
    assert codes["18010"]["module"] == "Getriebeelektronik"
    assert codes["U0121"]["module"] == "Kombiinstrument"
    assert carly.looks_like_report(CARLY)
    assert parsers.parse_document(CARLY)["kind"] == "diagnosis"


def test_parse_miles_and_hex():
    r = carly.parse_report("Mileage: 98,500 mi\nDME\n0x2A82 - VANOS Auslass\n12345 Musterstadt\n", date(2026, 1, 1))
    assert r["odometer"] == 158520
    assert [c["code"] for c in r["codes"]] == ["0x2A82"] and r["codes"][0]["module"] == "DME"


def test_api_upload_and_import(client, auth, sharan):
    vid = sharan["id"]
    client.post(f"/api/vehicles/{vid}/dtcs", headers=auth, json={"date": "2026-10-01", "code": "P0401", "status": "open"})
    client.post(f"/api/vehicles/{vid}/dtcs", headers=auth, json={"date": "2026-10-01", "code": "P0101", "status": "open"})
    files = {"file": ("carly.txt", CARLY.encode(), "text/plain")}
    r = client.post(f"/api/vehicles/{vid}/diagnosis/read", headers=auth, files=files)
    assert r.status_code == 200, r.text
    pre = r.json()
    by = {c["code"]: c for c in pre["codes"]}
    assert by["P0401"]["exists"] and not by["P2002"]["exists"]
    assert by["P0401"]["known"] == "Abgasrückführung: Durchfluss zu gering"
    assert any("kleiner" in n for n in pre["notes"])  # Sharan steht schon bei 200.000 km

    r = client.post(f"/api/vehicles/{vid}/diagnosis/import", headers=auth, json={
        "codes": pre["codes"], "date": pre["date"], "odometer": 201000, "close_missing": True})
    assert r.json() == {"added": 3, "skipped": 1, "closed": 1, "reading": True}
    dtcs = client.get(f"/api/vehicles/{vid}/dtcs", headers=auth).json()
    status = {d["code"]: d["status"] for d in dtcs}
    assert status["P0101"] == "fixed" and status["P2002"] == "open" and status["18010"] == "open"
    src = {d["code"]: d["source"] for d in dtcs}
    assert src["P2002"] == "carly"


def test_api_upload_pdf(client, auth, sharan):
    pdf = _pdf_with_text(["Carly Diagnose", "Kilometerstand: 201.500 km", "Motorelektronik (01)", "P0299 - Ladedruck zu niedrig"])
    files = {"file": ("bericht.pdf", pdf, "application/pdf")}
    r = client.post(f"/api/vehicles/{sharan['id']}/diagnosis/read", headers=auth, files=files)
    assert r.status_code == 200, r.text
    assert r.json()["read_by"] == "pdf"
    assert [c["code"] for c in r.json()["codes"]] == ["P0299"]
    assert r.json()["odometer"] == 201500


def _pdf_with_text(lines: list[str]) -> bytes:
    """Kleines PDF mit Textebene, ohne zusätzliche Bibliothek."""
    content = "BT /F1 12 Tf 50 780 Td 14 TL " + " ".join(f"({ln}) '" for ln in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = "%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out.encode("latin-1")))
        out += f"{i} 0 obj\n{o}\nendobj\n"
    xref = len(out.encode("latin-1"))
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode("latin-1")


def test_paperless_diagnosis_to_inbox(client, auth, sharan, monkeypatch):
    import httpx

    from app.integrations import paperless
    client.put("/api/integrations", headers=auth, json={"auto_accept": True, "paperless_url": "http://paperless.test",
                                                       "paperless_token": "abc", "paperless_tag": "Auto"})
    text = CARLY.replace("WVWZZZ7NZCV012345", "HH-TH 212")
    docs = [{"id": 7, "title": "Carly Sharan", "content": text, "created": "2026-11-05"}]

    def handler(req):
        return httpx.Response(200, json={"count": 1, "next": None, "results": docs})
    monkeypatch.setattr(paperless, "_client", lambda user: httpx.Client(base_url="http://paperless.test",
                                                                        transport=httpx.MockTransport(handler)))
    client.post("/api/integrations/paperless/sync?backfill=true", headers=auth)
    dtcs = client.get(f"/api/vehicles/{sharan['id']}/dtcs", headers=auth).json()
    assert {"P0401", "P2002", "18010", "U0121"} <= {d["code"] for d in dtcs}
    assert all(d["source"] == "paperless" for d in dtcs)


# ---------- echter Carly-Bericht (Webseite, als .mht gespeichert) ----------

import pathlib  # noqa: E402

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "carly_report.mht"


def test_real_carly_mht():
    res, how = carly.read_report(FIXTURE.read_bytes(), "", "Carly_Diagnose_Report_1.mht", date(2026, 12, 13))
    assert how == "carly-web" and res["make"] == "Volkswagen" and res["date"] == "2026-12-13"
    codes = {c["code"]: c for c in res["codes"]}
    assert len(codes) == 10
    assert codes["P018100"]["module"] == "Motor" and codes["P018100"]["severity"] == "schlecht" and codes["P018100"]["km"] == 268033
    assert codes["B10ABF0"]["km"] == 258987 and codes["P229F00"]["km"] is None
    assert codes["DTC_01407"]["module"] == "Standheizung" and codes["DTC_01407"]["description"] == "Flammenabbruch"
    assert codes["DTC_01207"]["module"] == "CAN Gateway"
    assert res["min_odometer"] == 268033 and "Getriebe" in res["passed"]


def test_real_carly_as_text_like_printed_pdf():
    html = carly.html_from_mht(FIXTURE.read_bytes())
    r = carly.parse_report(carly.html_to_text(html), date(2026, 12, 13))
    got = {c["code"]: (c["module"], c["severity"], c["km"]) for c in r["codes"]}
    assert got["P018200"] == ("Motor", "schlecht", 267701)
    assert got["DTC_01444"] == ("Standheizung", "akzeptabel", 267014)
    assert got["U014600"] == ("Telefon", "akzeptabel", 267333)
    assert len(got) == 10


def test_api_upload_mht_and_link(client, auth, sharan, monkeypatch):
    vid = sharan["id"]
    r = client.post(f"/api/vehicles/{vid}/diagnosis/read", headers=auth,
                    files={"file": ("Carly_Diagnose_Report_1.mht", FIXTURE.read_bytes(), "application/octet-stream")})
    assert r.status_code == 200, r.text
    pre = r.json()
    assert pre["read_by"] == "carly-web" and len(pre["codes"]) == 10
    assert pre["codes"][0]["known"] is None  # P0181 steht nicht in der kleinen Liste, Carlys Text reicht
    r = client.post(f"/api/vehicles/{vid}/diagnosis/import", headers=auth, json={"codes": pre["codes"], "date": pre["date"]})
    assert r.json()["added"] == 10 and r.json()["reading"] is False
    d = next(x for x in client.get(f"/api/vehicles/{vid}/dtcs", headers=auth).json() if x["code"] == "P018100")
    assert d["odometer"] == 268033 and "Bewertung schlecht" in d["note"]

    # Link: nur Carlys Berichtsseite
    assert client.post(f"/api/vehicles/{vid}/diagnosis/read-link", headers=auth,
                       json={"url": "https://example.org/fault-report?id=1"}).status_code == 422
    import httpx
    html = carly.html_from_mht(FIXTURE.read_bytes())

    class FakeClient:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def get(self, url, **k): return httpx.Response(200, text=html)
    from app.routers import diagnosis as dmod
    monkeypatch.setattr(dmod.httpx, "AsyncClient", FakeClient)
    r = client.post(f"/api/vehicles/{vid}/diagnosis/read-link", headers=auth,
                    json={"url": "https://reports-html.mycarly.io//fault-report?lng=de&id=FRabc"})
    assert r.status_code == 200, r.text
    assert all(c["exists"] for c in r.json()["codes"])
