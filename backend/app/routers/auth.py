"""Sign-up (creates a company and its first admin), login and the current user."""
from __future__ import annotations

import time
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import Organization, User
from ..schemas import MeOut, RegisterIn, TokenOut
from ..security import create_token, hash_password, verify_password
from ..services.audit import log

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Simple brute-force protection: 5 failed logins per email within 5 minutes locks that email for 5 minutes.
MAX_FAILURES, WINDOW_SECONDS = 5, 300
_failures: dict[str, list[float]] = defaultdict(list)


def _recent_failures(email: str) -> list[float]:
    now = time.monotonic()
    _failures[email] = [t for t in _failures[email] if now - t < WINDOW_SECONDS]
    return _failures[email]


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, db: Session = Depends(get_db)) -> TokenOut:
    email = body.email.lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    org = Organization(name=body.organization.strip())
    db.add(org); db.flush()
    user = User(organization_id=org.id, email=email, full_name=body.full_name.strip(),
                password_hash=hash_password(body.password), role="admin")
    db.add(user); db.flush()
    log(db, user, "register", f"Created organization '{org.name}'")
    db.commit()
    return TokenOut(access_token=create_token(user.id, org.id, user.role))


@router.post("/login", response_model=TokenOut)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> TokenOut:
    email = form.username.strip().lower()
    if len(_recent_failures(email)) >= MAX_FAILURES:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed attempts. Try again in a few minutes.")
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or not user.is_active or not verify_password(form.password, user.password_hash):
        _failures[email].append(time.monotonic())
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password",
                            headers={"WWW-Authenticate": "Bearer"})
    _failures.pop(email, None)
    log(db, user, "login")
    db.commit()
    return TokenOut(access_token=create_token(user.id, user.organization_id, user.role))


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)) -> MeOut:
    return MeOut(id=user.id, email=user.email, full_name=user.full_name, role=user.role, is_active=user.is_active,
                 created_at=user.created_at, organization=user.organization.name,
                 currency=user.organization.currency)
