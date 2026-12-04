import hashlib
import hmac
import time
from threading import Lock

from fastapi import Request

SIGNATURE_TOLERANCE_SECONDS = 300
_seen_signatures: dict[bytes, float] = {}
_signature_lock = Lock()


def release_signature(request: Request) -> None:
    """处理失败时释放已验证请求，允许发送方在有效期内重试。"""
    signature = request.headers.get("x-langfuse-signature", "").split(",")[-1]
    if not signature.startswith("v1="):
        return
    try:
        key = bytes.fromhex(signature[3:])
    except ValueError:
        return
    with _signature_lock:
        _seen_signatures.pop(key, None)


async def verify_signature(request: Request, secret: str) -> bool:
    """校验签名及五分钟时效，并在当前进程内拒绝重复请求。"""
    if not secret:
        return False

    signature_header = request.headers.get("x-langfuse-signature", "")
    parts = signature_header.split(",")
    if (
        len(parts) != 2
        or not parts[0].startswith("t=")
        or not parts[1].startswith("v1=")
    ):
        return False

    timestamp = parts[0][2:]
    signature = parts[1][3:]
    if not timestamp or not signature:
        return False

    try:
        timestamp_value = int(timestamp)
        # 兼容以秒或毫秒表示的 Unix 时间戳，签名仍使用原始字符串。
        timestamp_seconds = timestamp_value / 1000 if timestamp_value >= 10**12 else timestamp_value
        received = bytes.fromhex(signature)
    except (ValueError, OverflowError):
        return False

    now = time.time()
    if abs(now - timestamp_seconds) > SIGNATURE_TOLERANCE_SECONDS:
        return False

    expected = hmac.new(
        secret.encode("utf-8"),
        timestamp.encode("utf-8") + b"." + await request.body(),
        hashlib.sha256,
    ).digest()
    if not hmac.compare_digest(received, expected):
        return False

    with _signature_lock:
        for key, expiry in list(_seen_signatures.items()):
            if expiry < now:
                del _seen_signatures[key]
        if expected in _seen_signatures or len(_seen_signatures) >= 10_000:
            return False
        _seen_signatures[expected] = timestamp_seconds + SIGNATURE_TOLERANCE_SECONDS
    return True
