from typing import Any

import pytest

from common.calls import CallFailedError, call_validated
from common.pricing import cost_usd
from common.vision import CoordinateSpace, Usage, VisionRequest, VisionResult


class ScriptedProvider:
    name = "test"
    model = "claude-sonnet-5-5"
    coordinate_space: CoordinateSpace = "pixels"
    max_long_edge = 2000
    max_pixels = 4_000_000

    def __init__(self, answers: list[str]) -> None:
        self.answers = answers
        self.prompts: list[str] = []

    def complete(self, request: VisionRequest) -> VisionResult:
        self.prompts.append(request.prompt)
        return VisionResult(self.answers.pop(0), Usage(1000, 200, 0), self.model)


REQUEST = VisionRequest("detect", "système", "demande", [], {})


def _convert(raw: Any) -> tuple[int, list[str]]:
    return raw["value"], [] if raw["value"] > 0 else ["value doit être positif"]


def test_retries_with_the_errors_then_succeeds() -> None:
    provider = ScriptedProvider(["pas du json", '{"value": -1}', '{"value": 3}'])
    value, record = call_validated(provider, REQUEST, _convert, label="test", prompt_version="v1")

    assert value == 3
    assert record.attempts == 3 and record.succeeded
    assert "JSON invalide" in provider.prompts[1]
    assert "value doit être positif" in provider.prompts[2]
    assert record.input_tokens == 3000
    assert record.cost_usd == cost_usd("claude-sonnet-5-5", Usage(3000, 600, 0))


def test_gives_up_after_two_retries() -> None:
    provider = ScriptedProvider(['{"value": 0}'] * 3)
    with pytest.raises(CallFailedError) as error:
        call_validated(provider, REQUEST, _convert, label="test", prompt_version="v1")
    assert error.value.record.attempts == 3


def test_cost_uses_cached_price_and_unknown_models_have_none() -> None:
    assert cost_usd("claude-sonnet-5-5", Usage(1_000_000, 0, 1_000_000)) == 0.10
    assert cost_usd("gemma4", Usage(1000, 1000, 0)) is None
