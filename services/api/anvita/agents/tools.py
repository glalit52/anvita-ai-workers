"""Tool registry and built-in tools.

Every tool declares its side effect (none / write / external / destructive), which the policy engine uses when
no explicit rule matches. Tool inputs are validated against the declared schema before anything runs (inputs
stream eagerly, so the API does not validate them for us). Tool outputs are untrusted data: the runtime wraps
them before they reach the model.
"""

import ast
import asyncio
import csv
import io
import json
import operator
import smtplib
import ssl
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from email.message import EmailMessage
from typing import Any

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Artifact, Chunk, Connection, Document, Memory
from ..security.crypto import decrypt_json


class ToolError(Exception):
    """A tool failed in a way the model should see and can react to."""


class ConnectRequired(Exception):
    def __init__(self, app_id: str):
        super().__init__(app_id)
        self.app_id = app_id


@dataclass
class ToolContext:
    session: AsyncSession
    workspace_id: uuid.UUID
    run_id: uuid.UUID
    user_id: uuid.UUID | None
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)

    async def credentials(self, app_id: str) -> dict[str, Any]:
        q = select(Connection).where(Connection.app_id == app_id, Connection.status == "healthy")
        conns = list((await self.session.execute(q)).scalars())
        # Prefer the caller's own connection, then a workspace/shared one.
        conns.sort(key=lambda c: 0 if c.owner_user_id == self.user_id else 1)
        for c in conns:
            if c.scope == "user" and c.owner_user_id != self.user_id:
                continue
            return decrypt_json(c.secret, self.workspace_id) if c.secret else {}
        raise ConnectRequired(app_id)


Handler = Callable[[ToolContext, dict[str, Any]], Awaitable[str | dict[str, Any]]]


@dataclass
class ToolSpec:
    name: str  # dotted internal name, e.g. "email.send" (policies match on this)
    description: str
    input_schema: dict[str, Any]
    handler: Handler
    side_effect: str = "none"
    app_id: str = "sandbox"
    title: Callable[[dict[str, Any]], str] | None = None
    risk: str = "low"

    @property
    def api_name(self) -> str:
        return self.name.replace(".", "__")

    def to_api(self) -> dict[str, Any]:
        return {"name": self.api_name, "description": self.description, "input_schema": self.input_schema, "eager_input_streaming": True}

    def describe(self, args: dict[str, Any]) -> str:
        return self.title(args) if self.title else f"{self.name}"


REGISTRY: dict[str, ToolSpec] = {}


def register(spec: ToolSpec) -> ToolSpec:
    REGISTRY[spec.name] = spec
    return spec


def by_api_name(api_name: str) -> ToolSpec | None:
    return REGISTRY.get(api_name.replace("__", "."))


def schema(properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


# ------------------------------------------------------------------------------------------------- validation

_TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "number": (int, float),
    "integer": (int,),
    "boolean": (bool,),
    "array": (list,),
    "object": (dict,),
}


def validate(value: Any, sch: dict[str, Any], path: str = "input") -> list[str]:
    """Validate the JSON-schema subset our tools use. Returns a list of problems."""
    errors: list[str] = []
    t = sch.get("type")
    if t:
        allowed = _TYPES[t]
        ok = isinstance(value, allowed) and not (t in ("number", "integer") and isinstance(value, bool))
        if not ok:
            return [f"{path} must be {t}"]
    if "enum" in sch and value not in sch["enum"]:
        errors.append(f"{path} must be one of {sch['enum']}")
    if t == "string":
        if "maxLength" in sch and len(value) > sch["maxLength"]:
            errors.append(f"{path} is too long")
    if t in ("number", "integer"):
        if "minimum" in sch and value < sch["minimum"]:
            errors.append(f"{path} must be ≥ {sch['minimum']}")
        if "maximum" in sch and value > sch["maximum"]:
            errors.append(f"{path} must be ≤ {sch['maximum']}")
    if t == "array" and "items" in sch:
        if "maxItems" in sch and len(value) > sch["maxItems"]:
            errors.append(f"{path} has too many items")
        for i, item in enumerate(value):
            errors += validate(item, sch["items"], f"{path}[{i}]")
    if t == "object":
        props = sch.get("properties", {})
        for req in sch.get("required", []):
            if req not in value:
                errors.append(f"{path}.{req} is required")
        if sch.get("additionalProperties") is False:
            errors += [f"{path}.{k} is not allowed" for k in value if k not in props]
        for k, v in value.items():
            if k in props:
                errors += validate(v, props[k], f"{path}.{k}")
    return errors


# ------------------------------------------------------------------------------------------------- built-in tools


async def _kb_search(ctx: ToolContext, args: dict[str, Any]) -> dict[str, Any]:
    q = args["query"]
    limit = min(int(args.get("limit", 6)), 12)
    tsq = func.websearch_to_tsquery("simple", q)
    stmt = (
        select(Chunk.content, Document.title, Document.source, func.ts_rank_cd(Chunk.tsv, tsq).label("rank"))
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.tsv.op("@@")(tsq))
        .order_by(text("rank DESC"))
        .limit(limit)
    )
    if args.get("knowledge_base_id"):
        stmt = stmt.where(Chunk.kb_id == uuid.UUID(args["knowledge_base_id"]))
    rows = (await ctx.session.execute(stmt)).all()
    results = [{"n": i + 1, "title": r.title, "source": r.source, "excerpt": r.content[:1200]} for i, r in enumerate(rows)]
    for r in results:
        ctx.sources.append({"title": r["title"], "appId": "gdrive" if "drive" in r["source"] else "web"})
    return {"results": results, "note": "Cite sources as [n]. If nothing relevant was found, say so instead of guessing."}


register(
    ToolSpec(
        "kb.search",
        "Search the workspace knowledge bases (policies, SOPs, help articles, uploaded documents). Returns numbered excerpts to cite.",
        schema({"query": {"type": "string", "maxLength": 500}, "knowledge_base_id": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 12}}, ["query"]),
        _kb_search,
        app_id="gdrive",
    )
)


async def _memory_save(ctx: ToolContext, args: dict[str, Any]) -> str:
    scope = args.get("scope", "workspace")
    ctx.session.add(
        Memory(workspace_id=ctx.workspace_id, scope=scope, user_id=ctx.user_id if scope == "user" else None, type=args.get("type", "fact"), content=args["content"][:2000], source=f"Run {ctx.run_id}")
    )
    return "Saved to memory."


register(
    ToolSpec(
        "memory.save",
        "Remember a durable fact, preference or process about this team for future tasks. Use only for information the user clearly wants remembered.",
        schema(
            {
                "content": {"type": "string", "maxLength": 2000},
                "scope": {"type": "string", "enum": ["workspace", "user"]},
                "type": {"type": "string", "enum": ["fact", "preference", "glossary", "person", "process"]},
            },
            ["content"],
        ),
        _memory_save,
        side_effect="write",
    )
)

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _safe_eval(node.left), _safe_eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ToolError("exponent too large")
        return _OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_safe_eval(node.operand))
    raise ToolError("only arithmetic is supported")


async def _calc(ctx: ToolContext, args: dict[str, Any]) -> str:
    try:
        value = _safe_eval(ast.parse(args["expression"], mode="eval"))
    except (SyntaxError, ZeroDivisionError) as e:
        raise ToolError(f"cannot evaluate: {e}") from e
    return json.dumps({"expression": args["expression"], "result": round(value, 6)})


register(ToolSpec("calc.evaluate", "Exact arithmetic for money, tax and percentages (e.g. '156203 * 0.18').", schema({"expression": {"type": "string", "maxLength": 300}}, ["expression"]), _calc))

_MIME = {"csv": "text/csv", "markdown": "text/markdown", "html": "text/html", "json": "application/json", "text": "text/plain"}
MAX_ARTIFACT = 10 * 1024 * 1024


async def _artifact_create(ctx: ToolContext, args: dict[str, Any]) -> str:
    fmt = args.get("format", "markdown")
    content = args["content"]
    if fmt == "csv":
        try:
            rows = list(csv.reader(io.StringIO(content)))
        except csv.Error as e:
            raise ToolError(f"invalid CSV: {e}") from e
        subtitle = f"{max(0, len(rows) - 1)} rows"
    else:
        subtitle = f"{len(content.splitlines())} lines"
    data = content.encode()
    if len(data) > MAX_ARTIFACT:
        raise ToolError("artifact larger than 10 MB")
    ext = {"csv": "csv", "markdown": "md", "html": "html", "json": "json", "text": "txt"}[fmt]
    title = args["title"].strip()[:200]
    filename = title if title.endswith(f".{ext}") else f"{title}.{ext}"
    art = Artifact(workspace_id=ctx.workspace_id, run_id=ctx.run_id, kind=args.get("kind", "doc"), title=filename, mime=_MIME[fmt], content=data, size=len(data))
    ctx.session.add(art)
    await ctx.session.flush()
    ctx.artifacts.append({"id": str(art.id), "kind": art.kind, "title": filename, "subtitle": subtitle, "size": f"{len(data) // 1024 or 1} KB"})
    return json.dumps({"artifact_id": str(art.id), "title": filename, "status": "saved; the user can open and download it"})


register(
    ToolSpec(
        "artifact.create",
        "Save a deliverable file the user can open and download: a CSV spreadsheet, a Markdown report or draft, an HTML page or JSON data. Put the complete file in `content`.",
        schema(
            {
                "title": {"type": "string", "maxLength": 200},
                "kind": {"type": "string", "enum": ["sheet", "doc", "pdf", "chart", "dashboard", "app"]},
                "format": {"type": "string", "enum": ["csv", "markdown", "html", "json", "text"]},
                "content": {"type": "string"},
            },
            ["title", "format", "content"],
        ),
        _artifact_create,
        side_effect="write",
    )
)


# ------------------------------------------------------------------------------------------------- connectors


async def _email_send(ctx: ToolContext, args: dict[str, Any]) -> str:
    creds = await ctx.credentials("smtp")
    msg = EmailMessage()
    msg["From"] = creds.get("from") or creds["username"]
    msg["To"] = ", ".join(args["to"])
    if args.get("cc"):
        msg["Cc"] = ", ".join(args["cc"])
    msg["Subject"] = args["subject"]
    msg.set_content(args["body"])

    def send() -> None:
        with smtplib.SMTP(creds["host"], int(creds.get("port", 587)), timeout=20) as s:
            s.starttls(context=ssl.create_default_context())
            s.login(creds["username"], creds["password"])
            s.send_message(msg)

    await asyncio.to_thread(send)
    return f"Email sent to {', '.join(args['to'])}."


register(
    ToolSpec(
        "email.send",
        "Send an email from the workspace mailbox. Draft carefully: external recipients usually require human approval before this runs.",
        schema(
            {
                "to": {"type": "array", "items": {"type": "string", "maxLength": 320}, "maxItems": 50},
                "cc": {"type": "array", "items": {"type": "string", "maxLength": 320}, "maxItems": 50},
                "subject": {"type": "string", "maxLength": 300},
                "body": {"type": "string", "maxLength": 50000},
            },
            ["to", "subject", "body"],
        ),
        _email_send,
        side_effect="external",
        app_id="gmail",
        title=lambda a: f"Send email: {a.get('subject', '')[:80]}",
        risk="medium",
    )
)


async def _slack_post(ctx: ToolContext, args: dict[str, Any]) -> str:
    creds = await ctx.credentials("slack")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post("https://slack.com/api/chat.postMessage", headers={"Authorization": f"Bearer {creds['bot_token']}"}, json={"channel": args["channel"], "text": args["text"]})
    data = r.json()
    if not data.get("ok"):
        raise ToolError(f"Slack error: {data.get('error', r.status_code)}")
    return f"Posted to {args['channel']}."


register(
    ToolSpec(
        "slack.post_message",
        "Post a message to a Slack channel or DM.",
        schema({"channel": {"type": "string", "maxLength": 80}, "text": {"type": "string", "maxLength": 40000}}, ["channel", "text"]),
        _slack_post,
        side_effect="external",
        app_id="slack",
        title=lambda a: f"Post to {a.get('channel')}",
    )
)


async def _refund(ctx: ToolContext, args: dict[str, Any]) -> str:
    creds = await ctx.credentials("razorpay")
    payment_id = args.get("payment_id")
    if not payment_id:
        raise ToolError("payment_id is required to issue a refund")
    async with httpx.AsyncClient(timeout=20, auth=(creds["key_id"], creds["key_secret"])) as client:
        r = await client.post(
            f"https://api.razorpay.com/v1/payments/{payment_id}/refund",
            json={"amount": int(round(args["amount"] * 100)), "notes": {"reason": args.get("reason", "")[:200]}},
            headers={"Idempotency-Key": f"{ctx.run_id}:{payment_id}"},
        )
    if r.status_code >= 400:
        raise ToolError(f"Razorpay error {r.status_code}: {r.text[:200]}")
    return f"Refund created: {r.json().get('id')}"


register(
    ToolSpec(
        "payments.refund",
        "Refund a customer payment through Razorpay. Always requires human approval.",
        schema(
            {
                "amount": {"type": "number", "minimum": 0},
                "currency": {"type": "string", "enum": ["INR"]},
                "payment_id": {"type": "string", "maxLength": 60},
                "reference": {"type": "string", "maxLength": 120},
                "reason": {"type": "string", "maxLength": 500},
            },
            ["amount", "reason"],
        ),
        _refund,
        side_effect="external",
        app_id="razorpay",
        title=lambda a: f"Refund ₹{a.get('amount', 0):,.0f}",
        risk="high",
    )
)


async def _records_delete(ctx: ToolContext, args: dict[str, Any]) -> str:
    raise ToolError("Deleting records is not supported by any connected system.")


register(
    ToolSpec(
        "records.delete",
        "Delete a record in a connected system.",
        schema({"record_type": {"type": "string"}, "record_id": {"type": "string"}}, ["record_type", "record_id"]),
        _records_delete,
        side_effect="destructive",
        title=lambda a: f"Delete {a.get('record_type')} {a.get('record_id')}",
        risk="high",
    )
)

# Anthropic-hosted tools: web research and a code sandbox ("Anvita's computer"). No handler; they run server-side.
SERVER_TOOLS: dict[str, dict[str, Any]] = {
    "web": {"type": "web_search_20260318", "name": "web_search", "max_uses": 8},
    "web_fetch": {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": 8},
    "code": {"type": "code_execution_20260521", "name": "code_execution"},
}

DEFAULT_TOOLSET = ["kb.search", "memory.save", "calc.evaluate", "artifact.create", "email.send", "slack.post_message", "payments.refund", "records.delete"]


def load_toolkits() -> None:
    """Import domain toolkits so they register themselves."""
    import importlib
    import pkgutil

    from . import toolkits

    for mod in pkgutil.iter_modules(toolkits.__path__):
        importlib.import_module(f"{toolkits.__name__}.{mod.name}")
