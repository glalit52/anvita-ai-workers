import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import audit, jobs
from ..agents.runtime import resume_if_ready
from ..deps import Principal, client_ip, get_db, get_principal, require
from ..errors import not_found
from ..models import Connection, Role, Run, RunStatus
from ..security.crypto import encrypt_json

router = APIRouter(prefix="/v1/connections", tags=["connections"])


class ConnectionIn(BaseModel):
    app_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_-]+$")
    scope: Literal["workspace", "user", "shared"] = "workspace"
    credentials: dict[str, Any] = Field(default_factory=dict)
    shared_with: list[str] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)


class ConnectionOut(BaseModel):
    id: uuid.UUID
    app_id: str
    scope: str
    status: str
    shared_with: list[str]
    owner_user_id: uuid.UUID | None
    created_at: datetime
    has_credentials: bool


def _out(c: Connection) -> ConnectionOut:
    return ConnectionOut(id=c.id, app_id=c.app_id, scope=c.scope, status=c.status, shared_with=c.shared_with, owner_user_id=c.owner_user_id, created_at=c.created_at, has_credentials=bool(c.secret))


@router.get("", response_model=list[ConnectionOut])
async def list_connections(db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> list[ConnectionOut]:
    return [_out(c) for c in (await db.execute(select(Connection).order_by(Connection.created_at))).scalars()]


@router.post("", response_model=ConnectionOut, status_code=201)
async def connect(body: ConnectionIn, request: Request, db: AsyncSession = Depends(get_db), p: Principal = Depends(require(Role.member))) -> ConnectionOut:
    if body.scope == "workspace" and not p.at_least(Role.admin):
        body.scope = "user"  # members can only connect their own accounts
    owner = p.user_id if body.scope != "workspace" else None
    existing = (await db.execute(select(Connection).where(Connection.app_id == body.app_id, Connection.owner_user_id.is_(owner) if owner is None else Connection.owner_user_id == owner))).scalar_one_or_none()
    conn = existing or Connection(workspace_id=p.workspace_id, app_id=body.app_id, owner_user_id=owner)
    conn.scope, conn.shared_with, conn.meta, conn.status = body.scope, body.shared_with, body.meta, "healthy"
    if body.credentials:
        conn.secret = encrypt_json(body.credentials, p.workspace_id)
    if not existing:
        db.add(conn)
    await db.flush()
    await audit.record(db, p.workspace_id, "connection.created", f"{body.app_id} ({body.scope})", actor_type=p.actor_type, actor_id=p.actor_id, actor_name=p.name, ip=client_ip(request))
    # Resume runs that were waiting for this app.
    job_ids = []
    waiting = (await db.execute(select(Run).where(Run.status == RunStatus.waiting_input))).scalars()
    for run in waiting:
        calls = (run.state or {}).get("pending", {}).get("calls", [])
        if any(c.get("decision") == "connect" and c.get("app_id") == body.app_id for c in calls):
            if jid := await resume_if_ready(db, run.id, p.workspace_id):
                job_ids.append(jid)
    out = _out(conn)
    await db.commit()
    for jid in job_ids:
        jobs.kick_inline(jid)
    return out


@router.delete("/{connection_id}", status_code=204)
async def disconnect(connection_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db), p: Principal = Depends(require(Role.member))) -> None:
    c = await db.get(Connection, connection_id)
    if not c or (c.scope == "workspace" and not p.at_least(Role.admin)) or (c.owner_user_id and c.owner_user_id != p.user_id and not p.at_least(Role.admin)):
        raise not_found("connection")
    await audit.record(db, p.workspace_id, "connection.revoked", c.app_id, actor_type=p.actor_type, actor_id=p.actor_id, actor_name=p.name, ip=client_ip(request))
    await db.delete(c)
