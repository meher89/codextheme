"""API HTTP du worker. Elle reçoit les demandes signées de l'application web et les met en file.

Le traitement lui-même tourne dans Celery (app/tasks.py), jamais dans la requête HTTP.
"""

import logging
from functools import lru_cache
from typing import Annotated, Any, Protocol

import redis
from fastapi import Depends, FastAPI, HTTPException, Request, status
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.keys import InvalidKeyError, project_dir
from app.log_config import configure_logging
from app.models.worker import JobRequest
from app.signature import verify_signature

configure_logging()
logger = logging.getLogger("api")

MAX_BODY_BYTES = 16 * 1024
# Une demande déjà reçue (même jobId) n'est pas remise en file : protège des rejeux et
# des relances automatiques de l'application web.
DISPATCH_DEDUP_TTL_SECONDS = 24 * 60 * 60


class JobQueue(Protocol):
    def claim(self, job_id: str) -> bool: ...

    def release(self, job_id: str) -> None: ...

    def enqueue(self, payload: dict[str, Any], job_id: str) -> None: ...


class CeleryJobQueue:
    def __init__(self, redis_client: redis.Redis) -> None:
        self._redis = redis_client

    def claim(self, job_id: str) -> bool:
        key = f"job-dispatch:{job_id}"
        return bool(self._redis.set(key, "1", nx=True, ex=DISPATCH_DEDUP_TTL_SECONDS))

    def release(self, job_id: str) -> None:
        self._redis.delete(f"job-dispatch:{job_id}")

    def enqueue(self, payload: dict[str, Any], job_id: str) -> None:
        from app.tasks import process_job

        process_job.apply_async(args=(payload,), task_id=job_id)


@lru_cache
def get_job_queue() -> JobQueue:
    return CeleryJobQueue(redis.Redis.from_url(get_settings().redis_url))


app = FastAPI(title="codextheme worker", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/jobs", status_code=status.HTTP_202_ACCEPTED)
async def create_job(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    queue: Annotated[JobQueue, Depends(get_job_queue)],
) -> dict[str, bool]:
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE)

    check = verify_signature(settings.internal_callback_secret, request.headers, body)
    if not check.valid:
        logger.warning("rejected job request", extra={"reason": check.reason})
        raise HTTPException(status.HTTP_401_UNAUTHORIZED)

    job = _parse_job_request(body, settings)
    job_id = str(job.jobId)
    if not queue.claim(job_id):
        logger.info("duplicate job request", extra={"jobId": job_id})
        return {"accepted": True}

    try:
        queue.enqueue(job.model_dump(mode="json"), job_id)
    except Exception as error:
        queue.release(job_id)
        logger.exception("enqueue failed", extra={"jobId": job_id})
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE) from error

    logger.info("job queued", extra={"jobId": job_id, "jobType": job.jobType})
    return {"accepted": True}


def _parse_job_request(body: bytes, settings: Settings) -> JobRequest:
    try:
        job = JobRequest.model_validate_json(body)
        folder = project_dir(job.imageKey)
    except (ValidationError, InvalidKeyError) as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT) from error

    # Une génération lit l'IR écrite par le web, dans le dossier du même projet que l'image.
    if job.jobType == "generation" and not (job.irKey or "").startswith(f"{folder}/"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT)

    # Le worker ne rappelle que l'application web configurée (pas d'appel vers une URL arbitraire).
    if not str(job.callbackUrl).startswith(settings.web_url.rstrip("/") + "/"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT)
    return job
