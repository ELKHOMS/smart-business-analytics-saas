import os
import tempfile
from pathlib import Path

import pytest

_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{Path(_tmp) / 'test.db'}")
os.environ["SECRET_KEY"] = "test-only-secret-key-not-used-anywhere-else-0123456789"
os.environ["SEED_DEMO"] = "1"
os.environ["DEMO_PASSWORD"] = "demo-only-password"

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

DEMO_PASSWORD = "demo-only-password"


@pytest.fixture(scope="session")
def client():
    Base.metadata.drop_all(engine)  # fresh schema (also when DATABASE_URL points at a CI PostgreSQL)
    with TestClient(app) as c:  # runs the lifespan: create tables + seed the demo company
        yield c


def _token(client, email, password=DEMO_PASSWORD):
    r = client.post("/api/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin(client):
    return _token(client, "admin@nilehome.example")


@pytest.fixture(scope="session")
def analyst(client):
    return _token(client, "analyst@nilehome.example")


@pytest.fixture(scope="session")
def viewer(client):
    return _token(client, "viewer@nilehome.example")


@pytest.fixture(scope="session")
def other_company(client):
    """A second tenant registered through the API, with no data yet."""
    r = client.post("/api/auth/register", json={"organization": "Delta Electronics", "full_name": "Sara Adel",
                                                 "email": "owner@delta.example", "password": "another-pass-123"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
