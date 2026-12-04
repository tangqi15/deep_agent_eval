import hashlib
import hmac
import importlib
import time
from unittest.mock import MagicMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from ai_eval.app import alert_webhook
from ai_eval.config.mail_settings import MailSettings
from ai_eval.utils import langfuse_signature

mailer = importlib.import_module("ai_eval.utils.send_alert_email")


class IsolatedMailSettings(MailSettings):
    model_config = {"env_file": None, "env_prefix": "TEST_SMTP_"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(alert_webhook.langfuse_settings, "alert_webhook_secret", "alert-test")
    monkeypatch.setattr(langfuse_signature, "_seen_signatures", {})
    app = FastAPI()
    app.include_router(alert_webhook.router)
    with TestClient(app) as client:
        yield client


def headers(body):
    timestamp = str(int(time.time()))
    signature = hmac.new(b"alert-test", timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return {"x-langfuse-signature": f"t={timestamp},v1={signature}"}


def test_alert_sends_email_once(client, monkeypatch):
    send = Mock()
    monkeypatch.setattr(alert_webhook, "send_alert_email", send)
    body = b'{"name":"test alert"}'
    signature = headers(body)
    assert client.post("/api/webhooks/langfuse/alerts", content=body, headers=signature).status_code == 200
    assert client.post("/api/webhooks/langfuse/alerts", content=body, headers=signature).status_code == 401
    send.assert_called_once_with({"name": "test alert"})


@pytest.mark.parametrize("error, status", [(RuntimeError("smtp failed"), 502), (mailer.MailConfigurationError(), 503)])
def test_failed_delivery_can_retry(client, monkeypatch, error, status):
    send = Mock(side_effect=[error, None])
    monkeypatch.setattr(alert_webhook, "send_alert_email", send)
    body = b'{"name":"retry alert"}'
    signature = headers(body)
    assert client.post("/api/webhooks/langfuse/alerts", content=body, headers=signature).status_code == status
    assert client.post("/api/webhooks/langfuse/alerts", content=body, headers=signature).status_code == 200


@pytest.mark.parametrize("body", [b"not json", b"[]", b"{}"])
def test_invalid_event_does_not_send(client, monkeypatch, body):
    send = Mock()
    monkeypatch.setattr(alert_webhook, "send_alert_email", send)
    assert client.post("/api/webhooks/langfuse/alerts", content=body, headers=headers(body)).status_code == 400
    send.assert_not_called()


def test_invalid_signature_does_not_send(client, monkeypatch):
    send = Mock()
    monkeypatch.setattr(alert_webhook, "send_alert_email", send)
    assert client.post("/api/webhooks/langfuse/alerts", json={"name": "test"}).status_code == 401
    send.assert_not_called()


@pytest.mark.parametrize("security", ["ssl", "starttls"])
def test_smtp_delivery(monkeypatch, security):
    config = IsolatedMailSettings(host="smtp.example.com", sender="sender@example.com",
                          recipients="a@example.com, b@example.com", username="sender", password=SecretStr("test-password"), security=security)
    monkeypatch.setattr(mailer, "mail_settings", config)
    smtp = MagicMock()
    smtp.send_message.return_value = {}
    factory = Mock(return_value=smtp)
    monkeypatch.setattr(mailer.smtplib, "SMTP_SSL" if security == "ssl" else "SMTP", factory)
    mailer.send_alert_email({"name": "中文告警"})
    smtp.login.assert_called_once_with("sender", "test-password")
    if security == "starttls":
        smtp.starttls.assert_called_once()
    message = smtp.send_message.call_args.args[0]
    assert "中文告警" in message.get_content()
    assert smtp.send_message.call_args.kwargs["to_addrs"] == ["a@example.com", "b@example.com"]


def test_missing_config_fails_before_connect(monkeypatch):
    monkeypatch.setattr(mailer, "mail_settings", IsolatedMailSettings(host="", sender="", recipients=""))
    connect = Mock()
    monkeypatch.setattr(mailer.smtplib, "SMTP_SSL", connect)
    with pytest.raises(mailer.MailConfigurationError):
        mailer.send_alert_email({"name": "test"})
    connect.assert_not_called()
