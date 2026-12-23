"""Audit trail: who did what, per organization."""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import AuditLog, User


def log(db: Session, user: User, action: str, detail: str = "") -> None:
    db.add(AuditLog(organization_id=user.organization_id, user_id=user.id, action=action, detail=detail[:400]))
