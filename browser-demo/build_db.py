"""Build the synthetic demo database shipped with the browser demo (saas.db)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

out = Path(sys.argv[1]).resolve()
out.unlink(missing_ok=True)
os.environ["DATABASE_URL"] = f"sqlite:///{out}"
os.environ["SEED_DEMO"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import security  # noqa: E402

security.hash_password.__defaults__ = (20_000,)  # see bridge.py

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.seed import create_demo  # noqa: E402

Base.metadata.create_all(engine)
with SessionLocal() as db:
    create_demo(db, "demo-only-password")
engine.dispose()
print(out, out.stat().st_size // 1024, "KB")
