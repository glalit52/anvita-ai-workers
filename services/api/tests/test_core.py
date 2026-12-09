import uuid

from sqlalchemy import select, text

from anvita import db
from anvita.agents.policy import evaluate, matches
from anvita.models import AuditEvent, Policy, Role
from anvita.security.crypto import decrypt_json, encrypt_json
from anvita.security.pii import redact

from .conftest import PASSWORD, make_account


async def test_signup_me_and_defaults(client, owner):
    r = await owner.get("/v1/auth/me")
    body = r.json()
    assert body["memberships"][0]["role"] == "owner"
    ws = (await owner.get("/v1/workspace")).json()
    assert ws["region"] == "in-mumbai" and ws["credits_total"] == 2000
    assert r.headers["x-content-type-options"] == "nosniff" and "x-request-id" in r.headers


async def test_signup_validation(client, owner):
    weak = await client.post("/v1/auth/signup", json={"name": "a", "email": "x@y.in", "password": "short", "workspace_name": "w"})
    assert weak.status_code == 400 and weak.json()["error"]["code"] == "weak_password"
    dup = await client.post("/v1/auth/signup", json={"name": "a", "email": owner.email, "password": PASSWORD, "workspace_name": "w"})
    assert dup.status_code == 409


async def test_login_lockout_and_no_enumeration(client, owner):
    unknown = await client.post("/v1/auth/login", json={"email": "nobody@nowhere.in", "password": "x"})
    wrong = await client.post("/v1/auth/login", json={"email": owner.email, "password": "wrong"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json()["error"]["message"] == wrong.json()["error"]["message"]
    for _ in range(4):
        await client.post("/v1/auth/login", json={"email": owner.email, "password": "wrong"})
    locked = await client.post("/v1/auth/login", json={"email": owner.email, "password": PASSWORD})
    assert locked.status_code == 423


async def test_refresh_rotation_and_logout(client, owner):
    r1 = await client.post("/v1/auth/refresh", json={"refresh_token": owner.tokens["refresh_token"]})
    assert r1.status_code == 200
    reuse = await client.post("/v1/auth/refresh", json={"refresh_token": owner.tokens["refresh_token"]})
    assert reuse.status_code == 401
    owner.tokens = r1.json()
    assert (await owner.post("/v1/auth/logout")).status_code == 204
    assert (await owner.get("/v1/auth/me")).status_code == 401


async def test_rbac_invite_and_api_keys(client, owner):
    inv = await owner.post("/v1/members", json={"name": "Aman Gupta", "email": f"aman-{uuid.uuid4().hex[:6]}@kesarfoods.in", "role": "member"})
    assert inv.status_code == 201
    acc = await client.post("/v1/auth/accept-invite", json={"token": inv.json()["invite_token"], "password": PASSWORD})
    assert acc.status_code == 200
    member_headers = {"Authorization": f"Bearer {acc.json()['access_token']}", "X-Workspace-Id": owner.workspace_id}
    denied = await client.post("/v1/api-keys", headers=member_headers, json={"name": "x"})
    assert denied.status_code == 403

    created = await owner.post("/v1/api-keys", json={"name": "ERP", "role": "builder"})
    assert created.status_code == 201
    secret = created.json()["secret"]
    via_key = await client.get("/v1/workspace", headers={"Authorization": f"Bearer {secret}"})
    assert via_key.status_code == 200 and via_key.json()["id"] == owner.workspace_id
    await owner.delete(f"/v1/api-keys/{created.json()['id']}")
    assert (await client.get("/v1/workspace", headers={"Authorization": f"Bearer {secret}"})).status_code == 401


async def test_last_owner_protected(client, owner):
    members = (await owner.get("/v1/members")).json()
    me = members[0]
    r = await owner.patch(f"/v1/members/{me['id']}", json={"role": "admin"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "last_owner"


async def test_tenant_isolation_rls(client):
    a = await make_account(client, workspace="A Corp")
    b = await make_account(client, workspace="B Corp")
    # B's token cannot select A's workspace
    cross = await client.get("/v1/workspace", headers={**b.headers, "X-Workspace-Id": a.workspace_id})
    assert cross.status_code == 403
    # Database-level: a session scoped to A sees no rows of B even without a WHERE clause
    async with db.tenant_session(uuid.UUID(a.workspace_id)) as s:
        ws_ids = {str(w) for w in (await s.execute(select(AuditEvent.workspace_id))).scalars()}
        policies = {str(w) for w in (await s.execute(select(Policy.workspace_id))).scalars()}
    assert ws_ids == {a.workspace_id} and policies == {a.workspace_id}
    # Writing a row for another tenant is rejected by the RLS check
    async with db.sessionmaker()() as s:
        async with s.begin():
            await db.set_tenant(s, uuid.UUID(a.workspace_id))
            try:
                s.add(Policy(workspace_id=uuid.UUID(b.workspace_id), name="evil", tool_pattern="*", effect="allow"))
                await s.flush()
                raise AssertionError("cross-tenant insert should fail")
            except Exception as e:  # noqa: BLE001
                assert "row-level security" in str(e)


async def test_audit_chain_detects_tampering(client, owner):
    await owner.post("/v1/api-keys", json={"name": "k1"})
    ok = (await owner.get("/v1/audit/verify")).json()
    assert ok == {"valid": True, "first_broken_id": None}
    events = (await owner.get("/v1/audit")).json()["items"]
    assert {e["action"] for e in events} >= {"workspace.created", "api_key.created"}
    async with db.sessionmaker()() as s:
        async with s.begin():
            await db.set_tenant(s, uuid.UUID(owner.workspace_id))
            try:
                await s.execute(text("update audit_events set target='x' where workspace_id = :w"), {"w": owner.workspace_id})
                raise AssertionError("audit update should be blocked")
            except Exception as e:  # noqa: BLE001
                assert "append-only" in str(e)
    async with db.sessionmaker()() as s:
        async with s.begin():
            await db.set_tenant(s, uuid.UUID(owner.workspace_id))
            await s.execute(text("select set_config('app.allow_audit_purge','on',true)"))
            await s.execute(text("update audit_events set target='tampered' where id = (select min(id) from audit_events where workspace_id = :w)"), {"w": owner.workspace_id})
    bad = (await owner.get("/v1/audit/verify")).json()
    assert bad["valid"] is False


def test_crypto_binds_workspace():
    w1, w2 = uuid.uuid4(), uuid.uuid4()
    blob = encrypt_json({"token": "xoxb-123"}, w1)
    assert decrypt_json(blob, w1) == {"token": "xoxb-123"}
    try:
        decrypt_json(blob, w2)
        raise AssertionError("decrypt with another workspace must fail")
    except Exception as e:  # noqa: BLE001
        assert type(e).__name__ == "InvalidTag"


def test_pii_redaction():
    text_ = "Mail priya@kesarfoods.in, PAN ABCDE1234F, GSTIN 27AABCS1429B1Z5, card 4111 1111 1111 1111, call 98200 11223"
    out = redact(text_)
    for secret in ("priya@", "ABCDE1234F", "27AABCS1429B1Z5", "4111 1111", "98200"):
        assert secret not in out
    assert "[PAN]" in out and "[GSTIN]" in out and "[CARD]" in out
    # Valid Aadhaar (Verhoeff) is redacted; a random 12-digit order number is left alone
    assert redact("Aadhaar 2341 2341 2346") == "Aadhaar [AADHAAR]"
    assert redact("Order 5555 1234 0001") == "Order 5555 1234 0001"


def test_policy_engine():
    p_refund = Policy(id=uuid.uuid4(), name="refund", priority=10, tool_pattern="payments.*", condition={"field": "amount", "op": "gt", "value": 5000}, effect="approve", approver_role=Role.admin, enabled=True)
    p_del = Policy(id=uuid.uuid4(), name="nodelete", priority=1, tool_pattern="*.delete*", condition={}, effect="deny", approver_role=Role.admin, enabled=True)
    assert evaluate([p_refund, p_del], "payments.refund", {"amount": 6499}, "external").effect == "approve"
    assert evaluate([p_refund, p_del], "payments.refund", {"amount": 100}, "external").effect == "approve"  # falls to default external
    assert evaluate([p_refund, p_del], "crm.delete_contact", {}, "none").effect == "deny"
    assert evaluate([p_refund], "kb.search", {}, "none").effect == "allow"
    assert matches({"field": "to", "op": "domain_not_in", "value": ["kesarfoods.in"]}, {"to": ["a@kesarfoods.in", "x@gmail.com"]})
    assert not matches({"field": "to", "op": "domain_not_in", "value": ["kesarfoods.in"]}, {"to": ["a@kesarfoods.in"]})
