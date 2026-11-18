"""Signature HMAC-SHA256 des appels internes web <-> worker.

Même algorithme que apps/web/server/utils/signature.ts :
chaîne signée = "<horodatage>.<nonce>.<corps brut>", signature en hexadécimal.
"""

import hashlib
import hmac
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass

TIMESTAMP_HEADER = "x-signature-timestamp"
NONCE_HEADER = "x-signature-nonce"
SIGNATURE_HEADER = "x-signature"
MAX_AGE_SECONDS = 300


def compute_signature(secret: str, timestamp: str, nonce: str, body: bytes) -> str:
    message = f"{timestamp}.{nonce}.".encode() + body
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def sign_body(secret: str, body: bytes, now: float | None = None) -> dict[str, str]:
    timestamp = str(int(now if now is not None else time.time()))
    nonce = str(uuid.uuid4())
    return {
        TIMESTAMP_HEADER: timestamp,
        NONCE_HEADER: nonce,
        SIGNATURE_HEADER: compute_signature(secret, timestamp, nonce, body),
    }


@dataclass(frozen=True)
class SignatureCheck:
    valid: bool
    reason: str | None = None


def verify_signature(
    secret: str, headers: Mapping[str, str], body: bytes, now: float | None = None
) -> SignatureCheck:
    timestamp = headers.get(TIMESTAMP_HEADER)
    nonce = headers.get(NONCE_HEADER)
    signature = headers.get(SIGNATURE_HEADER)
    if not timestamp or not nonce or not signature:
        return SignatureCheck(False, "missing_headers")

    try:
        age = abs(int(now if now is not None else time.time()) - int(timestamp))
    except ValueError:
        return SignatureCheck(False, "expired")
    if age > MAX_AGE_SECONDS:
        return SignatureCheck(False, "expired")

    expected = compute_signature(secret, timestamp, nonce, body)
    if not hmac.compare_digest(expected, signature):
        return SignatureCheck(False, "bad_signature")
    return SignatureCheck(True)
