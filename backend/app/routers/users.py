"""Team management inside one organization (admin only) and the audit log."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import admin_only
from ..models import AuditLog, User
from ..schemas import UserCreate, UserOut, UserUpdate
from ..security import hash_password
from ..services.audit import log

router = APIRouter(prefix="/api", tags=["team"])


def _member(db: Session, admin: User, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or user.organization_id != admin.organization_id:  # never reveal other tenants' users
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


@router.get("/users", response_model=list[UserOut])
def list_users(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return db.scalars(select(User).where(User.organization_id == admin.organization_id).order_by(User.id)).all()


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    user = User(organization_id=admin.organization_id, email=email, full_name=body.full_name.strip(),
                password_hash=hash_password(body.password), role=body.role)
    db.add(user); db.flush()
    log(db, admin, "user_created", f"{email} as {body.role}")
    db.commit()
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, admin: User = Depends(admin_only),
                db: Session = Depends(get_db)):
    user = _member(db, admin, user_id)
    if user.id == admin.id and (body.role not in (None, "admin") or body.is_active is False):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot remove your own admin access")
    changes = []
    if body.role is not None and body.role != user.role:
        changes.append(f"role {user.role} -> {body.role}"); user.role = body.role
    if body.is_active is not None and body.is_active != user.is_active:
        changes.append("activated" if body.is_active else "deactivated"); user.is_active = body.is_active
    if changes:
        log(db, admin, "user_updated", f"{user.email}: {', '.join(changes)}")
    db.commit()
    return user


@router.get("/audit")
def audit_log(limit: int = Query(100, ge=1, le=500), admin: User = Depends(admin_only),
              db: Session = Depends(get_db)):
    rows = db.execute(
        select(AuditLog.created_at, AuditLog.action, AuditLog.detail, User.email)
        .join(User, User.id == AuditLog.user_id, isouter=True)
        .where(AuditLog.organization_id == admin.organization_id)
        .order_by(AuditLog.id.desc()).limit(limit)).all()
    return [{"time": r.created_at.isoformat(), "action": r.action, "detail": r.detail, "user": r.email} for r in rows]
