"""Configuration Celery. Redis sert uniquement de file d'attente : aucun résultat n'y est stocké.

Le résultat d'un job va sur S3, puis l'application web est prévenue par le callback signé.
"""

from celery import Celery

from app.config import get_settings

LLM_QUEUE = "llm"
# Durée maximale d'un job (génération < 2 min selon SPEC § 6), avec une marge.
TASK_TIME_LIMIT_SECONDS = 600
# Doit dépasser la durée maximale d'un job : sinon Redis redistribue la tâche à un autre
# worker pendant qu'elle tourne encore, et le job s'exécute deux fois (SPEC § 5).
VISIBILITY_TIMEOUT_SECONDS = TASK_TIME_LIMIT_SECONDS * 2

celery_app = Celery("codextheme", broker=get_settings().redis_url, include=["app.tasks"])
celery_app.conf.update(
    task_default_queue=LLM_QUEUE,
    task_routes={"jobs.process": {"queue": LLM_QUEUE}},
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_time_limit=TASK_TIME_LIMIT_SECONDS,
    task_soft_time_limit=TASK_TIME_LIMIT_SECONDS - 30,
    worker_prefetch_multiplier=1,
    broker_transport_options={"visibility_timeout": VISIBILITY_TIMEOUT_SECONDS},
    broker_connection_retry_on_startup=True,
    task_serializer="json",
    accept_content=["json"],
    worker_hijack_root_logger=False,
)
