import hashlib
import hmac
import json
import time
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from ai_eval.app.main import app
from ai_eval.app import experiment_webhook as webhook
from ai_eval.benchmarks.experiment import exact_match


def signed_headers(body, secret):
    timestamp = str(time.time_ns() // 1_000_000)
    digest = hmac.new(secret.encode(), timestamp.encode() + b'.' + body, hashlib.sha256).hexdigest()
    return {'content-type': 'application/json', 'x-langfuse-signature': f't={timestamp},v1={digest}'}


@pytest.mark.parametrize('config', [{'evaluationProfile': 'smoke'}, '{"evaluationProfile":"smoke"}'])
def test_webhook_uses_langfuse_payload_and_rejects_replay(monkeypatch, config):
    monkeypatch.setattr(webhook.langfuse_settings, 'experiment_webhook_secret', 'test-only-secret')
    runner = Mock()
    monkeypatch.setattr(webhook, 'run_benchmark', runner)
    body = json.dumps({'datasetName': 'smoke-test', 'payload': config}).encode()
    headers = signed_headers(body, 'test-only-secret')
    with TestClient(app) as client:
        assert client.post('/api/webhooks/langfuse/experiments', content=body, headers=headers).status_code == 202
        runner.assert_called_once_with('smoke-test', 'smoke')
        assert client.post('/api/webhooks/langfuse/experiments', content=body, headers=headers).status_code == 401


@pytest.mark.parametrize('payload', [{'payload': {}}, {'datasetName': 'smoke', 'payload': {'evaluationProfile': 'invalid'}}])
def test_webhook_rejects_invalid_payload(monkeypatch, payload):
    monkeypatch.setattr(webhook.langfuse_settings, 'experiment_webhook_secret', 'validation-secret')
    runner = Mock()
    monkeypatch.setattr(webhook, 'run_benchmark', runner)
    body = json.dumps(payload).encode()
    with TestClient(app) as client:
        assert client.post('/api/webhooks/langfuse/experiments', content=body, headers=signed_headers(body, 'validation-secret')).status_code == 400
    runner.assert_not_called()


def test_smoke_evaluator_supports_text_blocks():
    assert exact_match(output=[{'type': 'text', 'text': 'WEBHOOK-OK'}], expected_output='WEBHOOK-OK').value == 1
    assert exact_match(output='wrong', expected_output='WEBHOOK-OK').value == 0
