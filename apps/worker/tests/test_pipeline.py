import io
import json
import zipfile

import pytest

from app.callback import CallbackError
from app.llm.analyze import ComponentAnalyzer
from app.llm.calls import BudgetExceededError, CallFailedError, CallRecord
from app.llm.detect import DetectionResult, Detector
from app.llm.generate import Generator
from app.llm.providers.fake import FakeProvider
from app.llm.vision import ProviderError
from app.models.ir import IrDocument
from app.models.worker import JobCallback
from app.pipeline import Engines, run_job
from app.storage import S3Storage
from tests.conftest import PROJECT_ID, USER_ID, image_bytes, job_request, source_key

ENGINES = Engines(
    Detector(FakeProvider(), max_calls=3),
    Generator(FakeProvider(), max_calls=40),
    ComponentAnalyzer(FakeProvider(), max_calls_per_component=3),
)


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

    run_job(request, storage, notify, ENGINES)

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
    assert [s.name for s in ir.sections] == ["header", "hero", "product-list", "footer"]
    assert "null" not in json.dumps(stored), "les champs vides sont omis (format attendu par Zod)"
    assert final.promptVersion == "detect.v2" and final.usage is not None


def _put_ir(storage: S3Storage, data: bytes) -> str:
    """Comme le web : l'IR à générer est écrite dans le dossier du projet."""
    ir = Detector(FakeProvider(), max_calls=3).detect(data).ir_json
    key = f"users/{USER_ID}/projects/{PROJECT_ID}/jobs/input/ir.json"
    storage.write(key, ir.encode(), "application/json")
    return key


def test_generation_writes_a_complete_zip(storage: S3Storage) -> None:
    data = image_bytes(800, 600)
    _put_source(storage, data)
    request = job_request("generation", ir_key=_put_ir(storage, data))
    notify = Recorder()

    run_job(request, storage, notify, ENGINES)

    assert notify.keys[:2] == ["progress:download", "progress:validate"]
    assert [k for k in notify.keys if k.startswith("progress:component")] == [
        f"progress:component-{i}" for i in range(1, 5)
    ]
    final = notify.events[-1]
    assert final.event == "succeeded" and final.resultKey is not None
    assert final.resultKey.endswith("/export.zip") and final.promptVersion == "generate.v4"
    with zipfile.ZipFile(io.BytesIO(storage.read(final.resultKey, 5_000_000))) as archive:
        names = set(archive.namelist())
    expected = {"site/index.html", "site/README.md", "site/css/tokens.css", "site/css/main.css"}
    assert expected <= names
    assert {"site/components/header.html", "site/css/components/header.css"} <= names
    assert "site/assets/images/header-1.png" in names


def test_generation_refuses_an_ir_outside_the_project(storage: S3Storage) -> None:
    data = image_bytes(800, 600)
    _put_source(storage, data)
    notify = Recorder()
    run_job(
        job_request("generation", ir_key="users/autre/projects/x/ir.json"), storage, notify, ENGINES
    )
    final = notify.events[-1]
    assert (
        final.event == "failed" and final.error is not None and final.error.code == "internal_error"
    )


def test_missing_image_fails_with_invalid_image(storage: S3Storage) -> None:
    notify = Recorder()
    run_job(job_request(), storage, notify, ENGINES)
    final = notify.events[-1]
    assert final.event == "failed" and final.error is not None
    assert final.error.code == "invalid_image"


def test_fake_image_is_rejected(storage: S3Storage) -> None:
    _put_source(storage, b"<svg onload=alert(1)>")
    notify = Recorder()
    run_job(job_request(), storage, notify, ENGINES)
    final = notify.events[-1]
    assert final.error is not None and final.error.code == "invalid_image"
    assert "succeeded" not in notify.keys


def test_too_tall_image_fails_with_image_too_large(storage: S3Storage) -> None:
    _put_source(storage, image_bytes(100, 7000))
    notify = Recorder()
    run_job(job_request(), storage, notify, ENGINES)
    final = notify.events[-1]
    assert final.error is not None and final.error.code == "image_too_large"


def test_lost_progress_callback_does_not_stop_the_job(storage: S3Storage) -> None:
    _put_source(storage, image_bytes(800, 600))
    notify = Recorder(fail_on="progress:validate")
    run_job(job_request(), storage, notify, ENGINES)
    assert notify.keys[-1] == "succeeded"


def test_undelivered_final_callback_is_raised_for_celery_retry(storage: S3Storage) -> None:
    _put_source(storage, image_bytes(800, 600))
    with pytest.raises(CallbackError):
        run_job(job_request(), storage, Recorder(fail_on="succeeded"), ENGINES)


class FailingDetector:
    def __init__(self, error: Exception) -> None:
        self.error = error

    def detect(self, data: bytes) -> DetectionResult:
        raise self.error


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (BudgetExceededError("budget"), "budget_exceeded"),
        (
            CallFailedError(CallRecord("detect", "détection", "fake", "fake", "detect.v2")),
            "ai_invalid_output",
        ),
        (ProviderError("Gemini : 503"), "internal_error"),
    ],
)
def test_ai_errors_become_job_error_codes(storage: S3Storage, error: Exception, code: str) -> None:
    _put_source(storage, image_bytes(800, 600))
    notify = Recorder()
    run_job(
        job_request(),
        storage,
        notify,
        Engines(FailingDetector(error), ENGINES.generator, ENGINES.analyzer),
    )
    final = notify.events[-1]
    assert final.event == "failed" and final.error is not None and final.error.code == code
