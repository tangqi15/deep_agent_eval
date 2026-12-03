import asyncio
from types import SimpleNamespace
from unittest.mock import Mock
from typing import cast

from langchain.agents import create_agent
from langchain.agents.middleware import wrap_model_call
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime
from langfuse import Langfuse
from langfuse._client.resource_manager import LangfuseResourceManager
from langsmith import Client, tracing_context
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from ai_eval.utils.trace_wrapper import trace_wrapper


def test_model_generation_stays_under_model_node_with_langsmith_tracing(monkeypatch):
    # 隔离 SDK 的项目列表，让回调只向内存导出。
    monkeypatch.setattr(LangfuseResourceManager, "_instances", {})
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    client = Langfuse(
        public_key="pk-test",
        secret_key="sk-test",
        tracer_provider=provider,
        span_exporter=exporter,
    )

    @wrap_model_call
    async def middleware(request, handler):
        return await handler(request)

    async def agent_factory():
        return create_agent(FakeListChatModel(responses=["ok"]), middleware=[middleware])

    async def run():
        config: RunnableConfig = {"configurable": {"thread_id": "test-thread"}}
        runtime = cast(ServerRuntime, SimpleNamespace(user=SimpleNamespace(identity="test-user")))
        with tracing_context(enabled="local", client=Mock(spec=Client)):
            async with trace_wrapper(agent_factory)(config, runtime) as agent:
                await agent.ainvoke({"messages": [("user", "hello")]}, config)

    try:
        asyncio.run(run())
        client.flush()
        spans = exporter.get_finished_spans()
        (model_node,) = [span for span in spans if span.name == "model"]
        (generation,) = [span for span in spans if span.name == "FakeListChatModel"]
        assert generation.parent == model_node.context
    finally:
        client.shutdown()
        provider.shutdown()
