"""The browser-demo bridge, run under CPython: same ASGI dispatch the Web Worker uses.

Run from the repo root:  python -m pytest browser-demo -q
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


@pytest.fixture(scope="module")
def bridge(tmp_path_factory):
    db = tmp_path_factory.mktemp("demo") / "saas.db"
    subprocess.run([sys.executable, str(HERE / "build_db.py"), str(db)], check=True, capture_output=True)
    os.environ["DATABASE_URL"] = f"sqlite:///{db}"
    sys.path[:0] = [str(HERE), str(HERE.parent / "backend")]
    import bridge as b
    return b


def call(b, method, path, query="", headers=(), body=b""):
    out = asyncio.run(b.handle(method, path, query, list(headers), body))
    return out["status"], out["body"]


def token(b, email="admin@nilehome.example"):
    status, body = call(b, "POST", "/api/auth/login", headers=[("content-type", "application/x-www-form-urlencoded")],
                        body=f"username={email}&password=demo-only-password".encode())
    assert status == 200, body
    return [("authorization", "Bearer " + json.loads(body)["access_token"])]


def test_pbkdf2_fallback_matches_openssl():
    src = (HERE / "bridge.py").read_text()
    start, end = src.index("    def _pbkdf2_hmac"), src.index("    hashlib.pbkdf2_hmac =")
    ns = {"hashlib": hashlib}
    exec("\n".join(line[4:] for line in src[start:end].splitlines()), ns)
    for pw in (b"short", b"x" * 100):
        assert ns["_pbkdf2_hmac"]("sha256", pw, b"salt" * 4, 500) == hashlib.pbkdf2_hmac("sha256", pw, b"salt" * 4, 500)


def test_login_and_dashboard(bridge):
    h = token(bridge)
    for path in ("/api/analytics/kpis", "/api/analytics/monthly", "/api/analytics/products",
                 "/api/analytics/segments", "/api/analytics/forecast", "/api/analytics/recommendations"):
        status, body = call(bridge, "GET", path, headers=h)
        assert status == 200, (path, body[:200])
    status, body = call(bridge, "GET", "/api/analytics/kpis", "region=Delta&category=Kitchen", headers=h)
    assert status == 200 and json.loads(body)["current"]["orders"] > 0


def test_roles_and_bad_password(bridge):
    assert call(bridge, "GET", "/api/users", headers=token(bridge, "viewer@nilehome.example"))[0] == 403
    status, _ = call(bridge, "POST", "/api/auth/login", headers=[("content-type", "application/x-www-form-urlencoded")],
                     body=b"username=admin%40nilehome.example&password=wrong")
    assert status == 401


def test_excel_export_is_a_real_workbook(bridge):
    status, body = call(bridge, "GET", "/api/data/export", headers=token(bridge))
    assert status == 200 and body[:2] == b"PK"
