import itertools

import pytest

_n = itertools.count()


def _account(client, name=None, invite=None):
    email = f"partner{next(_n)}@example.org"
    body = {"email": email, "password": "geheim-genug-123", **({"name": name} if name else {}), **({"invite": invite} if invite else {})}
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201, r.text
    return email, {"Authorization": f"Bearer {r.json()['access_token']}"}


def _admin(client, auth):
    # Das erste Konto der Testsitzung ist Admin; die Fixture-Konten sind normale Nutzer.
    from app.database import SessionLocal
    from app.models import User
    me = client.get("/api/me", headers=auth).json()
    with SessionLocal() as db:
        db.get(User, me["id"]).role = "admin"
        db.commit()
    return auth


def test_share_edit_and_view(client, auth, sharan):
    vid = sharan["id"]
    email, partner = _account(client, name="Maike")
    # vor dem Teilen: nicht sichtbar
    assert client.get(f"/api/vehicles/{vid}", headers=partner).status_code == 404
    assert client.post(f"/api/vehicles/{vid}/shares", headers=auth, json={"email": "gibtsnicht@example.org"}).status_code == 404
    r = client.post(f"/api/vehicles/{vid}/shares", headers=auth, json={"email": email, "role": "edit"})
    assert r.status_code == 201, r.text
    sid = r.json()["id"]

    lst = client.get("/api/vehicles", headers=partner).json()
    assert [v["id"] for v in lst] == [vid] and lst[0]["access"] == "edit" and lst[0]["shared_by"]
    # eintragen geht
    r = client.post(f"/api/vehicles/{vid}/fuel", headers=partner, json={"date": "2026-12-01", "odometer": 200500, "liters": 50, "total_cost": 85, "full": True})
    assert r.status_code == 201, r.text
    # Fahrt von Hand: Fahrer ist der Name
    r = client.post(f"/api/vehicles/{vid}/trips", headers=partner, json={"date": "2026-12-02", "start_time": "08:00", "end_time": "08:30", "distance_km": 20})
    assert r.json()["driver"] == "Maike"
    # nur Besitzer: löschen, teilen, OBD-Schlüssel, HA
    assert client.delete(f"/api/vehicles/{vid}", headers=partner).status_code == 403
    assert client.post(f"/api/vehicles/{vid}/shares", headers=partner, json={"email": "x@example.org"}).status_code == 403
    assert client.post(f"/api/vehicles/{vid}/obd/token", headers=partner).status_code == 403
    m = client.get(f"/api/vehicles/{vid}/members", headers=partner).json()
    assert m["my_role"] == "edit" and [x["role"] for x in m["members"]] == ["owner", "edit"]

    # nur ansehen
    client.put(f"/api/vehicles/{vid}/shares/{sid}", headers=auth, json={"role": "view"})
    assert client.get(f"/api/vehicles/{vid}/plan", headers=partner).status_code == 200
    r = client.post(f"/api/vehicles/{vid}/fuel", headers=partner, json={"date": "2026-12-03", "odometer": 200900, "liters": 40, "full": True})
    assert r.status_code == 403
    fuel_id = client.get(f"/api/vehicles/{vid}/fuel", headers=partner).json()["entries"][0]["id"]
    assert client.delete(f"/api/fuel/{fuel_id}", headers=partner).status_code == 403
    assert client.post(f"/api/vehicles/{vid}/select", headers=partner).status_code == 204  # Auswahl merken ist kein Ändern
    assert client.get("/api/cockpit", headers=partner).json()["vehicle"]["access"] == "view"

    # Partner verlässt das Fahrzeug
    assert client.delete(f"/api/vehicles/{vid}/shares/{sid}", headers=partner).status_code == 204
    assert client.get(f"/api/vehicles/{vid}", headers=partner).status_code == 404
    assert client.get("/api/vehicles", headers=partner).json() == []


def test_invite_with_vehicle_and_admin(client, auth, sharan):
    admin = _admin(client, auth)
    _, stranger = _account(client)
    assert client.get("/api/admin/users", headers=stranger).status_code == 403
    r = client.post("/api/admin/invites", headers=admin, json={"note": "Maike", "vehicle_id": sharan["id"], "share_role": "edit", "days": 3})
    assert r.status_code == 201, r.text
    link = r.json()["link"]
    raw = link.split("invite=")[1]
    info = client.get(f"/api/auth/invite/{raw}").json()
    assert info["vehicle"] == "Sharan"

    from app.config import settings
    old = settings.allow_registration
    settings.allow_registration = False
    try:
        assert client.post("/api/auth/register", json={"email": "zu@example.org", "password": "geheim-genug-123"}).status_code == 403
        email, invited = _account(client, invite=raw)
        assert client.post("/api/auth/register", json={"email": "nochmal@example.org", "password": "geheim-genug-123", "invite": raw}).status_code == 410
    finally:
        settings.allow_registration = old
    assert client.get("/api/vehicles", headers=invited).json()[0]["id"] == sharan["id"]
    invites = client.get("/api/admin/invites", headers=admin).json()
    assert invites[0]["used_by"] == email

    users = client.get("/api/admin/users", headers=admin).json()
    uid = next(u["id"] for u in users if u["email"] == email)
    me = next(u for u in users if u["me"])
    assert client.put(f"/api/admin/users/{me['id']}", headers=admin, json={"active": False}).status_code == 409

    # sperren meldet sofort ab
    assert client.put(f"/api/admin/users/{uid}", headers=admin, json={"active": False}).json()["active"] is False
    assert client.get("/api/me", headers=invited).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": "geheim-genug-123"}).status_code == 403
    client.put(f"/api/admin/users/{uid}", headers=admin, json={"active": True})

    # Passwort-Link
    link = client.post(f"/api/admin/users/{uid}/reset", headers=admin).json()["link"]
    tok = link.split("reset=")[1]
    r = client.post("/api/auth/reset", json={"token": tok, "password": "ganz-neues-passwort"})
    assert r.status_code == 200 and r.json()["email"] == email
    assert client.post("/api/auth/reset", json={"token": tok, "password": "noch-ein-passwort"}).status_code == 410
    assert client.post("/api/auth/login", json={"email": email, "password": "ganz-neues-passwort"}).status_code == 200

    # löschen
    assert client.delete(f"/api/admin/users/{uid}", headers=admin).status_code == 204
    assert all(u["email"] != email for u in client.get("/api/admin/users", headers=admin).json())
    members = client.get(f"/api/vehicles/{sharan['id']}/members", headers=admin).json()["members"]
    assert len(members) == 1


def test_inbox_matches_shared_vehicle(client, auth, sharan):
    email, partner = _account(client)
    client.post(f"/api/vehicles/{sharan['id']}/shares", headers=auth, json={"email": email, "role": "edit"})
    from app.database import SessionLocal
    from app.models import User
    from app import inbox
    with SessionLocal() as db:
        u = db.scalar(__import__("sqlalchemy").select(User).where(User.email == email))
        v, certain = inbox.match_vehicle(u, "Quittung HH-TH 212 Diesel")
        assert v.id == sharan["id"] and certain


def test_existing_account_accepts_vehicle_invite(client, auth, sharan):
    admin = _admin(client, auth)
    _, other = _account(client)
    raw = client.post("/api/admin/invites", headers=admin, json={"vehicle_id": sharan["id"], "share_role": "view"}).json()["link"].split("invite=")[1]
    r = client.post(f"/api/auth/invite/{raw}/accept", headers=other)
    assert r.json()["vehicle_id"] == sharan["id"]
    assert client.get("/api/vehicles", headers=other).json()[0]["access"] == "view"
    assert client.post(f"/api/auth/invite/{raw}/accept", headers=other).status_code == 410
    plain = client.post("/api/admin/invites", headers=admin, json={}).json()["link"].split("invite=")[1]
    assert client.post(f"/api/auth/invite/{plain}/accept", headers=other).status_code == 409
