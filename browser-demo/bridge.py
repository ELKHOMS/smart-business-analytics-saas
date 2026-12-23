"""Run the real FastAPI app inside the browser (Pyodide) for the static demo.

The React app's fetch("/api/...") calls are forwarded here by a Web Worker and
dispatched straight into the ASGI app, so the browser demo runs the SAME backend
code as the server: no mocked numbers. The database is an in-memory copy of the
synthetic demo database, so anything a visitor changes is gone on reload.
"""
from __future__ import annotations

import os
import secrets

os.environ.setdefault("SEED_DEMO", "0")
os.environ.setdefault("DATABASE_URL", "sqlite:////home/pyodide/saas.db")
# A fresh signing key per page load: tokens only live as long as the in-browser database.
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)

import anyio.to_thread  # noqa: E402


async def _run_sync(func, *args, abandon_on_cancel=False, cancellable=None, limiter=None):
    # WebAssembly has no threads: run the sync endpoint (and its dependencies) inline.
    return func(*args)


anyio.to_thread.run_sync = _run_sync

import hashlib  # noqa: E402

if not hasattr(hashlib, "pbkdf2_hmac"):
    # Pyodide's hashlib is built without OpenSSL, which provides pbkdf2_hmac. This is
    # the standard PBKDF2 (RFC 8018) built on hashlib.new(), as CPython shipped before 3.12.
    def _pbkdf2_hmac(hash_name: str, password: bytes, salt: bytes, iterations: int, dklen=None) -> bytes:
        inner, outer = hashlib.new(hash_name), hashlib.new(hash_name)
        blocksize = getattr(inner, "block_size", 64)
        if len(password) > blocksize:
            password = hashlib.new(hash_name, password).digest()
        password = password + b"\x00" * (blocksize - len(password))
        inner.update(password.translate(bytes(x ^ 0x36 for x in range(256))))
        outer.update(password.translate(bytes(x ^ 0x5C for x in range(256))))

        def prf(msg: bytes) -> bytes:
            icpy, ocpy = inner.copy(), outer.copy()
            icpy.update(msg)
            ocpy.update(icpy.digest())
            return ocpy.digest()

        dklen = dklen or outer.digest_size
        dkey, loop = b"", 1
        while len(dkey) < dklen:
            prev = prf(salt + loop.to_bytes(4, "big"))
            rkey = int.from_bytes(prev, "big")
            for _ in range(iterations - 1):
                prev = prf(prev)
                rkey ^= int.from_bytes(prev, "big")
            loop += 1
            dkey += rkey.to_bytes(inner.digest_size, "big")
        return dkey[:dklen]

    hashlib.pbkdf2_hmac = _pbkdf2_hmac

from app import security  # noqa: E402

# PBKDF2 at 310k rounds takes seconds in WebAssembly. The demo database stores its
# hashes at 20k rounds (the round count is saved in each hash), and accounts made
# in the browser use the same, so sign-in stays quick. The server keeps 310k.
security.hash_password.__defaults__ = (20_000,)

from app.main import app  # noqa: E402


async def handle(method: str, path: str, query: str, headers: list, body: bytes) -> dict:
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method.upper(),
        "scheme": "https", "path": path, "raw_path": path.encode(), "query_string": query.encode(),
        "root_path": "", "headers": [(k.lower().encode(), v.encode()) for k, v in headers],
        "client": ("127.0.0.1", 0), "server": ("browser", 443),
    }
    sent = False

    async def receive():
        nonlocal sent
        if sent:
            return {"type": "http.disconnect"}
        sent = True
        return {"type": "http.request", "body": bytes(body), "more_body": False}

    out = {"status": 500, "headers": [], "body": b""}
    chunks: list[bytes] = []

    async def send(message):
        if message["type"] == "http.response.start":
            out["status"] = message["status"]
            out["headers"] = [(k.decode(), v.decode()) for k, v in message.get("headers", [])]
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    await app(scope, receive, send)
    out["body"] = b"".join(chunks)
    return out
