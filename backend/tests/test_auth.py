import jwt
import pytest

from app.security import create_token, decode_token, hash_password, verify_password


def test_password_hashing():
    h = hash_password("s3cret-pass", iterations=1000)
    assert h.startswith("pbkdf2_sha256$1000$")
    assert verify_password("s3cret-pass", h)
    assert not verify_password("wrong", h)
    assert not verify_password("s3cret-pass", "garbage")
    assert hash_password("same", iterations=1000) != hash_password("same", iterations=1000)  # random salt


def test_token_roundtrip_and_expiry():
    payload = decode_token(create_token(7, 3, "analyst"))
    assert payload["sub"] == "7" and payload["org"] == 3 and payload["role"] == "analyst"
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(create_token(7, 3, "analyst", minutes=-1))


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_login_and_me(client, admin):
    me = client.get("/api/auth/me", headers=admin).json()
    assert me["email"] == "admin@nilehome.example"
    assert me["role"] == "admin"
    assert me["organization"] == "Nile Home Store (demo)"


def test_requires_token(client):
    assert client.get("/api/analytics/kpis").status_code == 401
    assert client.get("/api/analytics/kpis", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_wrong_password_then_lockout(client):
    for _ in range(5):
        r = client.post("/api/auth/login", data={"username": "viewer@nilehome.example", "password": "nope-nope"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", data={"username": "viewer@nilehome.example", "password": "nope-nope"})
    assert r.status_code == 429
    from app.routers import auth
    auth._failures.clear()


def test_register_validation_and_duplicates(client, other_company):
    r = client.post("/api/auth/register", json={"organization": "X", "full_name": "Ab", "email": "bad",
                                                 "password": "short"})
    assert r.status_code == 422
    r = client.post("/api/auth/register", json={"organization": "Again", "full_name": "Sara Adel",
                                                 "email": "OWNER@delta.example", "password": "another-pass-123"})
    assert r.status_code == 409
