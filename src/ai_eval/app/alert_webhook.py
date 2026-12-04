import logging
import json

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from ai_eval.config.langfuse_settings import langfuse_settings
from ai_eval.utils.langfuse_signature import verify_signature, release_signature
from ai_eval.utils.send_alert_email import send_alert_email, MailConfigurationError

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/api/webhooks/langfuse/alerts")
async def receive_alert(request: Request):
    if not await verify_signature(request, langfuse_settings.alert_webhook_secret):
        return JSONResponse({"error": "Invalid Webhook Signature"}, status_code=401)

    try:
        event = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        release_signature(request)
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)
    if not isinstance(event, dict) or not event:
        release_signature(request)
        return JSONResponse({"error": "Expected a non-empty JSON object"}, status_code=400)

    try:
        await run_in_threadpool(send_alert_email, event)
    except MailConfigurationError:
        release_signature(request)
        logger.error("告警邮件配置不完整，请检查 SMTP 配置")
        return JSONResponse({"error": "Email service is not configured"}, status_code=503)
    except Exception:
        release_signature(request)
        logger.error("告警邮件发送失败，请检查 SMTP 服务与认证配置")
        return JSONResponse({"error": "Failed to send alert email"}, status_code=502)
    return JSONResponse({"ok": True}, status_code=200)
