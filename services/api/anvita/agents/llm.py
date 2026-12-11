"""Model providers.

`AnthropicProvider` streams a turn from the Claude Messages API: adaptive thinking, explicit effort, automatic
prompt caching and server-side refusal fallbacks. Assistant content blocks are returned as dicts exactly as the
API sent them, so they can be stored and passed back unchanged on the next turn (thinking, fallback and server
tool blocks included).

`MockProvider` is a deterministic stand-in used in tests and when no API key is configured: it picks a tool by
keyword, then summarizes the tool results — enough to exercise the whole runtime offline.
"""

import json
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

import anthropic

from ..config import get_settings

log = logging.getLogger("anvita.llm")
OnEvent = Callable[[str, Any], Awaitable[None]]

FALLBACK_BETA = "server-side-fallback-2026-07-01"


@dataclass
class TurnRequest:
    system: list[dict[str, Any]]
    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]]
    model: str
    effort: str = "high"
    max_tokens: int = 64000


@dataclass
class TurnResult:
    content: list[dict[str, Any]]
    stop_reason: str
    model: str
    usage: dict[str, int] = field(default_factory=dict)
    stop_details: dict[str, Any] | None = None


class Provider(Protocol):
    async def turn(self, req: TurnRequest, on_event: OnEvent) -> TurnResult: ...


class AnthropicProvider:
    def __init__(self) -> None:
        self.client = anthropic.AsyncAnthropic()

    async def turn(self, req: TurnRequest, on_event: OnEvent) -> TurnResult:
        json_retries = 0
        while True:
            try:
                async with self.client.beta.messages.stream(
                    model=req.model,
                    max_tokens=req.max_tokens,
                    system=req.system,
                    messages=req.messages,
                    tools=req.tools,
                    thinking={"type": "adaptive", "display": "summarized"},
                    output_config={"effort": req.effort},
                    cache_control={"type": "ephemeral"},
                    betas=[FALLBACK_BETA],
                    fallbacks="default",
                ) as stream:
                    async for event in stream:
                        if event.type == "text":
                            await on_event("text_delta", event.text)
                        elif event.type == "thinking":
                            await on_event("thinking_delta", event.thinking)
                        elif event.type == "content_block_start" and event.content_block.type in ("tool_use", "server_tool_use"):
                            await on_event("tool_start", {"name": event.content_block.name, "id": event.content_block.id})
                    message = await stream.get_final_message()
            except ValueError:
                # Tool input JSON the SDK could not parse at all (eager input streaming). The tool_use block never
                # completed, so there is no id to answer: re-issue the turn, bounded.
                json_retries += 1
                if json_retries > 2:
                    raise
                continue
            u = message.usage
            usage = {
                "input_tokens": u.input_tokens or 0,
                "output_tokens": u.output_tokens or 0,
                "cache_read_input_tokens": getattr(u, "cache_read_input_tokens", 0) or 0,
                "cache_creation_input_tokens": getattr(u, "cache_creation_input_tokens", 0) or 0,
            }
            stop_details = message.stop_details.model_dump(mode="json") if getattr(message, "stop_details", None) else None
            return TurnResult(
                content=[b.model_dump(mode="json", exclude_none=True) for b in message.content],
                stop_reason=message.stop_reason or "end_turn",
                model=message.model,
                usage=usage,
                stop_details=stop_details,
            )


# ------------------------------------------------------------------------------------------------- mock provider

_KEYWORDS: list[tuple[str, str]] = [
    (r"\brefund\b", "payments.refund"),
    (r"\b(e-?mail|send (?:it|this|the))\b", "email.send"),
    (r"\bslack\b", "slack.post_message"),
    (r"\bremember\b", "memory.save"),
    (r"\b(calculate|compute|how much is)\b", "calc.evaluate"),
    (r"\b(gst|gstr|reconcil)", "tax.gst_reconcile"),
    (r"\b(ioc|indicator|phishing|suspicious)\b", "security.lookup_indicator"),
    (r"\bdelete\b", "records.delete"),
    (r"\b(report|csv|sheet|spreadsheet|table)\b", "artifact.create"),
    (r"\b(policy|knowledge|handbook|search|find|what does)\b", "kb.search"),
]


def _last_user_text(messages: list[dict[str, Any]]) -> str:
    for m in reversed(messages):
        if m["role"] != "user":
            continue
        c = m["content"]
        if isinstance(c, str):
            return c
        texts = [b.get("text", "") for b in c if b.get("type") == "text"]
        if texts:
            return " ".join(texts)
    return ""


def _mock_args(tool: str, text: str) -> dict[str, Any]:
    emails = re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", text) or ["founders@kesarfoods.in"]
    nums = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]
    match tool:
        case "email.send":
            return {"to": emails, "subject": "Update from Anvita", "body": f"Hi,\n\n{text[:200]}\n\n— Anvita"}
        case "payments.refund":
            return {"amount": nums[0] if nums else 1000, "currency": "INR", "reference": "order", "reason": text[:120]}
        case "slack.post_message":
            return {"channel": "#general", "text": text[:300]}
        case "memory.save":
            return {"content": text.split("remember", 1)[-1].strip(" :,.") or text, "scope": "workspace"}
        case "calc.evaluate":
            expr = re.sub(r"[^0-9+\-*/(). ]", "", text).strip() or "1+1"
            return {"expression": expr}
        case "artifact.create":
            return {"title": "Report", "kind": "sheet", "format": "csv", "content": "item,value\nexample,1\n"}
        case "tax.gst_reconcile":
            return {"books": [{"gstin": "27AABCS1429B1Z5", "invoice": "SPP/0912", "tax": 28117}], "portal": []}
        case "security.lookup_indicator":
            return {"indicator": (re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b|[\w-]+\.(?:com|net|ru|xyz)\b", text) or ["example.xyz"])[0]}
        case "records.delete":
            return {"record_type": "contact", "record_id": "123"}
        case _:
            return {"query": text[:200]}


class MockProvider:
    async def turn(self, req: TurnRequest, on_event: OnEvent) -> TurnResult:
        available = {t.get("name") for t in req.tools}
        last = req.messages[-1]
        usage = {"input_tokens": 400 + 20 * len(req.messages), "output_tokens": 60, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
        if isinstance(last["content"], list) and any(b.get("type") == "tool_result" for b in last["content"]):
            parts = []
            for b in last["content"]:
                if b.get("type") != "tool_result":
                    continue
                c = b.get("content")
                body = c if isinstance(c, str) else " ".join(x.get("text", "") for x in (c or []) if isinstance(x, dict))
                parts.append(("Blocked or failed: " if b.get("is_error") else "") + body[:200])
            text = "Done. " + " | ".join(parts)
            await on_event("text_delta", text)
            return TurnResult([{"type": "text", "text": text}], "end_turn", req.model, usage)
        user_text = _last_user_text(req.messages)
        for pattern, internal in _KEYWORDS:
            api_name = internal.replace(".", "__")
            if api_name in available and re.search(pattern, user_text, re.I):
                intro = f"I'll use {internal} for this."
                await on_event("text_delta", intro)
                tool_id = f"toolu_mock_{abs(hash((user_text, len(req.messages)))) % 10**8}"
                await on_event("tool_start", {"name": api_name, "id": tool_id})
                block = {"type": "tool_use", "id": tool_id, "name": api_name, "input": _mock_args(internal, user_text)}
                return TurnResult([{"type": "text", "text": intro}, block], "tool_use", req.model, usage)
        text = f"Here's my answer: {user_text[:160]}"
        await on_event("text_delta", text)
        return TurnResult([{"type": "text", "text": text}], "end_turn", req.model, usage)


def get_provider() -> Provider:
    if get_settings().llm_provider == "mock":
        return MockProvider()
    return AnthropicProvider()


def dumps_input(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)
