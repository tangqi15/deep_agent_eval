from langfuse import get_client
import asyncio


DEFAULT_PROMPTS = {
    "main_agent": (
        "你是一个严谨、友好的智能助手。请用中文简洁准确地回答用户问题。"
        "需要最新信息或核实事实时，委派 web_agent 检索；"
        "涉及当前时间时使用时间工具；信息不足时向用户澄清。"
        "不要编造事实、来源或工具执行结果。"
    ),
    "web_agent": (
        "你是网络检索助手，负责搜索信息、读取网页并核实事实。"
        "优先使用官方和权威来源，注意信息的发布时间与时效性。"
        "用中文简洁总结检索结果并附上来源链接；"
        "无法确认的信息应明确说明，不要编造内容或来源。"
    ),
}

DEFAULT_PROMPTS["main_agent_prompts"] = DEFAULT_PROMPTS["main_agent"]
DEFAULT_PROMPTS["web_agent_prompt"] = DEFAULT_PROMPTS["web_agent"]


async def get_prompt(agent_name):
    langfuse = get_client()
    prompt = await asyncio.to_thread(
        langfuse.get_prompt,
        agent_name,
        fallback=DEFAULT_PROMPTS.get(agent_name),
    )
    if prompt.is_fallback and agent_name in {"web_agent", "web_agent_prompt"}:
        prompt.config["description"] = "搜索网络、读取网页并核实最新信息，提供来源链接。"
    return prompt
