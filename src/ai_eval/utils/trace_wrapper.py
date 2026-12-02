from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackManager
from langchain_core.messages import BaseMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.runnables.config import ensure_config
from langfuse import propagate_attributes
from langfuse.langchain import CallbackHandler
from langfuse.types import TraceContext
from langgraph_sdk.runtime import ServerRuntime


class AgentTraceCallback(CallbackHandler):
    def on_chat_model_start(
        self,
        serialized: dict[str, Any] | None,
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        **kwargs: Any,
    ) -> None:
        # LangSmith 的模型中间件会创建只有 LangSmith 知道的父 run。
        # 当前调用继承的回调管理器仍指向 LangGraph 的 model 节点。
        if parent_run_id is not None and parent_run_id not in self._runs:
            callbacks = ensure_config().get("callbacks")
            if (
                isinstance(callbacks, BaseCallbackManager)
                and callbacks.parent_run_id in self._runs
            ):
                parent_run_id = callbacks.parent_run_id

        super().on_chat_model_start(
            serialized, messages, run_id=run_id, parent_run_id=parent_run_id, **kwargs
        )


def trace_wrapper(agent_factory):
    @asynccontextmanager
    async def _trace(config: RunnableConfig, runtime: ServerRuntime):
        metadata = config.get("metadata", {})
        trace_id: str = metadata.get("trace_id", "")
        parent_span_id: str = metadata.get("parent_span_id", "")
        trace_context: TraceContext | None = None
        if trace_id and parent_span_id:
            trace_context = {"trace_id": trace_id, "parent_span_id": parent_span_id}

        trace_handler = AgentTraceCallback(trace_context=trace_context)
        agent = await agent_factory()
        thread_id = config.get("configurable", {}).get("thread_id")
        assert runtime.user is not None
        agent = agent.with_config(
            callbacks=[trace_handler],
            metadata={
                "langfuse_session_id": thread_id,
                "langfuse_user_id": runtime.user.identity,
            },
        )

        env = metadata.get("trace_environment", "")
        if env:
            with propagate_attributes(environment=env):
                yield agent
        else:
            yield agent

    return _trace
