"""FastAPI application: API under /api, the built React app at /."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from .config import settings
from .db import Base, SessionLocal, engine
from .models import Organization
from .routers import analytics, auth, data, users
from .seed import create_demo

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def init_db() -> None:
    Base.metadata.create_all(engine)
    if settings.seed_demo:
        with SessionLocal() as db:
            if db.scalar(select(Organization.id).limit(1)) is None:
                create_demo(db, settings.demo_password)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Smart Business Analytics API", version="1.0.0", lifespan=lifespan,
              description="Multi-tenant sales analytics: KPIs, P&L, product and customer analysis, "
                          "forecasting and recommendations.")
app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])
for r in (auth.router, users.router, analytics.router, data.router):
    app.include_router(r)


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok"}


if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        target = (FRONTEND_DIST / path).resolve()
        if path and target.is_file() and FRONTEND_DIST in target.parents:
            return FileResponse(target)
        return FileResponse(FRONTEND_DIST / "index.html")
