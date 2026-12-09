import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import audit, jobs
from ..agents.runtime import resume_if_ready
from ..agents.tools import REGISTRY, validate
from ..db import utcnow
from ..deps import Principal, client_ip, get_db, get_principal
from ..errors import ApiError, bad_request, forbidden, not_found
from ..models import Approval, ApprovalStatus, Role

router = APIRouter(prefix="/v1/approvals", tags=["approvals"])


class ApprovalOut(BaseModel):
    id: uuid.UUID
    run_id: uuid.UUID
    tool_name: str
    title: str
    payload: dict[str, Any]
    risk: str
    reason: str
    approver_role: Role
    status: ApprovalStatus
    requested_by: str
    created_at: datetime
    expires_at: datetime | None
    decided_at: datetime | None
    edited_payload: dict[str, Any] | None


class DecisionIn(BaseModel):
    decision: Literal["approved", "rejected"]
    edited_payload: dict[str, Any] | None = None
    note: str | None = None


def _out(a: Approval) -> ApprovalOut:
    return ApprovalOut.model_validate(a, from_attributes=True)


@router.get("", response_model=list[ApprovalOut])
async def list_approvals(status: ApprovalStatus | None = Query(None), limit: int = Query(100, le=500), db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> list[ApprovalOut]:
    q = select(Approval).order_by(Approval.created_at.desc()).limit(limit)
    if status:
        q = q.where(Approval.status == status)
    return [_out(a) for a in (await db.execute(q)).scalars()]


@router.get("/count")
async def pending_count(db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> dict[str, int]:
    n = (await db.execute(select(func.count()).where(Approval.status == ApprovalStatus.pending))).scalar_one()
    return {"pending": n}


@router.post("/{approval_id}/decision", response_model=ApprovalOut)
async def decide(approval_id: uuid.UUID, body: DecisionIn, request: Request, db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> ApprovalOut:
    a = await db.get(Approval, approval_id, with_for_update=True)
    if not a:
        raise not_found("approval")
    if not p.at_least(a.approver_role):
        raise forbidden(f"This approval needs the {a.approver_role.value} role or higher")
    if a.status != ApprovalStatus.pending:
        raise ApiError(409, "already_decided", f"This request was already {a.status.value}")
    if a.expires_at and a.expires_at < utcnow():
        a.status = ApprovalStatus.expired
        raise ApiError(409, "expired", "This request expired")
    if body.edited_payload is not None:
        if body.decision != "approved":
            raise bad_request("Only approvals can carry an edited payload")
        spec = REGISTRY.get(a.tool_name)
        problems = validate(body.edited_payload, spec.input_schema) if spec else ["unknown tool"]
        if problems:
            raise bad_request("; ".join(problems), "invalid_payload")
        a.edited_payload = body.edited_payload
    a.status = ApprovalStatus(body.decision)
    a.decided_by, a.decided_at = p.user_id, utcnow()
    await audit.record(db, p.workspace_id, f"approval.{body.decision}", a.title, actor_type=p.actor_type, actor_id=p.actor_id, actor_name=p.name, ip=client_ip(request), meta={"edited": body.edited_payload is not None, "note": body.note, "run_id": str(a.run_id)})
    await db.flush()
    remaining = (await db.execute(select(func.count()).where(Approval.run_id == a.run_id, Approval.status == ApprovalStatus.pending))).scalar_one()
    job_id = None if remaining else await resume_if_ready(db, a.run_id, p.workspace_id)
    out = _out(a)
    await db.commit()
    if job_id:
        jobs.kick_inline(job_id)
    return out
