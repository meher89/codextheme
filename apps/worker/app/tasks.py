from functools import lru_cache
from typing import Any

import redis
from celery import Task
from celery.signals import setup_logging

from app.callback import CallbackError, CallbackSender
from app.celery_app import celery_app
from app.config import get_settings
from app.llm.factory import build_analyzer, build_detector, build_generator
from app.log_config import configure_logging
from app.models.worker import JobRequest
from app.pipeline import Engines, run_job
from app.storage import create_storage


@lru_cache
def get_engines() -> Engines:
    """Un détecteur et un générateur par processus : clients et connexion Redis réutilisés."""
    settings = get_settings()
    client = redis.Redis.from_url(settings.redis_url)
    return Engines(
        build_detector(settings, client),
        build_generator(settings, client),
        build_analyzer(settings, client),
    )


@setup_logging.connect
def _configure_logging(**_: Any) -> None:
    configure_logging()


# Si le callback final n'a pas pu être délivré malgré ses relances, Celery relance tout le job.
# C'est sans danger : le résultat est réécrit sur la même clé S3 et le web ignore les doublons.
@celery_app.task(
    bind=True,
    name="jobs.process",
    autoretry_for=(CallbackError,),
    retry_backoff=30,
    max_retries=3,
)
def process_job(self: Task[[dict[str, Any]], None], payload: dict[str, Any]) -> None:
    settings = get_settings()
    request = JobRequest.model_validate(payload)
    sender = CallbackSender(str(request.callbackUrl), settings.internal_callback_secret)
    run_job(request, create_storage(settings), sender.send, get_engines())
