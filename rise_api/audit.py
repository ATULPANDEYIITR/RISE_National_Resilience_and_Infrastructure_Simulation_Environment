"""Append-only audit event helper. Sensitive note bodies and credentials are never recorded."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from .models import AuditEvent


def record_event(
    session: Session,
    *,
    actor_user_id: UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict | None = None,
) -> AuditEvent:
    event = AuditEvent(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
    )
    session.add(event)
    return event
