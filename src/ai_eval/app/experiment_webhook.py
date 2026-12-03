import json

from fastapi import APIRouter, Request, BackgroundTasks
from fastapi.responses import JSONResponse
from ai_eval.utils.langfuse_signature import verify_signature
from ai_eval.config.langfuse_settings import langfuse_settings
from ai_eval.benchmarks.webhook_runner import run_webhook_benchmark as run_benchmark

router = APIRouter()


@router.post("/api/webhooks/langfuse/experiments")
async def start_experiment(request: Request, background_tasks: BackgroundTasks):
    # 1. 验证签名
    isvalid = await verify_signature(
        request, langfuse_settings.experiment_webhook_secret
    )
    if not isvalid:
        return JSONResponse({"error": "Invalid Webhook Signature"}, status_code=401)
    # 2. 启动实验
    body = await request.json()
    dataset_name = body.get("datasetName")
    config = body.get("payload") or {}
    # Langfuse 的远程运行编辑器可能将 JSON 配置作为字符串发送。
    if isinstance(config, str):
        try:
            config = json.loads(config)
        except json.JSONDecodeError:
            return JSONResponse({"error": "payload must be valid JSON"}, status_code=400)
    if not isinstance(dataset_name, str) or not dataset_name.strip():
        return JSONResponse({"error": "datasetName is required"}, status_code=400)
    if not isinstance(config, dict):
        return JSONResponse({"error": "payload must be an object"}, status_code=400)
    evaluation_profile = config.get("evaluationProfile", "default")
    if evaluation_profile not in ("default", "smoke"):
        return JSONResponse({"error": "Unknown evaluationProfile"}, status_code=400)
    background_tasks.add_task(run_benchmark, dataset_name, evaluation_profile)
    return JSONResponse({"ok": True}, status_code=202)
