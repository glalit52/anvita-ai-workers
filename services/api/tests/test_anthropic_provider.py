"""Offline contract test for AnthropicProvider: checks the request shape we send and how we parse a streamed reply."""

import json

import anthropic
import httpx2

from anvita.agents.llm import AnthropicProvider, TurnRequest


def _sse(events):
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


STREAM = [
    {"type": "message_start", "message": {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5", "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1200, "output_tokens": 1, "cache_read_input_tokens": 900, "cache_creation_input_tokens": 0}}},
    {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
    {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Checking the policy."}},
    {"type": "content_block_stop", "index": 0},
    {"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "id": "toolu_1", "name": "kb__search", "input": {}}},
    {"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": "{\"query\": \"refund"}},
    {"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": " policy\"}"}},
    {"type": "content_block_stop", "index": 1},
    {"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": None}, "usage": {"output_tokens": 42}},
    {"type": "message_stop"},
]


async def test_request_shape_and_parsing():
    seen = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["url"] = str(request.url)
        seen["headers"] = dict(request.headers)
        seen["body"] = json.loads(request.content)
        return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=_sse(STREAM))

    provider = AnthropicProvider()
    provider.client = anthropic.AsyncAnthropic(api_key="test", http_client=anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler)))
    got = []

    async def on_event(kind, data):
        got.append((kind, data))

    tool = {"name": "kb__search", "description": "d", "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}, "eager_input_streaming": True}
    req = TurnRequest(system=[{"type": "text", "text": "sys"}], messages=[{"role": "user", "content": "hi"}], tools=[tool, {"type": "web_search_20260318", "name": "web_search"}], model="claude-opus-5-5", effort="high", max_tokens=64000)
    result = await provider.turn(req, on_event)

    body = seen["body"]
    assert seen["url"].endswith("/v1/messages?beta=true") or seen["url"].endswith("/v1/messages")
    assert body["model"] == "claude-opus-5-5" and body["stream"] is True and body["max_tokens"] == 64000
    assert body["thinking"] == {"type": "adaptive", "display": "summarized"}
    assert body["output_config"] == {"effort": "high"}
    assert body["fallbacks"] == "default"
    assert body["cache_control"] == {"type": "ephemeral"}
    assert "temperature" not in body and "tool_choice" not in body
    assert body["tools"][0]["eager_input_streaming"] is True
    assert "server-side-fallback-2026-07-01" in seen["headers"].get("anthropic-beta", "")

    assert result.stop_reason == "tool_use" and result.model == "claude-opus-5-5"
    assert result.content[0] == {"type": "text", "text": "Checking the policy."}
    assert result.content[1]["type"] == "tool_use" and result.content[1]["input"] == {"query": "refund policy"}
    assert result.usage["cache_read_input_tokens"] == 900 and result.usage["output_tokens"] == 42
    assert ("text_delta", "Checking the policy.") in got and any(k == "tool_start" for k, _ in got)
