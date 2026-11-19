"""Déroulé d'un job : télécharger, contrôler, traiter, enregistrer sur S3, puis prévenir le web.

Détection : vraie analyse par le modèle de vision (app/llm/detect.py).
Génération : encore simulée (étape C) ; elle produit un ZIP minimal.
"""

import io
import logging
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from botocore.exceptions import ClientError

from app.image_check import CheckedImage, ImageRejectedError, check_image
from app.keys import InvalidKeyError, result_key
from app.llm.calls import BudgetExceededError, CallFailedError
from app.llm.detect import DetectionResult
from app.llm.vision import ProviderError
from app.models.worker import JobCallback, JobError, JobRequest, JobUsage
from app.storage import MAX_DOWNLOAD_BYTES, ObjectTooLargeError, Storage

logger = logging.getLogger("pipeline")

Step = Literal["download", "validate", "analyze", "save"]
ErrorCode = Literal[
    "invalid_image", "image_too_large", "budget_exceeded", "ai_invalid_output", "internal_error"
]
Notify = Callable[[JobCallback], None]

STEP_PROGRESS: dict[Step, int] = {"download": 5, "validate": 20, "analyze": 50, "save": 90}


class DetectorLike(Protocol):
    def detect(self, data: bytes) -> DetectionResult: ...


@dataclass(frozen=True)
class JobOutput:
    key: str
    usage: JobUsage
    prompt_version: str | None = None


class JobFailedError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code: ErrorCode = code
        self.message = message


def run_job(request: JobRequest, storage: Storage, notify: Notify, detector: DetectorLike) -> None:
    try:
        output = _process(
            request, storage, detector, lambda step: _report_progress(request, notify, step)
        )
    except JobFailedError as failure:
        logger.warning("job failed", extra={"jobId": str(request.jobId), "code": failure.code})
        notify(_failed(request, failure.code, failure.message))
        return
    except Exception:
        logger.exception("job crashed", extra={"jobId": str(request.jobId)})
        notify(_failed(request, "internal_error", "Erreur interne du worker"))
        return
    notify(_succeeded(request, output))


def _process(
    request: JobRequest,
    storage: Storage,
    detector: DetectorLike,
    progress: Callable[[Step], None],
) -> JobOutput:
    progress("download")
    data = _download(request.imageKey, storage)

    progress("validate")
    _validate(data)

    progress("analyze")
    if request.jobType == "detection":
        result = _detect(detector, data)
        key = _save(
            request, storage, "ir.json", result.ir_json.encode(), "application/json", progress
        )
        usage = JobUsage(
            inputTokens=result.input_tokens,
            outputTokens=result.output_tokens,
            costUsd=round(result.cost_usd, 4),
        )
        return JobOutput(key, usage, result.prompt_version)

    key = _save(request, storage, "export.zip", _generate(), "application/zip", progress)
    return JobOutput(key, JobUsage(inputTokens=0, outputTokens=0, costUsd=0))


def _save(
    request: JobRequest,
    storage: Storage,
    filename: str,
    content: bytes,
    content_type: str,
    progress: Callable[[Step], None],
) -> str:
    """Le résultat est toujours écrit sur S3 avant le callback (CLAUDE.md, règle 4)."""
    progress("save")
    key = _result_key(request, filename)
    storage.write(key, content, content_type)
    return key


def _download(image_key: str, storage: Storage) -> bytes:
    try:
        return storage.read(image_key, MAX_DOWNLOAD_BYTES)
    except ObjectTooLargeError as error:
        raise JobFailedError("image_too_large", "Fichier trop lourd") from error
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in {"NoSuchKey", "404"}:
            raise JobFailedError("invalid_image", "Image introuvable") from error
        raise


def _validate(data: bytes) -> CheckedImage:
    try:
        return check_image(data)
    except ImageRejectedError as error:
        code: ErrorCode = "image_too_large" if error.code == "image_too_large" else "invalid_image"
        raise JobFailedError(code, str(error)) from error


def _result_key(request: JobRequest, filename: str) -> str:
    try:
        return result_key(request.imageKey, request.jobId, filename)
    except InvalidKeyError as error:
        raise JobFailedError("invalid_image", "Clé d'image non conforme") from error


def _detect(detector: DetectorLike, data: bytes) -> DetectionResult:
    try:
        return detector.detect(data)
    except BudgetExceededError as error:
        raise JobFailedError("budget_exceeded", str(error)) from error
    except CallFailedError as error:
        raise JobFailedError(
            "ai_invalid_output", "Réponse de l'IA invalide après relances"
        ) from error
    except ProviderError as error:
        logger.warning("ai provider error", extra={"error": str(error)})
        raise JobFailedError("internal_error", "Fournisseur d'IA indisponible") from error


def _generate() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "README.txt", "Génération simulée : le générateur Bootstrap arrive après la phase 0.\n"
        )
    return buffer.getvalue()


def _report_progress(request: JobRequest, notify: Notify, step: Step) -> None:
    callback = JobCallback(
        jobId=request.jobId,
        event="progress",
        eventKey=f"progress:{step}",
        step=step,
        progress=STEP_PROGRESS[step],
    )
    # La progression est indicative : un échec d'envoi ne doit pas arrêter le job.
    try:
        notify(callback)
    except Exception:
        logger.warning("progress callback lost", extra={"jobId": str(request.jobId), "step": step})


def _succeeded(request: JobRequest, output: JobOutput) -> JobCallback:
    return JobCallback(
        jobId=request.jobId,
        event="succeeded",
        eventKey="succeeded",
        progress=100,
        resultKey=output.key,
        usage=output.usage,
        promptVersion=output.prompt_version,
    )


def _failed(request: JobRequest, code: ErrorCode, message: str) -> JobCallback:
    return JobCallback(
        jobId=request.jobId,
        event="failed",
        eventKey="failed",
        error=JobError(code=code, message=message),
    )
