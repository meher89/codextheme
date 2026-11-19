"""Construit le détecteur à partir des réglages, avec la protection de production.

SPEC.md § 7 : les offres gratuites des fournisseurs d'IA peuvent réutiliser les données
envoyées. En production (APP_ENV=production), on exige donc AI_PAID_PLAN=true pour Gemini et
Claude, et le fournisseur simulé est interdit.
"""

from app.config import Settings
from app.llm.detect import Detector
from app.llm.limits import DetectionCache, RateLimiter, RedisLike
from app.llm.providers import get_provider
from app.llm.vision import ProviderError

_EXTERNAL_PROVIDERS = {"gemini", "claude"}


def assert_provider_allowed(settings: Settings) -> None:
    if settings.app_env != "production":
        return
    if settings.ai_provider == "fake":
        raise ProviderError("AI_PROVIDER=fake est interdit en production")
    if settings.ai_provider in _EXTERNAL_PROVIDERS and not settings.ai_paid_plan:
        raise ProviderError(
            f"AI_PROVIDER={settings.ai_provider} en production exige un compte payant avec accord "
            "de traitement des données : confirmez-le avec AI_PAID_PLAN=true (SPEC.md § 7)"
        )


def build_detector(settings: Settings, redis: RedisLike) -> Detector:
    assert_provider_allowed(settings)
    provider = get_provider(settings)
    limiter = None
    if provider.name != "fake":
        limiter = RateLimiter(redis, provider.name, settings.ai_requests_per_minute)
    return Detector(
        provider,
        max_calls=settings.ai_detection_max_calls,
        limiter=limiter,
        cache=DetectionCache(redis),
    )
