"""Relances de Gemini en cas de quota (429) ou de surcharge (5xx), sans appel réseau."""

from typing import Any

import pytest
from google.genai import errors, types

from common.config import Settings
from common.providers.gemini import GeminiProvider, retry_wait_seconds
from common.vision import ProviderError, VisionRequest

REQUEST = VisionRequest("detect", "système", "demande", [], {"type": "object"})


class FakeModels:
    def __init__(self, failures: list[int]) -> None:
        self.failures = failures
        self.calls = 0

    def generate_content(self, **_: Any) -> types.GenerateContentResponse:
        self.calls += 1
        if self.failures:
            code = self.failures.pop(0)
            raise errors.APIError(code, {"error": {"code": code, "message": "test", "status": "TEST"}})
        part = types.Part.from_text(text='{"ok": true}')
        return types.GenerateContentResponse(
            candidates=[types.Candidate(content=types.Content(role="model", parts=[part]))]
        )


def _provider(failures: list[int]) -> tuple[GeminiProvider, FakeModels, list[float]]:
    waits: list[float] = []
    provider = GeminiProvider(Settings(GEMINI_API_KEY="test-key"), sleep=waits.append)
    models = FakeModels(failures)
    provider._client = type("FakeClient", (), {"models": models})()
    return provider, models, waits


def test_retries_overload_with_growing_waits_then_succeeds() -> None:
    provider, models, waits = _provider([503, 503, 500])
    assert provider.complete(REQUEST).text == '{"ok": true}'
    assert models.calls == 4
    assert waits == [10, 20, 40]


def test_waits_for_free_tier_quota() -> None:
    provider, _, waits = _provider([429])
    provider.complete(REQUEST)
    assert waits == [30]


def test_does_not_retry_client_errors() -> None:
    provider, models, waits = _provider([400])
    with pytest.raises(ProviderError):
        provider.complete(REQUEST)
    assert models.calls == 1 and waits == []


def test_gives_up_after_max_retries() -> None:
    provider, models, _ = _provider([503] * 10)
    with pytest.raises(ProviderError, match="503"):
        provider.complete(REQUEST)
    assert models.calls == 5


def test_retry_wait_seconds() -> None:
    assert [retry_wait_seconds(503, attempt) for attempt in range(4)] == [10, 20, 40, 80]
    assert retry_wait_seconds(429, 3) == 30
