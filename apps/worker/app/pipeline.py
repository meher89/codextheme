"""Déroulé d'un job : télécharger, contrôler, traiter, enregistrer sur S3, puis prévenir le web.

- Détection : le modèle de vision découpe la capture en sections → ir.json (app/llm/detect.py).
- Génération : un appel par section → ZIP complet (app/llm/generate.py, app/llm/export.py).
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from botocore.exceptions import ClientError
from pydantic import ValidationError

from app.image_check import ImageRejectedError, check_image
from app.keys import InvalidKeyError, project_dir, result_key
from app.llm.calls import BudgetExceededError, CallFailedError
from app.llm.detect import DetectionResult
from app.llm.export import build_zip
from app.llm.generate import PROMPT_VERSION as GENERATE_PROMPT_VERSION
from app.llm.generate import GenerationResult, Progress
from app.llm.vision import ProviderError
from app.models.ir import IrDocument
from app.models.worker import JobCallback, JobError, JobRequest, JobUsage
from app.storage import MAX_DOWNLOAD_BYTES, ObjectTooLargeError, Storage

logger = logging.getLogger("pipeline")

Step = Literal["download", "validate", "analyze", "save"]
ErrorCode = Literal[
    "invalid_image", "image_too_large", "budget_exceeded", "ai_invalid_output", "internal_error"
]
Notify = Callable[[JobCallback], None]

STEP_PROGRESS: dict[Step, int] = {"download": 5, "validate": 20, "analyze": 50, "save": 90}
# Génération : la progression avance de 20 % à 90 % au fil des composants.
GENERATION_START, GENERATION_END = 20, 90
MAX_IR_BYTES = 2 * 1024 * 1024


class DetectorLike(Protocol):
    def detect(self, data: bytes) -> DetectionResult: ...


class GeneratorLike(Protocol):
    def generate(
        self, ir: dict[str, Any], image_data: bytes, progress: Progress
    ) -> GenerationResult: ...


@dataclass(frozen=True)
class Engines:
    detector: DetectorLike
    generator: GeneratorLike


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


def run_job(request: JobRequest, storage: Storage, notify: Notify, engines: Engines) -> None:
    try:
        output = _process(request, storage, notify, engines)
    except JobFailedError as failure:
        logger.warning("job failed", extra={"jobId": str(request.jobId), "code": failure.code})
        notify(_failed(request, failure.code, failure.message))
        return
    except Exception:
        logger.exception("job crashed", extra={"jobId": str(request.jobId)})
        notify(_failed(request, "internal_error", "Erreur interne du worker"))
        return
    notify(_succeeded(request, output))


def _process(request: JobRequest, storage: Storage, notify: Notify, engines: Engines) -> JobOutput:
    def step(name: Step) -> None:
        _send_progress(request, notify, f"progress:{name}", name, STEP_PROGRESS[name])

    step("download")
    data = _download(request.imageKey, storage)
    step("validate")
    _validate(data)

    if request.jobType == "detection":
        step("analyze")
        detection = _run_ai(lambda: engines.detector.detect(data))
        step("save")
        key = _save(request, storage, "ir.json", detection.ir_json.encode(), "application/json")
        usage = _usage(detection.input_tokens, detection.output_tokens, detection.cost_usd)
        return JobOutput(key, usage, detection.prompt_version)

    ir = _load_ir(request, storage)

    def component_progress(index: int, total: int) -> None:
        percent = GENERATION_START + (GENERATION_END - GENERATION_START) * index // max(total, 1)
        _send_progress(request, notify, f"progress:component-{index + 1}", "generate", percent)

    generation = _run_ai(lambda: engines.generator.generate(ir, data, component_progress))
    if not generation.components:
        raise JobFailedError("ai_invalid_output", "Aucun composant n'a passé les vérifications")
    step("save")
    key = _save(request, storage, "export.zip", build_zip(generation), "application/zip")
    usage = _usage(generation.input_tokens, generation.output_tokens, generation.cost_usd)
    return JobOutput(key, usage, GENERATE_PROMPT_VERSION)


def _download(image_key: str, storage: Storage) -> bytes:
    try:
        return storage.read(image_key, MAX_DOWNLOAD_BYTES)
    except ObjectTooLargeError as error:
        raise JobFailedError("image_too_large", "Fichier trop lourd") from error
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in {"NoSuchKey", "404"}:
            raise JobFailedError("invalid_image", "Image introuvable") from error
        raise


def _validate(data: bytes) -> None:
    try:
        check_image(data)
    except ImageRejectedError as error:
        code: ErrorCode = "image_too_large" if error.code == "image_too_large" else "invalid_image"
        raise JobFailedError(code, str(error)) from error


def _load_ir(request: JobRequest, storage: Storage) -> dict[str, Any]:
    """L'IR à générer, écrite sur S3 par le web, dans le dossier du même projet que l'image."""
    if not request.irKey or not request.irKey.startswith(f"{project_dir(request.imageKey)}/"):
        raise JobFailedError("internal_error", "IR absente ou hors du dossier du projet")
    try:
        raw = json.loads(storage.read(request.irKey, MAX_IR_BYTES))
        document = IrDocument.model_validate(raw)
    except (ValueError, ValidationError, ObjectTooLargeError, ClientError) as error:
        raise JobFailedError("internal_error", "IR illisible ou invalide") from error
    ir: dict[str, Any] = document.model_dump(mode="json", exclude_none=True)
    return ir


def _run_ai[T](call: Callable[[], T]) -> T:
    try:
        return call()
    except BudgetExceededError as error:
        raise JobFailedError("budget_exceeded", str(error)) from error
    except CallFailedError as error:
        raise JobFailedError(
            "ai_invalid_output", "Réponse de l'IA invalide après relances"
        ) from error
    except ProviderError as error:
        logger.warning("ai provider error", extra={"error": str(error)})
        raise JobFailedError("internal_error", "Fournisseur d'IA indisponible") from error


def _save(
    request: JobRequest, storage: Storage, filename: str, content: bytes, content_type: str
) -> str:
    """Le résultat est toujours écrit sur S3 avant le callback (CLAUDE.md, règle 4)."""
    try:
        key = result_key(request.imageKey, request.jobId, filename)
    except InvalidKeyError as error:
        raise JobFailedError("invalid_image", "Clé d'image non conforme") from error
    storage.write(key, content, content_type)
    return key


def _usage(input_tokens: int, output_tokens: int, cost_usd: float) -> JobUsage:
    return JobUsage(
        inputTokens=input_tokens, outputTokens=output_tokens, costUsd=round(cost_usd, 4)
    )


def _send_progress(
    request: JobRequest, notify: Notify, event_key: str, step: str, percent: int
) -> None:
    callback = JobCallback(
        jobId=request.jobId, event="progress", eventKey=event_key, step=step, progress=percent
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
