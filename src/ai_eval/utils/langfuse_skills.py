import asyncio
import base64
import json
import logging
from urllib.request import Request, urlopen

from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from langgraph.store.memory import InMemoryStore

from ai_eval.config.langfuse_settings import langfuse_settings

logger = logging.getLogger(__name__)
SKILL_ROOT = "/skills/"
SKILL_NAME = "review-answer"


def _get_skill_files() -> dict[str, bytes]:
    settings = langfuse_settings
    url = f"{settings.base_url.rstrip('/')}/api/public/skills/{SKILL_NAME}"
    request = Request(f"{url}?label=latest&includeContent=true")
    credentials = f"{settings.public_key}:{settings.secret_key}".encode()
    request.add_unredirected_header("Authorization", "Basic " + base64.b64encode(credentials).decode())
    with urlopen(request, timeout=5) as response:
        bundle = json.load(response)
    files = {file["path"]: file["content"].encode("utf-8") for file in bundle["files"]}
    if not files.get("SKILL.md"):
        raise ValueError("技能版本缺少 SKILL.md")
    return files


async def load_review_skill_backend() -> CompositeBackend | None:
    """将 Langfuse 上已发布的技能挂到本次运行的虚拟文件系统。"""
    settings = langfuse_settings
    if not (settings.base_url and settings.public_key and settings.secret_key):
        logger.warning("未配置 Langfuse，跳过 %s 技能", SKILL_NAME)
        return None

    try:
        files = await asyncio.to_thread(_get_skill_files)
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as exc:
        logger.warning("无法加载 %s 技能，本次运行将跳过该技能：%s", SKILL_NAME, exc)
        return None

    skill_store = StoreBackend(store=InMemoryStore(), namespace=lambda _: ("skills",))
    skill_store.upload_files([(f"/{SKILL_NAME}/{path}", data) for path, data in files.items()])
    return CompositeBackend(default=StateBackend(), routes={SKILL_ROOT: skill_store})
