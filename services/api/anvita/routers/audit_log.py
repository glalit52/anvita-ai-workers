import csv
import io

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import audit
from ..deps import Principal, get_db, require
from ..models import AuditEvent, Role
from ..schemas import AuditOut, Page

router = APIRouter(prefix="/v1/audit", tags=["audit"])


@router.get("", response_model=Page[AuditOut])
async def list_events(
    limit: int = Query(50, ge=1, le=500),
    before: int | None = None,
    action: str | None = Query(None, max_length=120),
    db: AsyncSession = Depends(get_db),
    p: Principal = Depends(require(Role.admin)),
) -> Page[AuditOut]:
    q = select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit + 1)
    if before:
        q = q.where(AuditEvent.id < before)
    if action:
        q = q.where(AuditEvent.action.startswith(action))
    rows = list((await db.execute(q)).scalars())
    nxt = str(rows[limit - 1].id) if len(rows) > limit else None
    return Page[AuditOut](items=[AuditOut.model_validate(r) for r in rows[:limit]], next_cursor=nxt)


@router.get("/verify")
async def verify(db: AsyncSession = Depends(get_db), p: Principal = Depends(require(Role.admin))) -> dict:
    ok, broken = await audit.verify_chain(db, p.workspace_id)
    return {"valid": ok, "first_broken_id": broken}


@router.get("/export.csv")
async def export_csv(db: AsyncSession = Depends(get_db), p: Principal = Depends(require(Role.admin))) -> StreamingResponse:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "ts", "actor_type", "actor", "action", "target", "ip", "hash"])
    for e in (await db.execute(select(AuditEvent).order_by(AuditEvent.id))).scalars():
        w.writerow([e.id, e.ts.isoformat(), e.actor_type, e.actor_name, e.action, e.target, e.ip or "", e.hash])
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"content-disposition": "attachment; filename=audit.csv"})
