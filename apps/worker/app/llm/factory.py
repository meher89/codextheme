"""Construit le détecteur à partir des réglages, avec la protection de production.

SPEC.md § 7 : les offres gratuites des fournisseurs d'IA peuvent réutiliser les données
envoyées. En production (APP_ENV=production), on exige donc AI_PAID_PLAN=true pour Gemini et
Claude, et le fournisseur simulé est interdit.
"""

from app.config import Settings
from app.llm.analyze import ComponentAnalyzer
from app.llm.detect import Detector
from app.llm.generate import Generator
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


def _limiter(settings: Settings, redis: RedisLike, provider_name: str) -> RateLimiter | None:
    if provider_name == "fake":
        return None
    return RateLimiter(redis, provider_name, settings.ai_requests_per_minute)


def build_detector(settings: Settings, redis: RedisLike) -> Detector:
    assert_provider_allowed(settings)
    provider = get_provider(settings)
    return Detector(
        provider,
        max_calls=settings.ai_detection_max_calls,
        limiter=_limiter(settings, redis, provider.name),
        cache=DetectionCache(redis),
    )


def build_generator(settings: Settings, redis: RedisLike) -> Generator:
    assert_provider_allowed(settings)
    provider = get_provider(settings)
    return Generator(
        provider,
        max_calls=settings.ai_generation_max_calls,
        limiter=_limiter(settings, redis, provider.name),
    )


def build_analyzer(settings: Settings, redis: RedisLike) -> ComponentAnalyzer:
    assert_provider_allowed(settings)
    provider = get_provider(settings)
    return ComponentAnalyzer(
        provider,
        max_calls_per_component=settings.ai_detection_max_calls,
        limiter=_limiter(settings, redis, provider.name),
        cache=DetectionCache(redis),
    )
