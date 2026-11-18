"""Déroulé d'un job : télécharger, contrôler, traiter, enregistrer sur S3, puis prévenir le web.

L'analyse IA n'est pas encore branchée (elle dépend du prototype de la phase 0) : l'étape
« analyze » produit un résultat minimal mais valide, pour tester toute la chaîne de bout en bout.
"""

import io
import json
import logging
import zipfile
from collections.abc import Callable
from typing import Literal

from botocore.exceptions import ClientError

from app.image_check import CheckedImage, ImageRejectedError, check_image
from app.keys import InvalidKeyError, result_key
from app.models.ir import DesignTokens, ImageInfo, IrDocument
from app.models.worker import JobCallback, JobError, JobRequest, JobUsage
from app.storage import MAX_DOWNLOAD_BYTES, ObjectTooLargeError, Storage

logger = logging.getLogger("pipeline")

Step = Literal["download", "validate", "analyze", "save"]
ErrorCode = Literal["invalid_image", "image_too_large", "internal_error"]
Notify = Callable[[JobCallback], None]

STEP_PROGRESS: dict[Step, int] = {"download": 5, "validate": 20, "analyze": 50, "save": 90}


class JobFailedError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code: ErrorCode = code
        self.message = message


def run_job(request: JobRequest, storage: Storage, notify: Notify) -> None:
    try:
        key = _process(request, storage, lambda step: _report_progress(request, notify, step))
    except JobFailedError as failure:
        logger.warning("job failed", extra={"jobId": str(request.jobId), "code": failure.code})
        notify(_failed(request, failure.code, failure.message))
        return
    except Exception:
        logger.exception("job crashed", extra={"jobId": str(request.jobId)})
        notify(_failed(request, "internal_error", "Erreur interne du worker"))
        return
    notify(_succeeded(request, key))


def _process(request: JobRequest, storage: Storage, progress: Callable[[Step], None]) -> str:
    progress("download")
    data = _download(request.imageKey, storage)

    progress("validate")
    image = _validate(data)

    progress("analyze")
    if request.jobType == "detection":
        filename, content, content_type = "ir.json", _detect(image), "application/json"
    else:
        filename, content, content_type = "export.zip", _generate(), "application/zip"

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


def _detect(image: CheckedImage) -> bytes:
    document = IrDocument(
        irVersion="0.1.0",
        image=ImageInfo(
            width=image.normalized_width,
            height=image.normalized_height,
            originalWidth=image.width,
            originalHeight=image.height,
        ),
        designTokens=DesignTokens(colors=[], fonts=[], fontSizes=[], spacings=[], radii=[]),
        sections=[],
    )
    # Revalidation complète avant écriture (CLAUDE.md, règle 5).
    validated = IrDocument.model_validate(document.model_dump())
    return json.dumps(validated.model_dump(mode="json"), ensure_ascii=False).encode()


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


def _succeeded(request: JobRequest, key: str) -> JobCallback:
    return JobCallback(
        jobId=request.jobId,
        event="succeeded",
        eventKey="succeeded",
        progress=100,
        resultKey=key,
        usage=JobUsage(inputTokens=0, outputTokens=0, costUsd=0),
    )


def _failed(request: JobRequest, code: ErrorCode, message: str) -> JobCallback:
    return JobCallback(
        jobId=request.jobId,
        event="failed",
        eventKey="failed",
        error=JobError(code=code, message=message),
    )
