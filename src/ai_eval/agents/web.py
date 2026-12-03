from langchain.agents import create_agent
from ai_eval.tools import web_search, fetch_url, get_current_time
from ai_eval.utils.create_model import create_model
from ai_eval.utils.trace_wrapper import trace_wrapper
from ai_eval.utils.get_prompt import get_prompt
from ai_eval.middlewares.link_prompt_middleware import create_prompt_link_middleware
from ai_eval.middlewares.question_prompt import create_question_prompt_middleware


async def agent_factory():
    prompt = await get_prompt("web_agent_prompt")
    model = create_model(**prompt.config.get("model_config", {}))
    agent = create_agent(
        model=model,
        tools=[web_search, fetch_url, get_current_time],
        middleware=[
            create_question_prompt_middleware(prompt),
            create_prompt_link_middleware(prompt),
        ],
    )
    return agent


agent_factory_with_trace = trace_wrapper(agent_factory)
