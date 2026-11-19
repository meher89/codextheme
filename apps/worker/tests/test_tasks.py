from typing import Any

import pytest

from app import tasks
from app.callback import CallbackError
from app.celery_app import LLM_QUEUE, VISIBILITY_TIMEOUT_SECONDS, celery_app
from app.models.worker import JobCallback, JobRequest
from tests.conftest import job_request


def test_task_runs_pipeline_with_validated_request(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[JobRequest, Any]] = []
    monkeypatch.setattr(tasks, "create_storage", lambda _settings: "storage")
    monkeypatch.setattr(tasks, "get_detector", lambda: "detector")
    monkeypatch.setattr(
        tasks,
        "run_job",
        lambda request, storage, _notify, _detector: calls.append((request, storage)),
    )
    request = job_request()

    tasks.process_job(request.model_dump(mode="json"))

    assert calls == [(request, "storage")]


def test_task_rejects_invalid_payload() -> None:
    with pytest.raises(ValueError):
        tasks.process_job({"jobId": "pas-un-uuid"})


def test_task_retries_when_final_callback_is_not_delivered() -> None:
    assert getattr(tasks.process_job, "autoretry_for", None) == (CallbackError,)
    assert celery_app.conf.task_routes["jobs.process"] == {"queue": LLM_QUEUE}


def test_visibility_timeout_exceeds_task_time_limit() -> None:
    conf = celery_app.conf
    assert conf.broker_transport_options["visibility_timeout"] == VISIBILITY_TIMEOUT_SECONDS
    assert conf.task_time_limit < VISIBILITY_TIMEOUT_SECONDS
    assert conf.task_acks_late and conf.worker_prefetch_multiplier == 1


def test_callback_model_matches_web_contract() -> None:
    assert set(JobCallback.model_fields) >= {"jobId", "event", "eventKey", "resultKey", "usage"}
