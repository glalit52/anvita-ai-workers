"""Durable background jobs on Postgres.

`enqueue` writes a job row in the caller's transaction (so a job is never lost or run for a rolled-back
change). The worker process claims jobs with SELECT ... FOR UPDATE SKIP LOCKED and retries with backoff.
In development/tests (`inline_jobs`), jobs also run in-process right after the request commits.
"""

import asyncio
import logging
import os
import socket
import traceback
import uuid
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .db import system_session, utcnow
from .models import Job

log = logging.getLogger("anvita.jobs")
Handler = Callable[[dict[str, Any]], Awaitable[None]]
HANDLERS: dict[str, Handler] = {}
WORKER_ID = f"{socket.gethostname()}:{os.getpid()}"
_inline_tasks: set[asyncio.Task] = set()


def handler(kind: str) -> Callable[[Handler], Handler]:
    def deco(fn: Handler) -> Handler:
        HANDLERS[kind] = fn
        return fn

    return deco


async def enqueue(session: AsyncSession, kind: str, payload: dict[str, Any], workspace_id: uuid.UUID | None = None, *, delay_seconds: float = 0) -> Job:
    job = Job(kind=kind, payload=payload, workspace_id=workspace_id, run_at=utcnow() + timedelta(seconds=delay_seconds))
    session.add(job)
    await session.flush()
    return job


def kick_inline(job_id: uuid.UUID) -> None:
    """Run a job in-process (dev/test). Call after the enqueuing transaction commits."""
    from .config import get_settings

    if not get_settings().inline_jobs:
        return
    task = asyncio.get_running_loop().create_task(run_job(job_id))
    _inline_tasks.add(task)
    task.add_done_callback(_inline_tasks.discard)


async def drain_inline(timeout: float = 30) -> None:
    """Wait for in-process jobs (tests)."""
    deadline = asyncio.get_running_loop().time() + timeout
    while _inline_tasks and asyncio.get_running_loop().time() < deadline:
        await asyncio.wait(list(_inline_tasks), timeout=deadline - asyncio.get_running_loop().time())


async def claim(limit: int = 1) -> list[Job]:
    async with system_session() as s:
        rows = list(
            (
                await s.execute(
                    select(Job).where(Job.status == "ready", Job.run_at <= utcnow()).order_by(Job.run_at).limit(limit).with_for_update(skip_locked=True)
                )
            ).scalars()
        )
        for j in rows:
            j.status, j.locked_by, j.locked_at, j.attempts = "running", WORKER_ID, utcnow(), j.attempts + 1
        return rows


async def run_job(job_id: uuid.UUID) -> None:
    async with system_session() as s:
        job = (await s.execute(select(Job).where(Job.id == job_id).with_for_update(skip_locked=True))).scalar_one_or_none()
        if not job or job.status not in ("ready", "running"):
            return
        if job.status == "ready":
            job.status, job.locked_by, job.locked_at, job.attempts = "running", WORKER_ID, utcnow(), job.attempts + 1
        kind, payload, attempts, max_attempts = job.kind, dict(job.payload), job.attempts, job.max_attempts
    fn = HANDLERS.get(kind)
    try:
        if not fn:
            raise RuntimeError(f"no handler for job kind {kind}")
        await fn(payload)
        status, err, retry_at = "done", None, None
    except Exception as e:  # noqa: BLE001
        log.exception("job failed", extra={"run_id": payload.get("run_id")})
        err = "".join(traceback.format_exception_only(e)).strip()[:2000]
        retry = attempts < max_attempts
        status, retry_at = ("ready" if retry else "failed"), utcnow() + timedelta(seconds=min(300, 2**attempts * 5))
    async with system_session() as s:
        values: dict[str, Any] = {"status": status, "last_error": err, "locked_by": None}
        if retry_at and status == "ready":
            values["run_at"] = retry_at
        await s.execute(update(Job).where(Job.id == job_id).values(**values))


async def work_forever(poll_seconds: float = 1.0, concurrency: int = 8) -> None:
    sem = asyncio.Semaphore(concurrency)

    async def one(job: Job) -> None:
        async with sem:
            await run_job(job.id)

    while True:
        jobs = await claim(limit=concurrency)
        if not jobs:
            await asyncio.sleep(poll_seconds)
            continue
        await asyncio.gather(*(one(j) for j in jobs))
