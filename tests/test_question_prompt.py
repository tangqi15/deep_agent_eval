import asyncio

import pytest
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_model_call
from langchain.agents.middleware.types import ModelRequest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langfuse.api import Prompt_Text
from langfuse.model import TextPromptClient
from langsmith import tracing_context

from ai_eval.middlewares.question_prompt import create_question_prompt_middleware


@pytest.mark.parametrize(
    ("messages", "question"),
    [
        ([HumanMessage("旧问题"), AIMessage("旧回答"), HumanMessage("新问题")], "新问题"),
        ([HumanMessage("用户问题"), AIMessage("搜索中"), ToolMessage("网页正文", tool_call_id="1")], "用户问题"),
        ([HumanMessage(content=[{"type": "text", "text": "文本问题"}])], "文本问题"),
        ([], ""),
    ],
)
def test_question_is_compiled_at_model_call(messages, question):
    prompt = TextPromptClient(
        Prompt_Text(name="test", version=1, prompt="用户问题：{{question}}", config={}, labels=[], tags=[], commit_message=None)
    )
    middleware = create_question_prompt_middleware(prompt)

    def handler(request):
        return request.system_message.content

    request = ModelRequest(
        model=FakeListChatModel(responses=["ok"]),
        messages=messages,
        tools=[],
        state={"messages": messages},
    )
    assert middleware.wrap_model_call(request, handler) == f"用户问题：{question}"


def test_async_agent_passes_question_to_system_message():
    prompt = TextPromptClient(
        Prompt_Text(name="test", version=1, prompt="回答：{{question}}", config={}, labels=[], tags=[], commit_message=None)
    )
    seen = []

    @wrap_model_call
    async def capture(request, handler):
        seen.append(request.system_message.content)
        return await handler(request)

    agent = create_agent(
        FakeListChatModel(responses=["ok"]),
        middleware=[create_question_prompt_middleware(prompt), capture],
    )
    with tracing_context(enabled=False):
        asyncio.run(agent.ainvoke({"messages": [HumanMessage("当前问题")]}))
    assert seen == ["回答：当前问题"]
