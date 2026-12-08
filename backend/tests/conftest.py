import os
import tempfile

_db = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db}"
os.environ.setdefault("ALLOW_REGISTRATION", "true")
os.environ["REMINDERS_ENABLED"] = "false"
os.environ["JOBS_ENABLED"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-0123456789"

import itertools  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

_n = itertools.count()


@pytest.fixture(autouse=True)
def _reset_ratelimit():
    from app import ratelimit
    ratelimit.reset()
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth(client):
    """Neues Konto, liefert Header."""
    email = f"user{next(_n)}@example.org"
    r = client.post("/api/auth/register", json={"email": email, "password": "geheim-genug-123"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def sharan(client, auth):
    r = client.post("/api/vehicles", headers=auth, json={
        "name": "Sharan", "make": "VW", "model": "Sharan", "variant": "2.0 TDI", "body": "van", "fuel": "diesel",
        "transmission": "automatik", "year": 2012, "plate": "hh-th 212", "current_km": 200000,
        "hu_due": "2027-03-01", "default_plan": True,
    })
    assert r.status_code == 201, r.text
    return r.json()
