import asyncio
import hashlib
import hmac
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from starlette.requests import Request

from ai_eval.middlewares.turn_summary import _is_visible_msg
from ai_eval.utils import get_prompt as prompt_module
from ai_eval.utils import langfuse_signature as signatures


def test_main_prompt_has_fallback(monkeypatch):
    seen = {}

    def get_prompt(name, **kwargs):
        seen.update(name=name, **kwargs)
        return SimpleNamespace(is_fallback=True, config={})

    monkeypatch.setattr(prompt_module, "get_client", lambda: SimpleNamespace(get_prompt=get_prompt))
    asyncio.run(prompt_module.get_prompt("main_agent_prompts"))
    assert seen["fallback"] == prompt_module.DEFAULT_PROMPTS["main_agent"]


@pytest.mark.parametrize("message, visible", [
    (HumanMessage("问题"), True),
    (AIMessage("回答"), True),
    (AIMessage("  "), False),
    (AIMessage("搜索中", tool_calls=[{"name": "search", "args": {}, "id": "1"}]), False),
    (AIMessage(content=[{"type": "text", "text": "回答"}]), True),
    (AIMessage(content=[{"type": "text", "text": "搜索中"}, {"type": "tool_use", "id": "1", "name": "search", "input": {}}]), False),
    (AIMessage(content=[{"type": "thinking", "thinking": "内部推理"}]), False),
    (ToolMessage("网页结果", tool_call_id="1"), False),
])
def test_visible_messages(message, visible):
    assert _is_visible_msg(message) is visible


def signed_request(timestamp, secret="test-secret", body=b'{"datasetName":"test"}'):
    signature = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    return Request({"type": "http", "headers": [(b"x-langfuse-signature", f"t={timestamp},v1={signature}".encode())]}, receive)


@pytest.fixture(autouse=True)
def reset_signature_cache(monkeypatch):
    monkeypatch.setattr(signatures, "_seen_signatures", {})
    monkeypatch.setattr(signatures.time, "time", lambda: 1_800_000_000)


@pytest.mark.parametrize("timestamp", ["1800000000", "1800000000000"])
def test_accepts_valid_signature_once(timestamp):
    async def run():
        assert await signatures.verify_signature(signed_request(timestamp), "test-secret")
        assert not await signatures.verify_signature(signed_request(timestamp), "test-secret")
    asyncio.run(run())


@pytest.mark.parametrize("timestamp", ["1799999699", "1800000301", "invalid"])
def test_rejects_expired_future_or_invalid_timestamp(timestamp):
    assert not asyncio.run(signatures.verify_signature(signed_request(timestamp), "test-secret"))


def test_invalid_signature_does_not_block_valid_request():
    async def run():
        assert not await signatures.verify_signature(signed_request("1800000000", secret="wrong"), "test-secret")
        assert await signatures.verify_signature(signed_request("1800000000"), "test-secret")
    asyncio.run(run())
