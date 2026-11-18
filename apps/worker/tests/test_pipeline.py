import io
import json
import zipfile

import pytest

from app.callback import CallbackError
from app.models.ir import IrDocument
from app.models.worker import JobCallback
from app.pipeline import run_job
from app.storage import S3Storage
from tests.conftest import PROJECT_ID, USER_ID, image_bytes, job_request, source_key


class Recorder:
    def __init__(self, fail_on: str | None = None) -> None:
        self.events: list[JobCallback] = []
        self._fail_on = fail_on

    def __call__(self, callback: JobCallback) -> None:
        if callback.eventKey == self._fail_on:
            raise CallbackError("indisponible")
        self.events.append(callback)

    @property
    def keys(self) -> list[str]:
        return [event.eventKey for event in self.events]


def _put_source(storage: S3Storage, data: bytes, extension: str = "png") -> str:
    key = source_key(extension)
    storage.write(key, data, f"image/{extension}")
    return key


def test_detection_writes_valid_ir_before_success_callback(storage: S3Storage) -> None:
    _put_source(storage, image_bytes(2400, 1200))
    request = job_request("detection")
    notify = Recorder()

    run_job(request, storage, notify)

    assert notify.keys == [
        "progress:download",
        "progress:validate",
        "progress:analyze",
        "progress:save",
        "succeeded",
    ]
    final = notify.events[-1]
    assert final.resultKey == f"users/{USER_ID}/projects/{PROJECT_ID}/jobs/{request.jobId}/ir.json"
    stored = json.loads(storage.read(final.resultKey, 1_000_000))
    ir = IrDocument.model_validate(stored)
    assert (ir.image.width, ir.image.height) == (1920, 960)
    assert (ir.image.originalWidth, ir.image.originalHeight) == (2400, 1200)


def test_generation_writes_zip(storage: S3Storage) -> None:
    _put_source(storage, image_bytes(800, 600))
    notify = Recorder()

    run_job(job_request("generation"), storage, notify)

    final = notify.events[-1]
    assert final.event == "succeeded" and final.resultKey is not None
    assert final.resultKey.endswith("/export.zip")
    with zipfile.ZipFile(io.BytesIO(storage.read(final.resultKey, 1_000_000))) as archive:
        assert archive.namelist() == ["README.txt"]


def test_missing_image_fails_with_invalid_image(storage: S3Storage) -> None:
    notify = Recorder()
    run_job(job_request(), storage, notify)
    final = notify.events[-1]
    assert final.event == "failed" and final.error is not None
    assert final.error.code == "invalid_image"


def test_fake_image_is_rejected(storage: S3Storage) -> None:
    _put_source(storage, b"<svg onload=alert(1)>")
    notify = Recorder()
    run_job(job_request(), storage, notify)
    final = notify.events[-1]
    assert final.error is not None and final.error.code == "invalid_image"
    assert "succeeded" not in notify.keys


def test_too_tall_image_fails_with_image_too_large(storage: S3Storage) -> None:
    _put_source(storage, image_bytes(100, 7000))
    notify = Recorder()
    run_job(job_request(), storage, notify)
    final = notify.events[-1]
    assert final.error is not None and final.error.code == "image_too_large"


def test_lost_progress_callback_does_not_stop_the_job(storage: S3Storage) -> None:
    _put_source(storage, image_bytes(800, 600))
    notify = Recorder(fail_on="progress:validate")
    run_job(job_request(), storage, notify)
    assert notify.keys[-1] == "succeeded"


def test_undelivered_final_callback_is_raised_for_celery_retry(storage: S3Storage) -> None:
    _put_source(storage, image_bytes(800, 600))
    with pytest.raises(CallbackError):
        run_job(job_request(), storage, Recorder(fail_on="succeeded"))
