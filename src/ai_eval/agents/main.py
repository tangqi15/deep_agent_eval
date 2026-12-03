from ai_eval.tools import get_current_time, ask_user_question
from ai_eval.agents.web import agent_factory as web_agent_factory
from ai_eval.utils.create_model import create_model
from deepagents import create_deep_agent
from deepagents.middleware import CompiledSubAgent
from deepagents.middleware.filesystem import FilesystemPermission
from ai_eval.utils.trace_wrapper import trace_wrapper
from ai_eval.utils.get_prompt import get_prompt
from ai_eval.utils.langfuse_skills import SKILL_ROOT, load_review_skill_backend
from ai_eval.middlewares.link_prompt_middleware import create_prompt_link_middleware
from ai_eval.agents.main_agent_state import MainAgentState
from ai_eval.middlewares.turn_summary import turn_summary


async def agent_factory():
    web_agent = await web_agent_factory()
    # 这里获取的是 langfuse 中的配置
    prompt = await get_prompt("main_agent_prompts")
    model = create_model(**prompt.config.get("model_config", {}))
    web_agent_prompt = await get_prompt("web_agent_prompt")
    web_sub_agent = CompiledSubAgent(
        name="web_agent",
        description=web_agent_prompt.config.get("description", ""),
        runnable=web_agent,
    )
    backend = await load_review_skill_backend()
    agent = create_deep_agent(
        model=model,
        backend=backend,
        skills=[SKILL_ROOT] if backend else None,
        permissions=[
            FilesystemPermission(operations=["write"], paths=["/skills", "/skills/**"], mode="deny"),
        ] if backend else None,
        system_prompt=prompt.compile(),
        tools=[get_current_time, ask_user_question],
        state_schema=MainAgentState,
        subagents=[web_sub_agent],
        middleware=[create_prompt_link_middleware(prompt), turn_summary],
    )
    return agent


agent_factory_with_trace = trace_wrapper(agent_factory)
