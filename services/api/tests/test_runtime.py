import uuid

from anvita import jobs
from anvita.agents.tools import REGISTRY

from .conftest import PASSWORD, make_account


async def ask(acct, text, agent_id=None):
    t = (await acct.post("/v1/threads", json={"agent_id": agent_id} if agent_id else {})).json()
    r = await acct.post(f"/v1/threads/{t['id']}/messages", json={"text": text})
    assert r.status_code == 202, r.text
    await jobs.drain_inline()
    return t["id"], r.json()["id"]


async def run(acct, run_id):
    return (await acct.get(f"/v1/runs/{run_id}")).json()


async def blocks(acct, thread_id):
    detail = (await acct.get(f"/v1/threads/{thread_id}")).json()
    return detail["messages"][-1]["blocks"]


async def test_simple_answer(owner):
    tid, rid = await ask(owner, "Hello, what can you do?")
    r = await run(owner, rid)
    assert r["status"] == "succeeded" and r["credits_used"] > 0
    assert any(b["type"] == "text" and "answer" in b["text"] for b in await blocks(owner, tid))
    ws = (await owner.get("/v1/workspace")).json()
    assert ws["credits_used"] == r["credits_used"]


async def test_follow_up_keeps_context(owner):
    tid, rid = await ask(owner, "First question")
    r2 = await owner.post(f"/v1/threads/{tid}/messages", json={"text": "Second question"})
    await jobs.drain_inline()
    assert (await run(owner, r2.json()["id"]))["status"] == "succeeded"
    detail = (await owner.get(f"/v1/threads/{tid}")).json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]


async def test_external_email_needs_approval_then_connection(owner, monkeypatch):
    sent = []

    async def fake_send(ctx, args):
        await ctx.credentials("smtp")
        sent.append(args)
        return "Email sent."

    monkeypatch.setattr(REGISTRY["email.send"], "handler", fake_send)
    tid, rid = await ask(owner, "Email the summary to partner@othercorp.com")
    assert (await run(owner, rid))["status"] == "waiting_approval"
    pending = (await owner.get("/v1/approvals", params={"status": "pending"})).json()
    appr = next(a for a in pending if a["run_id"] == rid)
    assert appr["tool_name"] == "email.send" and appr["payload"]["to"] == ["partner@othercorp.com"]
    assert any(b["type"] == "approval" for b in await blocks(owner, tid))

    edited = {**appr["payload"], "subject": "Edited subject"}
    d = await owner.post(f"/v1/approvals/{appr['id']}/decision", json={"decision": "approved", "edited_payload": edited})
    assert d.status_code == 200, d.text
    await jobs.drain_inline()
    # No SMTP connection yet: the run pauses for the user to connect one
    assert (await run(owner, rid))["status"] == "waiting_input"
    assert any(b["type"] == "connect" and b["appId"] == "smtp" for b in await blocks(owner, tid))

    c = await owner.post("/v1/connections", json={"app_id": "smtp", "credentials": {"host": "smtp.example.com", "username": "u", "password": "p"}})
    assert c.status_code == 201 and c.json()["has_credentials"]
    await jobs.drain_inline()
    assert (await run(owner, rid))["status"] == "succeeded"
    assert sent and sent[0]["subject"] == "Edited subject"
    # Credentials are never returned by the API
    assert "password" not in str((await owner.get("/v1/connections")).json())


async def test_rejected_refund(owner):
    tid, rid = await ask(owner, "Please refund 6499 for order KF-20931")
    appr = next(a for a in (await owner.get("/v1/approvals")).json() if a["run_id"] == rid)
    assert appr["risk"] == "high"
    await owner.post(f"/v1/approvals/{appr['id']}/decision", json={"decision": "rejected", "note": "Not eligible"})
    await jobs.drain_inline()
    assert (await run(owner, rid))["status"] == "succeeded"
    steps = next(b for b in await blocks(owner, tid) if b["type"] == "steps")["steps"]
    assert any(s["status"] == "error" for s in steps)
    again = await owner.post(f"/v1/approvals/{appr['id']}/decision", json={"decision": "approved"})
    assert again.status_code == 409


async def test_policy_denies_delete(owner):
    tid, rid = await ask(owner, "Delete the contact record 123")
    assert (await run(owner, rid))["status"] == "succeeded"
    steps = next(b for b in await blocks(owner, tid) if b["type"] == "steps")["steps"]
    assert steps[0]["label"].startswith("Blocked") and steps[0]["status"] == "error"
    audit = (await owner.get("/v1/audit", params={"action": "policy.denied"})).json()["items"]
    assert audit


async def test_artifact_download(owner):
    tid, rid = await ask(owner, "Make a CSV report of our top items")
    art = next(b for b in await blocks(owner, tid) if b["type"] == "artifact")["artifact"]
    dl = await owner.get(f"/v1/artifacts/{art['id']}")
    assert dl.status_code == 200 and dl.headers["content-type"].startswith("text/csv") and b"item,value" in dl.content


async def test_memory_and_calc_tools(owner):
    await ask(owner, "Remember that our fiscal year starts in April")
    tid, rid = await ask(owner, "Calculate 156203 * 0.18")
    text = " ".join(b.get("text", "") for b in await blocks(owner, tid))
    assert "28116.54" in text


async def test_member_cannot_approve_admin_request(client, owner):
    inv = await owner.post("/v1/members", json={"name": "M", "email": f"m-{uuid.uuid4().hex[:6]}@kesarfoods.in", "role": "member"})
    acc = await client.post("/v1/auth/accept-invite", json={"token": inv.json()["invite_token"], "password": PASSWORD})
    member = {"Authorization": f"Bearer {acc.json()['access_token']}", "X-Workspace-Id": owner.workspace_id}
    tid, rid = await ask(owner, "Refund 8000 to the customer")
    appr = next(a for a in (await owner.get("/v1/approvals")).json() if a["run_id"] == rid)
    r = await client.post(f"/v1/approvals/{appr['id']}/decision", headers=member, json={"decision": "approved"})
    assert r.status_code == 403


async def test_out_of_credits_pauses(client):
    acct = await make_account(client, workspace="Broke Co")
    from sqlalchemy import update

    from anvita.db import system_session
    from anvita.models import Workspace

    async with system_session() as s:
        await s.execute(update(Workspace).where(Workspace.id == uuid.UUID(acct.workspace_id)).values(credits_used=2000))
    tid, rid = await ask(acct, "Hello")
    assert (await run(acct, rid))["status"] == "waiting_input"
    assert any("out of credits" in b.get("text", "") for b in await blocks(acct, tid))


async def test_event_stream_replays(owner):
    tid, rid = await ask(owner, "Hello there")
    events = []
    async with owner.client.stream("GET", f"/v1/runs/{rid}/events", headers=owner.headers) as resp:
        assert resp.status_code == 200
        async for line in resp.aiter_lines():
            if line.startswith("event: "):
                events.append(line[7:])
                if line[7:] in ("run.finished", "run.failed"):
                    break
    assert events[0] == "run.started" and "text.delta" in events and events[-1] == "run.finished"


async def test_cross_tenant_run_access(client, owner):
    other = await make_account(client, workspace="Other")
    tid, rid = await ask(owner, "Hello")
    assert (await other.get(f"/v1/runs/{rid}")).status_code == 404
    assert (await other.get(f"/v1/threads/{tid}")).status_code == 404
