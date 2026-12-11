"""Tamper-evident audit log. Each workspace has its own hash chain; `verify_chain` detects edits or deletions."""

import hashlib
import json
import uuid
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from .db import utcnow
from .models import AuditEvent
from .security.pii import redact

GENESIS = "0" * 64


def _digest(prev: str, ev: dict[str, Any]) -> str:
    canonical = json.dumps(ev, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256((prev + canonical).encode()).hexdigest()


def _fields(e: AuditEvent) -> dict[str, Any]:
    return {
        "workspace_id": str(e.workspace_id),
        "ts": e.ts.isoformat(),
        "actor_type": e.actor_type,
        "actor_id": e.actor_id,
        "actor_name": e.actor_name,
        "action": e.action,
        "target": e.target,
        "meta": e.meta,
    }


async def record(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    action: str,
    target: str = "",
    *,
    actor_type: str = "user",
    actor_id: str | None = None,
    actor_name: str = "system",
    meta: dict[str, Any] | None = None,
    ip: str | None = None,
) -> AuditEvent:
    # Serialize appends per workspace so the chain stays linear under concurrency.
    await session.execute(text("select pg_advisory_xact_lock(hashtext(:k))"), {"k": f"audit:{workspace_id}"})
    prev = (
        await session.execute(
            select(AuditEvent.hash).where(AuditEvent.workspace_id == workspace_id).order_by(AuditEvent.id.desc()).limit(1)
        )
    ).scalar_one_or_none() or GENESIS
    ev = AuditEvent(
        workspace_id=workspace_id,
        ts=utcnow(),
        actor_type=actor_type,
        actor_id=actor_id,
        actor_name=actor_name,
        action=action,
        target=redact(target)[:500],
        meta=json.loads(redact(json.dumps(meta or {}, default=str))),
        ip=ip,
        prev_hash=prev,
    )
    ev.hash = _digest(prev, _fields(ev))
    session.add(ev)
    await session.flush()
    return ev


async def verify_chain(session: AsyncSession, workspace_id: uuid.UUID) -> tuple[bool, int | None]:
    """Return (ok, id of the first broken event)."""
    prev = GENESIS
    rows = (await session.execute(select(AuditEvent).where(AuditEvent.workspace_id == workspace_id).order_by(AuditEvent.id))).scalars()
    for e in rows:
        if e.prev_hash != prev or _digest(prev, _fields(e)) != e.hash:
            return False, e.id
        prev = e.hash
    return True, None
