"""Envoi des callbacks signés vers l'application web, relancés avec un délai croissant.

Chaque tentative est signée à nouveau (horodatage et nonce frais). L'idempotence est assurée
côté web par la clé (jobId, eventKey) : renvoyer un événement déjà reçu est sans effet.
"""

import logging
import time
from collections.abc import Callable

import httpx

from app.models.worker import JobCallback
from app.signature import sign_body

logger = logging.getLogger("callback")

MAX_ATTEMPTS = 5
BASE_DELAY_SECONDS = 1.0
REQUEST_TIMEOUT_SECONDS = 10.0


class CallbackError(Exception):
    pass


def _is_retryable(status_code: int) -> bool:
    return status_code == 429 or status_code >= 500


class CallbackSender:
    def __init__(
        self,
        url: str,
        secret: str,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._url = url
        self._secret = secret
        self._client = client or httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS)
        self._sleep = sleep

    def send(self, callback: JobCallback) -> None:
        body = callback.model_dump_json(exclude_none=True).encode()
        for attempt in range(1, MAX_ATTEMPTS + 1):
            if self._try_send(body, callback, attempt):
                return
            if attempt < MAX_ATTEMPTS:
                self._sleep(BASE_DELAY_SECONDS * 2 ** (attempt - 1))
        raise CallbackError(f"callback {callback.eventKey} non délivré")

    def _try_send(self, body: bytes, callback: JobCallback, attempt: int) -> bool:
        headers = {"content-type": "application/json", **sign_body(self._secret, body)}
        log_fields = {"jobId": str(callback.jobId), "eventKey": callback.eventKey}
        try:
            response = self._client.post(self._url, content=body, headers=headers)
        except httpx.HTTPError as error:
            logger.warning(
                "callback failed", extra={**log_fields, "attempt": attempt, "error": error}
            )
            return False
        if response.is_success:
            return True
        if not _is_retryable(response.status_code):
            raise CallbackError(f"callback refusé ({response.status_code})")
        logger.warning(
            "callback failed",
            extra={**log_fields, "attempt": attempt, "status": response.status_code},
        )
        return False
