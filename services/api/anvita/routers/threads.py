import json
import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import events, jobs
from ..catalog import get_agent
from ..deps import Principal, get_db, get_principal, require
from ..errors import ApiError, not_found
from ..models import Artifact, Message, Role, Run, RunStatus, RunStep, Thread

router = APIRouter(prefix="/v1", tags=["threads"])


class ThreadIn(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    agent_id: str | None = Field(default=None, max_length=80)


class ThreadPatch(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    pinned: bool | None = None


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=50000)
    attachments: list[dict[str, Any]] = Field(default_factory=list, max_length=20)


class ThreadOut(BaseModel):
    id: uuid.UUID
    title: str
    channel: str
    agent_id: str | None
    pinned: bool
    status: str
    updated_at: datetime


class MessageOut(BaseModel):
    id: uuid.UUID
    role: str
    run_id: uuid.UUID | None
    blocks: list[dict[str, Any]]
    created_at: datetime


class ThreadDetail(ThreadOut):
    messages: list[MessageOut]


class RunOut(BaseModel):
    id: uuid.UUID
    status: RunStatus
    thread_id: uuid.UUID | None
    agent_id: str | None
    credits_used: int
    input_tokens: int
    output_tokens: int
    error: str | None
    created_at: datetime
    finished_at: datetime | None


def _t(t: Thread) -> ThreadOut:
    return ThreadOut(id=t.id, title=t.title, channel=t.channel, agent_id=t.agent_id, pinned=t.pinned, status=t.status, updated_at=t.updated_at)


@router.get("/threads", response_model=list[ThreadOut])
async def list_threads(limit: int = Query(50, le=200), db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> list[ThreadOut]:
    q = select(Thread).order_by(Thread.pinned.desc(), Thread.updated_at.desc()).limit(limit)
    if not p.at_least(Role.admin):
        q = q.where(Thread.created_by == p.user_id)
    return [_t(t) for t in (await db.execute(q)).scalars()]


@router.post("/threads", response_model=ThreadOut, status_code=201)
async def create_thread(body: ThreadIn, db: AsyncSession = Depends(get_db), p: Principal = Depends(require(Role.member))) -> ThreadOut:
    agent = get_agent(body.agent_id)
    t = Thread(workspace_id=p.workspace_id, title=body.title or f"New task with {agent.name}", agent_id=agent.id, created_by=p.user_id)
    db.add(t)
    await db.flush()
    return _t(t)


async def _thread(db: AsyncSession, thread_id: uuid.UUID, p: Principal) -> Thread:
    t = await db.get(Thread, thread_id)
    if not t or (t.created_by != p.user_id and not p.at_least(Role.admin)):
        raise not_found("thread")
    return t


@router.get("/threads/{thread_id}", response_model=ThreadDetail)
async def get_thread(thread_id: uuid.UUID, db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> ThreadDetail:
    t = await _thread(db, thread_id, p)
    msgs = (await db.execute(select(Message).where(Message.thread_id == t.id).order_by(Message.created_at))).scalars()
    return ThreadDetail(**_t(t).model_dump(), messages=[MessageOut(id=m.id, role=m.role, run_id=m.run_id, blocks=m.blocks, created_at=m.created_at) for m in msgs])


@router.patch("/threads/{thread_id}", response_model=ThreadOut)
async def patch_thread(thread_id: uuid.UUID, body: ThreadPatch, db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> ThreadOut:
    t = await _thread(db, thread_id, p)
    if body.title is not None:
        t.title = body.title
    if body.pinned is not None:
        t.pinned = body.pinned
    return _t(t)


@router.delete("/threads/{thread_id}", status_code=204)
async def delete_thread(thread_id: uuid.UUID, db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> None:
    await db.delete(await _thread(db, thread_id, p))


@router.post("/threads/{thread_id}/messages", response_model=RunOut, status_code=202)
async def send_message(thread_id: uuid.UUID, body: MessageIn, db: AsyncSession = Depends(get_db), p: Principal = Depends(require(Role.member))) -> RunOut:
    t = await _thread(db, thread_id, p)
    busy = (await db.execute(select(Run.id).where(Run.thread_id == t.id, Run.status.in_([RunStatus.queued, RunStatus.running])))).first()
    if busy:
        raise ApiError(409, "run_in_progress", "Anvita is still working on the previous message")
    # Continue the conversation: carry the last run's transcript forward.
    prev = (await db.execute(select(Run).where(Run.thread_id == t.id).order_by(Run.created_at.desc()).limit(1))).scalar_one_or_none()
    transcript = list(prev.transcript) if prev and prev.status in (RunStatus.succeeded, RunStatus.failed) else []
    content: list[dict[str, Any]] = [{"type": "text", "text": body.text}]
    for a in body.attachments:
        if a.get("type") == "text" and a.get("text"):
            content.insert(0, {"type": "text", "text": f"Attached file {a.get('name', 'file')}:\n{a['text'][:200000]}"})
    transcript.append({"role": "user", "content": content})
    user_blocks: list[dict[str, Any]] = [{"type": "text", "text": body.text}]
    if body.attachments:
        user_blocks.append({"type": "attachments", "files": [{"name": a.get("name"), "size": a.get("size")} for a in body.attachments]})
    db.add(Message(workspace_id=p.workspace_id, thread_id=t.id, role="user", author_id=p.user_id, blocks=user_blocks))
    run = Run(workspace_id=p.workspace_id, thread_id=t.id, agent_id=t.agent_id, kind="agent", transcript=transcript, input={"text": body.text}, created_by=p.user_id)
    db.add(run)
    await db.flush()
    assistant = Message(workspace_id=p.workspace_id, thread_id=t.id, role="assistant", run_id=run.id, blocks=[])
    db.add(assistant)
    await db.flush()
    run.state = {"message_id": str(assistant.id)}
    if t.title.startswith("New task"):
        t.title = body.text[:80]
    t.status = "running"
    job = await jobs.enqueue(db, "run.execute", {"run_id": str(run.id)}, p.workspace_id)
    await db.commit()
    jobs.kick_inline(job.id)
    return _run_out(run)


def _run_out(r: Run) -> RunOut:
    return RunOut(id=r.id, status=r.status, thread_id=r.thread_id, agent_id=r.agent_id, credits_used=r.credits_used, input_tokens=r.input_tokens, output_tokens=r.output_tokens, error=r.error, created_at=r.created_at, finished_at=r.finished_at)


@router.get("/runs/{run_id}", response_model=RunOut)
async def get_run(run_id: uuid.UUID, db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> RunOut:
    r = await db.get(Run, run_id)
    if not r:
        raise not_found("run")
    return _run_out(r)


@router.get("/runs/{run_id}/steps")
async def run_steps(run_id: uuid.UUID, db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> list[dict[str, Any]]:
    rows = (await db.execute(select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.seq))).scalars()
    return [{"seq": s.seq, "type": s.type, "name": s.name, "status": s.status, "input": s.input, "output": s.output, "duration_ms": s.duration_ms, "created_at": s.created_at} for s in rows]


@router.post("/runs/{run_id}/cancel", response_model=RunOut)
async def cancel_run(run_id: uuid.UUID, db: AsyncSession = Depends(get_db), p: Principal = Depends(require(Role.member))) -> RunOut:
    r = await db.get(Run, run_id)
    if not r:
        raise not_found("run")
    if r.status in (RunStatus.queued, RunStatus.running, RunStatus.waiting_approval, RunStatus.waiting_input):
        r.status = RunStatus.cancelled
        await events.publish(str(r.id), {"type": "run.cancelled", "run_id": str(r.id)})
    return _run_out(r)


@router.get("/runs/{run_id}/events")
async def run_events(run_id: uuid.UUID, last_event_id: str | None = Header(default=None), db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> StreamingResponse:
    """Server-sent events for a run. Reconnect with Last-Event-ID to resume without losing events."""
    r = await db.get(Run, run_id)
    if not r:
        raise not_found("run")

    async def stream():
        yield "retry: 2000\n\n"
        async for eid, ev in events.subscribe(str(run_id), last_event_id or "0"):
            if ev.get("type") == "ping":
                yield ": ping\n\n"
                continue
            yield f"id: {eid}\nevent: {ev['type']}\ndata: {json.dumps(ev, default=str)}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/artifacts/{artifact_id}")
async def download_artifact(artifact_id: uuid.UUID, db: AsyncSession = Depends(get_db), p: Principal = Depends(get_principal)) -> Response:
    a = await db.get(Artifact, artifact_id)
    if not a:
        raise not_found("artifact")
    safe = "".join(c for c in a.title if c.isalnum() or c in " ._-")[:150] or "artifact"
    return Response(a.content, media_type=a.mime, headers={"Content-Disposition": f'attachment; filename="{safe}"', "X-Content-Type-Options": "nosniff"})
