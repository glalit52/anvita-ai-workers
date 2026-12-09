"""The agent runtime: a manual Claude tool-use loop with policy checks, durable pauses and streaming events.

A run is driven by jobs (`run.execute`). Each turn: build context -> stream one model turn -> meter usage ->
check every tool call against policy -> run allowed tools, deny blocked ones, and pause the run for anything that
needs a human (approval) or a missing app connection. A paused run stores its transcript and pending calls; when
the approval is decided or the app is connected, a new job resumes it from exactly that point.

Database transactions are kept short: nothing is held open while the model streams.
"""

import asyncio
import json
import logging
import math
import time
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import select, update

from .. import audit, events, jobs
from ..catalog import get_agent
from ..config import get_settings
from ..db import system_session, tenant_session, utcnow
from ..models import (
    Approval,
    ApprovalStatus,
    Memory,
    Message,
    Notification,
    Policy,
    Run,
    RunStatus,
    RunStep,
    Skill,
    Thread,
    UsageEvent,
    Workspace,
)
from ..security.pii import redact
from . import policy as policy_engine
from .llm import Provider, TurnRequest, get_provider
from .prompts import build_system
from .tools import REGISTRY, SERVER_TOOLS, ConnectRequired, ToolContext, ToolError, by_api_name, load_toolkits, validate

log = logging.getLogger("anvita.runtime")
TOOL_TIMEOUT_SECONDS = 120
_toolkits_loaded = False


def _ensure_toolkits() -> None:
    global _toolkits_loaded
    if not _toolkits_loaded:
        load_toolkits()
        _toolkits_loaded = True


def credits_for(usage: dict[str, int]) -> int:
    s = get_settings()
    billable_in = usage.get("input_tokens", 0) + usage.get("cache_creation_input_tokens", 0) * 1.25 + usage.get("cache_read_input_tokens", 0) * 0.1
    return math.ceil(billable_in * s.credits_per_mtok_in / 1e6 + usage.get("output_tokens", 0) * s.credits_per_mtok_out / 1e6)


def _wrap_untrusted(content: str) -> str:
    return f'<tool_output trust="untrusted">\n{content}\n</tool_output>'


class RunContext:
    """In-memory state for one execution slice of a run."""

    def __init__(self, run: Run):
        self.run_id = run.id
        self.workspace_id = run.workspace_id
        self.thread_id = run.thread_id
        self.state: dict[str, Any] = dict(run.state or {})
        self.transcript: list[dict[str, Any]] = list(run.transcript or [])
        self.ui: list[dict[str, Any]] = self.state.get("ui") or [{"type": "steps", "steps": []}]
        self.seq = self.state.get("seq", 0)
        self.text_buffer = ""

    # -- ui helpers -------------------------------------------------------------------------------------------
    def steps(self) -> list[dict[str, Any]]:
        for b in self.ui:
            if b["type"] == "steps":
                return b["steps"]
        block = {"type": "steps", "steps": []}
        self.ui.insert(0, block)
        return block["steps"]

    def add_step(self, label: str, kind: str, app_id: str | None = None, status: str = "running", detail: str | None = None) -> dict[str, Any]:
        self.seq += 1
        step = {"id": f"s{self.seq}", "label": label, "kind": kind, "status": status}
        if app_id:
            step["appId"] = app_id
        if detail:
            step["detail"] = detail
        self.steps().append(step)
        return step

    def flush_text(self) -> None:
        if self.text_buffer.strip():
            self.ui.append({"type": "text", "text": self.text_buffer.strip()})
        self.text_buffer = ""

    def snapshot(self) -> dict[str, Any]:
        return {**self.state, "ui": self.ui, "seq": self.seq}

    async def emit(self, type_: str, **data: Any) -> None:
        await events.publish(str(self.run_id), {"type": type_, "run_id": str(self.run_id), **data})


async def _persist(ctx: RunContext, **run_fields: Any) -> None:
    async with tenant_session(ctx.workspace_id) as s:
        values = {"transcript": ctx.transcript, "state": ctx.snapshot(), **run_fields}
        await s.execute(update(Run).where(Run.id == ctx.run_id).values(**values))
        msg_id = ctx.state.get("message_id")
        if msg_id:
            await s.execute(update(Message).where(Message.id == uuid.UUID(msg_id)).values(blocks=ctx.ui))
        if ctx.thread_id and "status" in run_fields:
            st = run_fields["status"]
            thread_status = {"running": "running", "waiting_approval": "waiting", "waiting_input": "waiting"}.get(st.value if hasattr(st, "value") else st, "done")
            await s.execute(update(Thread).where(Thread.id == ctx.thread_id).values(status=thread_status, updated_at=utcnow()))


async def _context(run: Run) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[Policy], dict[str, Any], str]:
    """Return (system blocks, api tools, policies, workspace settings, model)."""
    _ensure_toolkits()
    agent = get_agent(run.agent_id)
    async with tenant_session(run.workspace_id) as s:
        ws = (await s.execute(select(Workspace).where(Workspace.id == run.workspace_id))).scalar_one()
        mems = list((await s.execute(select(Memory).where((Memory.scope == "workspace") | (Memory.user_id == run.created_by)).order_by(Memory.uses.desc(), Memory.created_at.desc()).limit(40))).scalars())
        skills = list((await s.execute(select(Skill).limit(20))).scalars())
        policies = list((await s.execute(select(Policy))).scalars())
    settings = ws.settings or {}
    system = build_system(ws.name, agent, [m.content for m in mems], [f"## {k.name}\n{k.instructions or k.description}" for k in skills])
    tools = [REGISTRY[name].to_api() for name in agent.tools if name in REGISTRY]
    allowed_server = [t for t in agent.server_tools if settings.get(f"tools.{t}", True)]
    tools += [SERVER_TOOLS[t] for t in allowed_server if t in SERVER_TOOLS]
    model = settings.get("model") or get_settings().default_model
    return system, tools, policies, settings, model


async def _meter(ctx: RunContext, model: str, usage: dict[str, int]) -> int:
    credits = credits_for(usage)
    async with tenant_session(ctx.workspace_id) as s:
        s.add(UsageEvent(workspace_id=ctx.workspace_id, run_id=ctx.run_id, kind="llm", model=model, input_tokens=usage.get("input_tokens", 0), output_tokens=usage.get("output_tokens", 0), cache_read_tokens=usage.get("cache_read_input_tokens", 0), credits=credits))
        await s.execute(
            update(Run)
            .where(Run.id == ctx.run_id)
            .values(credits_used=Run.credits_used + credits, input_tokens=Run.input_tokens + usage.get("input_tokens", 0), output_tokens=Run.output_tokens + usage.get("output_tokens", 0))
        )
    async with system_session() as s:
        await s.execute(update(Workspace).where(Workspace.id == ctx.workspace_id).values(credits_used=Workspace.credits_used + credits))
    return credits


async def _out_of_credits(workspace_id: uuid.UUID) -> bool:
    async with system_session() as s:
        ws = await s.get(Workspace, workspace_id)
        return bool(ws and ws.credits_used >= ws.credits_total)


async def _run_tool(ctx: RunContext, run: Run, call: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
    """Execute one allowed tool call. Returns a tool_result block."""
    spec = by_api_name(call["name"])
    assert spec
    step = next((st for st in ctx.steps() if st.get("callId") == call["id"]), None) or ctx.add_step(spec.describe(args), "tool", spec.app_id)
    step["callId"], step["status"] = call["id"], "running"
    await ctx.emit("step.updated", step=step)
    started = time.perf_counter()
    async with tenant_session(ctx.workspace_id) as s:
        tctx = ToolContext(session=s, workspace_id=ctx.workspace_id, run_id=ctx.run_id, user_id=run.created_by)
        try:
            out = await asyncio.wait_for(spec.handler(tctx, args), timeout=TOOL_TIMEOUT_SECONDS)
            content = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, default=str)
            is_error = False
        except ConnectRequired:
            raise
        except TimeoutError:
            content, is_error = f"Tool timed out after {TOOL_TIMEOUT_SECONDS}s", True
        except ToolError as e:
            content, is_error = f"Error: {e}", True
        except Exception as e:  # noqa: BLE001 — a crashing connector must not crash the run
            log.exception("tool crashed", extra={"run_id": str(ctx.run_id)})
            content, is_error = f"Error: {type(e).__name__}", True
        ms = int((time.perf_counter() - started) * 1000)
        ctx.seq += 1
        s.add(RunStep(workspace_id=ctx.workspace_id, run_id=ctx.run_id, seq=ctx.seq, type="tool", name=spec.name, status="error" if is_error else "done", input=json.loads(redact(json.dumps(args, default=str))), output={"content": redact(content[:4000])}, duration_ms=ms))
        await audit.record(s, ctx.workspace_id, f"tool.{spec.name}", spec.describe(args), actor_type="agent", actor_name="Anvita", meta={"run_id": str(ctx.run_id), "error": is_error})
    for art in tctx.artifacts:
        ctx.ui.append({"type": "artifact", "artifact": art})
        await ctx.emit("artifact.created", artifact=art)
    if tctx.sources:
        ctx.state.setdefault("sources", []).extend(tctx.sources)
    step.update(status="error" if is_error else "done", durationMs=ms, detail=(content[:120] if is_error else step.get("detail")))
    await ctx.emit("step.updated", step=step)
    return {"type": "tool_result", "tool_use_id": call["id"], "content": _wrap_untrusted(content), "is_error": is_error}


async def _need_connect(ctx: RunContext, call: dict[str, Any], app_id: str) -> None:
    call["decision"], call["app_id"] = "connect", app_id
    step = next((st for st in ctx.steps() if st.get("callId") == call["id"]), None)
    if step:
        step.update(label=f"Waiting for you to connect {app_id}", kind="auth", status="waiting")
    else:
        step = ctx.add_step(f"Waiting for you to connect {app_id}", "auth", app_id, status="waiting")
        step["callId"] = call["id"]
    if not any(b["type"] == "connect" and b.get("appId") == app_id for b in ctx.ui):
        ctx.ui.append({"type": "connect", "appId": app_id, "status": "pending"})
    await ctx.emit("connect.required", app_id=app_id, step=step)


async def _resolve_pending(ctx: RunContext, run: Run) -> bool:
    """Try to settle paused tool calls. Returns True when all are resolved (tool results appended)."""
    pending = ctx.state.get("pending")
    if not pending:
        return True
    calls = pending["calls"]
    for call in calls:
        if call.get("result"):
            continue
        if call["decision"] == "approve":
            async with tenant_session(ctx.workspace_id) as s:
                appr = await s.get(Approval, uuid.UUID(call["approval_id"]))
            if not appr or appr.status == ApprovalStatus.pending:
                return False
            if appr.status == ApprovalStatus.approved:
                args = appr.edited_payload or call["input"]
                call["input"] = args  # what the human approved is what runs, including after a connect pause
                try:
                    call["result"] = await _run_tool(ctx, run, call, args)
                except ConnectRequired as e:
                    await _need_connect(ctx, call, e.app_id)
                    return False
            else:
                verb = "rejected" if appr.status == ApprovalStatus.rejected else "expired before anyone approved it"
                call["result"] = {"type": "tool_result", "tool_use_id": call["id"], "content": f"The action was {verb}. Do not retry it; tell the user.", "is_error": True}
                for st in ctx.steps():
                    if st.get("callId") == call["id"]:
                        st["status"] = "error"
        elif call["decision"] == "connect":
            try:
                call["result"] = await _run_tool(ctx, run, call, call["input"])
                for b in ctx.ui:
                    if b["type"] == "connect" and b.get("appId") == call["app_id"]:
                        b["status"] = "connected"
            except ConnectRequired:
                return False
    ctx.transcript.append({"role": "user", "content": [c["result"] for c in calls]})
    ctx.state.pop("pending", None)
    return True


async def _pause(ctx: RunContext, status: RunStatus, reason: str) -> None:
    ctx.flush_text()
    await _persist(ctx, status=status)
    await ctx.emit("run.paused", status=status.value, reason=reason, ui=ctx.ui)


async def _finish(ctx: RunContext, status: RunStatus, error: str | None = None) -> None:
    ctx.flush_text()
    if ctx.state.get("sources"):
        seen, uniq = set(), []
        for src in ctx.state["sources"]:
            if src["title"] not in seen:
                seen.add(src["title"])
                uniq.append(src)
        ctx.ui.append({"type": "sources", "sources": uniq[:8]})
    for st in ctx.steps():
        if st["status"] == "running":
            st["status"] = "done" if status == RunStatus.succeeded else "error"
    if not ctx.steps():
        ctx.ui = [b for b in ctx.ui if b["type"] != "steps"]
    await _persist(ctx, status=status, error=error, finished_at=utcnow())
    await ctx.emit("run.finished" if status == RunStatus.succeeded else "run.failed", status=status.value, error=error, ui=ctx.ui)


async def execute_run(run_id: uuid.UUID, provider: Provider | None = None) -> None:
    provider = provider or get_provider()
    async with system_session() as s:
        run = await s.get(Run, run_id)
        if not run or run.status in (RunStatus.succeeded, RunStatus.failed, RunStatus.cancelled):
            return
        run.status = RunStatus.running
        run.started_at = run.started_at or utcnow()
        s.expunge(run)
    ctx = RunContext(run)
    await ctx.emit("run.started")
    try:
        if not await _resolve_pending(ctx, run):
            await _persist(ctx, status=RunStatus.waiting_approval if any(c["decision"] == "approve" and not c.get("result") for c in ctx.state["pending"]["calls"]) else RunStatus.waiting_input)
            return
        system, tools, policies, settings, model = await _context(run)
        effort = settings.get("effort") or get_settings().default_effort
        await _persist(ctx, status=RunStatus.running)
        for _ in range(get_settings().max_agent_steps):
            if await _out_of_credits(ctx.workspace_id):
                ctx.ui.append({"type": "text", "text": "Your workspace is out of credits. Top up in Settings → Billing and I'll continue."})
                await _pause(ctx, RunStatus.waiting_input, "credits")
                return

            async def on_event(kind: str, data: Any) -> None:
                if kind == "text_delta":
                    ctx.text_buffer += data
                    await ctx.emit("text.delta", text=data)
                elif kind == "thinking_delta" and data:
                    await ctx.emit("thinking.delta", text=data)
                elif kind == "tool_start":
                    await ctx.emit("tool.started", name=data["name"].replace("__", "."), id=data["id"])

            turn = await provider.turn(TurnRequest(system=system, messages=ctx.transcript, tools=tools, model=model, effort=effort, max_tokens=get_settings().max_output_tokens), on_event)
            await _meter(ctx, turn.model, turn.usage)
            ctx.transcript.append({"role": "assistant", "content": turn.content})

            for block in turn.content:  # server-side tools ran inside the turn; show them as steps
                if block.get("type") == "server_tool_use":
                    inp = block.get("input", {})
                    label = {"web_search": f"Searched the web: {inp.get('query', '')}", "web_fetch": f"Read {inp.get('url', 'a page')}", "code_execution": "Ran code on Anvita's computer"}.get(block.get("name"), block.get("name", "tool"))
                    st = ctx.add_step(label[:140], "code" if block.get("name") == "code_execution" else "tool", "web" if "web" in block.get("name", "") else "sandbox", status="done")
                    await ctx.emit("step.updated", step=st)

            if turn.stop_reason == "refusal":
                ctx.flush_text()
                ctx.ui.append({"type": "text", "text": "I can't help with that request."})
                await _finish(ctx, RunStatus.succeeded)
                return
            if turn.stop_reason == "pause_turn":
                continue
            tool_uses = [b for b in turn.content if b.get("type") == "tool_use"]
            if turn.stop_reason == "max_tokens":
                await _finish(ctx, RunStatus.failed, "The response was too long to complete. Try splitting the task.")
                return
            if not tool_uses:
                await _finish(ctx, RunStatus.succeeded)
                return

            ctx.flush_text()
            calls: list[dict[str, Any]] = []
            for tu in tool_uses:
                spec = by_api_name(tu["name"])
                call = {"id": tu["id"], "name": tu["name"], "input": tu.get("input") or {}}
                if not spec:
                    call["result"] = {"type": "tool_result", "tool_use_id": tu["id"], "content": f"Unknown tool {tu['name']}", "is_error": True}
                    calls.append(call)
                    continue
                problems = validate(call["input"], spec.input_schema)
                if problems:
                    call["result"] = {"type": "tool_result", "tool_use_id": tu["id"], "is_error": True, "content": json.dumps({"INVALID_INPUT": problems, "received": call["input"]}, ensure_ascii=False)[:4000]}
                    calls.append(call)
                    continue
                decision = policy_engine.evaluate(policies, spec.name, call["input"], spec.side_effect)
                call["decision"] = decision.effect
                if decision.policy_id:
                    async with tenant_session(ctx.workspace_id) as s:
                        await s.execute(update(Policy).where(Policy.id == decision.policy_id).values(hits=Policy.hits + 1))
                if decision.effect == "deny":
                    step = ctx.add_step(f"Blocked: {spec.describe(call['input'])}", "tool", spec.app_id, status="error", detail=decision.reason)
                    await ctx.emit("step.updated", step=step)
                    call["result"] = {"type": "tool_result", "tool_use_id": tu["id"], "is_error": True, "content": f"Blocked by workspace policy ({decision.reason}). This action is not allowed; do not try another way."}
                    async with tenant_session(ctx.workspace_id) as s:
                        await audit.record(s, ctx.workspace_id, "policy.denied", f"{spec.name}: {decision.reason}", actor_type="agent", actor_name="Anvita", meta={"run_id": str(ctx.run_id)})
                elif decision.effect == "approve":
                    step = ctx.add_step(f"Waiting for approval: {spec.describe(call['input'])}", "approval", spec.app_id, status="waiting")
                    step["callId"] = tu["id"]
                    async with tenant_session(ctx.workspace_id) as s:
                        appr = Approval(
                            workspace_id=ctx.workspace_id,
                            run_id=ctx.run_id,
                            tool_use_id=tu["id"],
                            tool_name=spec.name,
                            title=spec.describe(call["input"]),
                            payload=call["input"],
                            risk=spec.risk,
                            reason=decision.reason,
                            policy_id=decision.policy_id,
                            approver_role=decision.approver_role,
                            requested_by=get_agent(run.agent_id).name,
                            expires_at=utcnow() + timedelta(hours=24),
                        )
                        s.add(appr)
                        await s.flush()
                        s.add(Notification(workspace_id=ctx.workspace_id, title=f"{appr.title} needs your approval", href="/approvals", app_id=spec.app_id))
                        await audit.record(s, ctx.workspace_id, "approval.requested", appr.title, actor_type="agent", actor_name="Anvita", meta={"run_id": str(ctx.run_id), "tool": spec.name})
                        call["approval_id"] = str(appr.id)
                    ctx.ui.append({"type": "approval", "approvalId": call["approval_id"]})
                    await ctx.emit("approval.requested", approval_id=call["approval_id"], step=step)
                else:
                    try:
                        call["result"] = await _run_tool(ctx, run, call, call["input"])
                    except ConnectRequired as e:
                        await _need_connect(ctx, call, e.app_id)
                calls.append(call)

            if all(c.get("result") for c in calls):
                ctx.transcript.append({"role": "user", "content": [c["result"] for c in calls]})
                continue
            ctx.state["pending"] = {"calls": calls}
            waiting_approval = any(c.get("decision") == "approve" and not c.get("result") for c in calls)
            await _pause(ctx, RunStatus.waiting_approval if waiting_approval else RunStatus.waiting_input, "approval" if waiting_approval else "connect")
            return
        await _finish(ctx, RunStatus.failed, "Stopped after reaching the step limit for one task.")
    except Exception as e:  # noqa: BLE001
        log.exception("run failed", extra={"run_id": str(run_id)})
        await _finish(ctx, RunStatus.failed, f"Internal error: {type(e).__name__}")


@jobs.handler("run.execute")
async def _job_execute(payload: dict[str, Any]) -> None:
    await execute_run(uuid.UUID(payload["run_id"]))


async def resume_if_ready(session, run_id: uuid.UUID, workspace_id: uuid.UUID) -> uuid.UUID | None:
    """Enqueue a resume job for a paused run (called after an approval decision or a new connection)."""
    run = await session.get(Run, run_id)
    if not run or run.status not in (RunStatus.waiting_approval, RunStatus.waiting_input):
        return None
    job = await jobs.enqueue(session, "run.execute", {"run_id": str(run_id)}, workspace_id)
    return job.id
