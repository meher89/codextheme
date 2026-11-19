"""Limiteur de débit global et cache des détections, dans Redis (CLAUDE.md, règle 8).

Redis ne sert qu'à la file, au limiteur et au cache (règle 3) : rien d'autre n'y est stocké.
"""

import hashlib
import time
from collections.abc import Callable
from typing import Protocol

DETECTION_CACHE_TTL_SECONDS = 7 * 24 * 60 * 60
RATE_WINDOW_SECONDS = 60


class RedisLike(Protocol):
    def incr(self, name: str) -> int: ...

    def expire(self, name: str, time: int) -> bool: ...

    def get(self, name: str) -> bytes | str | None: ...

    def set(self, name: str, value: str, ex: int | None = None) -> object: ...


class RateLimiter:
    """Au plus `per_minute` appels à l'IA par minute, pour tous les workers réunis.

    Fenêtre fixe d'une minute : au-delà de la limite, on attend la minute suivante.
    """

    def __init__(
        self,
        redis: RedisLike,
        provider: str,
        per_minute: int,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._redis = redis
        self._provider = provider
        self._per_minute = per_minute
        self._clock = clock
        self._sleep = sleep

    def acquire(self) -> None:
        while True:
            now = self._clock()
            window = int(now // RATE_WINDOW_SECONDS)
            key = f"ai-rate:{self._provider}:{window}"
            count = self._redis.incr(key)
            if count == 1:
                self._redis.expire(key, RATE_WINDOW_SECONDS * 2)
            if count <= self._per_minute:
                return
            self._sleep((window + 1) * RATE_WINDOW_SECONDS - now + 0.1)


def image_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class DetectionCache:
    """Une même image, analysée avec le même modèle et le même prompt, donne la même IR :
    on la réutilise au lieu de repayer l'appel (relance d'un job, image importée deux fois).
    """

    def __init__(self, redis: RedisLike, ttl_seconds: int = DETECTION_CACHE_TTL_SECONDS) -> None:
        self._redis = redis
        self._ttl = ttl_seconds

    @staticmethod
    def key(data: bytes, provider: str, model: str, prompt_version: str) -> str:
        return f"detect-cache:{provider}:{model}:{prompt_version}:{image_hash(data)}"

    def get(self, key: str) -> str | None:
        value = self._redis.get(key)
        return value.decode() if isinstance(value, bytes) else value

    def put(self, key: str, ir_json: str) -> None:
        self._redis.set(key, ir_json, ex=self._ttl)
