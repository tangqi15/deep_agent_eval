from langfuse.api import DatasetItem
from langfuse import Evaluation, get_client
from langfuse.experiment import EvaluatorFunction
from ai_eval.benchmarks.dataset import get_items
from langgraph_sdk import get_client as get_agent_client
from ai_eval.benchmarks.evaluators.weighted_average import weighted_average_evaluator
from ai_eval.config.benchmark_settings import benchmark_settings
from opentelemetry import trace

langfuse = get_client()


def exact_match(*, output, expected_output, **kwargs):
    if isinstance(output, list):
        output = "".join(
            block.get("text", "")
            for block in output
            if isinstance(block, dict) and block.get("type") == "text"
        )
    passed = isinstance(output, str) and output.strip() == expected_output
    return Evaluation(
        name="Webhook精确匹配", value=int(passed), data_type="NUMERIC",
        comment="返回预期标记" if passed else "输出与预期标记不一致",
    )


async def experiment_task(*, item: DatasetItem, **kwargs):
    trace_id = langfuse.get_current_trace_id()  # 获取traceid
    parent_span_id = langfuse.get_current_observation_id()  # 获取当前的parent_span_id
    span_attributes = getattr(trace.get_current_span(), "attributes", {})
    env = span_attributes.get("langfuse.environment")
    question = item.input
    if isinstance(question, dict):
        question = question.get("question")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("数据集 Input 必须是非空字符串或包含非空 question 的对象")
    async with get_agent_client(
        url=benchmark_settings.agent_server,
        headers={"Authorization": f"Bearer {benchmark_settings.user_id}"},
    ) as client:
        result = await client.runs.wait(
            thread_id=None,
            assistant_id=benchmark_settings.graph_id,
            input={"messages": [{"role": "user", "content": question}]},
            metadata={
                "trace_id": trace_id,
                "parent_span_id": parent_span_id,
                "trace_environment": env,
            },
        )
    last_message = result.get("messages")[-1]  # type: ignore
    return last_message["content"]


def run_experiment(
    name: str,
    dataset_name: str,
    description: str | None = "",
    evaluation_profile: str = "default",
):
    if evaluation_profile not in {"default", "smoke"}:
        raise ValueError("不支持的 evaluation_profile")

    evaluators: list[EvaluatorFunction] = []
    composite_evaluator = None
    if evaluation_profile == "default":
        from ai_eval.benchmarks.evaluators.content_similarity import content_similarity
        from ai_eval.benchmarks.evaluators.emotional_similarity import emotional_similarity

        evaluators = [content_similarity, emotional_similarity]
        composite_evaluator = weighted_average_evaluator
    else:
        evaluators = [exact_match]

    items = get_items(dataset_name)
    # 运行实验
    return langfuse.run_experiment(
        # 给实验取个名字
        name=name,
        # 如果不配置，则使用name+当前时间自动生成
        run_name=None,
        description=description,
        # 此次实验针对哪些数据项
        data=items,
        evaluators=evaluators,
        composite_evaluator=composite_evaluator,
        max_concurrency=1,
        task=experiment_task,  # type: ignore
    )
