"""Append-only JSON-diff audit logger."""

from typing import Any

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.iam_audit.models import AuditLog, User


async def record_audit(
    db: AsyncSession,
    *,
    actor: User,
    module: str,
    action: str,
    entity_type: str,
    entity_id: str,
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
    request: Request | None = None,
) -> AuditLog:
    """Append an immutable audit log entry inside the active DB transaction."""
    ip = request.client.host if request and request.client else "127.0.0.1"
    entry = AuditLog(
        actor_id=actor.id,
        actor_name=actor.full_name,
        ip_address=ip,
        module=module,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        old_values=old_values,
        new_values=new_values,
    )
    db.add(entry)
    return entry

