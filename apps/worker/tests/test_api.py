import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_job_queue
from app.signature import sign_body
from tests.conftest import TEST_ENV, job_request

SECRET = TEST_ENV["INTERNAL_CALLBACK_SECRET"]


class FakeQueue:
    def __init__(self, fail: bool = False) -> None:
        self.claimed: set[str] = set()
        self.enqueued: list[dict[str, Any]] = []
        self._fail = fail

    def claim(self, job_id: str) -> bool:
        if job_id in self.claimed:
            return False
        self.claimed.add(job_id)
        return True

    def release(self, job_id: str) -> None:
        self.claimed.discard(job_id)

    def enqueue(self, payload: dict[str, Any], job_id: str) -> None:
        if self._fail:
            raise ConnectionError("redis indisponible")
        self.enqueued.append(payload)


@pytest.fixture
def queue() -> Iterator[FakeQueue]:
    fake = FakeQueue()
    app.dependency_overrides[get_job_queue] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


client = TestClient(app)


def _post(payload: dict[str, Any], secret: str = SECRET) -> int:
    body = json.dumps(payload).encode()
    headers = {"content-type": "application/json", **sign_body(secret, body)}
    status_code: int = client.post("/jobs", content=body, headers=headers).status_code
    return status_code


def _payload(**overrides: Any) -> dict[str, Any]:
    return {**job_request().model_dump(mode="json"), **overrides}


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_queues_a_signed_request(queue: FakeQueue) -> None:
    payload = _payload()
    assert _post(payload) == 202
    assert queue.enqueued == [payload]


def test_rejects_unsigned_request(queue: FakeQueue) -> None:
    response = client.post("/jobs", json=_payload())
    assert response.status_code == 401
    assert queue.enqueued == []


def test_rejects_wrong_secret(queue: FakeQueue) -> None:
    assert _post(_payload(), secret="wrong-secret-0123456789-0123456789") == 401


def test_same_job_is_queued_only_once(queue: FakeQueue) -> None:
    payload = _payload()
    assert _post(payload) == 202
    assert _post(payload) == 202
    assert len(queue.enqueued) == 1


def test_rejects_callback_to_another_host(queue: FakeQueue) -> None:
    assert _post(_payload(callbackUrl="http://attacker.test/steal")) == 422
    assert queue.enqueued == []


def test_rejects_key_outside_user_folder(queue: FakeQueue) -> None:
    assert _post(_payload(imageKey="../secrets/source.png")) == 422


def test_rejects_unknown_fields(queue: FakeQueue) -> None:
    assert _post(_payload(extra="x")) == 422


def test_returns_503_and_releases_job_when_queue_is_down() -> None:
    failing = FakeQueue(fail=True)
    app.dependency_overrides[get_job_queue] = lambda: failing
    try:
        payload = _payload()
        assert _post(payload) == 503
        assert failing.claimed == set()
    finally:
        app.dependency_overrides.clear()


def test_generation_requires_an_ir_inside_the_project(queue: FakeQueue) -> None:
    folder = "users/user_123/projects/0b6f3d4e-8f1a-4c2b-9d3e-1a2b3c4d5e6f"
    assert _post(_payload(jobType="generation")) == 422
    assert _post(_payload(jobType="generation", irKey="users/autre/projects/x/ir.json")) == 422
    assert _post(_payload(jobType="generation", irKey=f"{folder}/jobs/abc/input-ir.json")) == 202
