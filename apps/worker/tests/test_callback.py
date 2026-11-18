from uuid import uuid4

import httpx
import pytest

from app.callback import MAX_ATTEMPTS, CallbackError, CallbackSender
from app.models.worker import JobCallback
from app.signature import verify_signature

SECRET = "test-secret-0123456789-0123456789-abcdef"
URL = "http://web.test/api/internal/jobs/callback"


def _callback() -> JobCallback:
    return JobCallback(jobId=uuid4(), event="progress", eventKey="progress:download", progress=5)


def _sender(statuses: list[int], received: list[httpx.Request]) -> CallbackSender:
    replies = iter(statuses)

    def handler(request: httpx.Request) -> httpx.Response:
        received.append(request)
        return httpx.Response(next(replies))

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return CallbackSender(URL, SECRET, client=client, sleep=lambda _: None)


def test_sends_signed_body_without_null_fields() -> None:
    received: list[httpx.Request] = []
    _sender([200], received).send(_callback())

    request = received[0]
    assert verify_signature(SECRET, request.headers, request.content).valid
    assert b"null" not in request.content


def test_retries_server_errors_with_fresh_signature() -> None:
    received: list[httpx.Request] = []
    _sender([503, 502, 200], received).send(_callback())

    assert len(received) == 3
    nonces = {request.headers["x-signature-nonce"] for request in received}
    assert len(nonces) == 3


def test_gives_up_after_max_attempts() -> None:
    received: list[httpx.Request] = []
    with pytest.raises(CallbackError):
        _sender([500] * MAX_ATTEMPTS, received).send(_callback())
    assert len(received) == MAX_ATTEMPTS


def test_does_not_retry_client_errors() -> None:
    received: list[httpx.Request] = []
    with pytest.raises(CallbackError):
        _sender([401], received).send(_callback())
    assert len(received) == 1
