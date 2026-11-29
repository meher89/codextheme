"""Module IA du worker : détecteur, budget, limiteur, cache, protection de production.

Aucun appel réseau : fournisseur simulé et Redis en mémoire.
"""

import io
import json
import zipfile
from typing import Any

import pytest

from app.config import Settings
from app.llm.calls import BudgetExceededError
from app.llm.detect import Detector, to_page_box, unique_name
from app.llm.export import build_readme, build_zip
from app.llm.factory import assert_provider_allowed, build_detector
from app.llm.generate import Generator
from app.llm.limits import DetectionCache, RateLimiter
from app.llm.providers.fake import FakeProvider
from app.llm.schema import detection_schema, validation_errors
from app.llm.vision import CoordinateSpace, ProviderError, Usage, VisionRequest, VisionResult
from app.models.ir import IrDocument
from tests.conftest import TEST_ENV, image_bytes


class FakeRedis:
    def __init__(self) -> None:
        self.values: dict[str, Any] = {}

    def incr(self, name: str) -> int:
        self.values[name] = int(self.values.get(name, 0)) + 1
        return int(self.values[name])

    def expire(self, name: str, time: int) -> bool:
        return True

    def get(self, name: str) -> bytes | str | None:
        value = self.values.get(name)
        return str(value).encode() if value is not None else None

    def set(self, name: str, value: str, ex: int | None = None) -> object:
        self.values[name] = value
        return True


class CountingProvider(FakeProvider):
    def __init__(self) -> None:
        self.calls = 0

    def complete(self, request: VisionRequest) -> VisionResult:
        self.calls += 1
        return super().complete(request)


class InvalidProvider:
    name = "test"
    model = "test"
    coordinate_space: CoordinateSpace = "pixels"
    max_long_edge = 4000
    max_pixels = 20_000_000

    def complete(self, request: VisionRequest) -> VisionResult:
        return VisionResult('{"sections": "pas une liste"}', Usage(), self.model)


def _settings(**overrides: str) -> Settings:
    return Settings.model_validate({**TEST_ENV, **overrides})


def test_detector_produces_a_valid_ir_without_empty_fields() -> None:
    result = Detector(FakeProvider(), max_calls=3).detect(image_bytes(2400, 1200))
    document = json.loads(result.ir_json)
    ir = IrDocument.model_validate(document)
    assert (ir.image.width, ir.image.originalWidth) == (1920, 2400)
    assert result.prompt_version == "detect.v2" and not result.from_cache
    assert "null" not in result.ir_json


def test_cache_avoids_paying_twice_for_the_same_image() -> None:
    provider = CountingProvider()
    detector = Detector(provider, max_calls=3, cache=DetectionCache(FakeRedis()))
    data = image_bytes(800, 600)

    first = detector.detect(data)
    second = detector.detect(data)

    assert provider.calls == 1
    assert second.from_cache and second.ir_json == first.ir_json
    assert second.input_tokens == 0 and second.cost_usd == 0


def test_budget_stops_retries() -> None:
    with pytest.raises(BudgetExceededError):
        Detector(InvalidProvider(), max_calls=2).detect(image_bytes(800, 600))


def test_rate_limiter_waits_for_the_next_minute_when_full() -> None:
    now = [120.0]
    waits: list[float] = []

    def sleep(seconds: float) -> None:
        waits.append(seconds)
        now[0] += seconds

    limiter = RateLimiter(FakeRedis(), "gemini", per_minute=2, clock=lambda: now[0], sleep=sleep)
    for _ in range(3):
        limiter.acquire()
    assert len(waits) == 1 and 59 < waits[0] <= 60.1


def test_detection_schema_is_derived_from_the_generated_models() -> None:
    schema = detection_schema()
    section = schema["properties"]["sections"]["items"]
    assert "id" not in section["properties"] and "source" not in section["properties"]
    child = section["properties"]["children"]["items"]["properties"]
    assert child["bbox"]["type"] == "object", "les champs facultatifs ne sont pas « nullables »"
    assert "anyOf" not in json.dumps(schema) and "pattern" not in json.dumps(schema)


def test_validation_errors_are_readable() -> None:
    errors = validation_errors({"irVersion": "9", "image": {}, "designTokens": {}, "sections": []})
    assert any(error.startswith("irVersion") for error in errors)


def test_coordinates_and_names() -> None:
    box = {"x": 500, "y": 100, "width": 250, "height": 50}
    assert to_page_box(box, "per_mille", (0, 0), (1920, 4000)).as_dict() == {
        "x": 960,
        "y": 400,
        "width": 480,
        "height": 200,
    }
    used: set[str] = set()
    assert [unique_name(n, used) for n in ("breadcrumb", "hero", "hero")] == [
        "breadcrumb-section",
        "hero",
        "hero-2",
    ]


def test_free_providers_are_allowed_in_development() -> None:
    assert_provider_allowed(_settings(AI_PROVIDER="gemini"))


@pytest.mark.parametrize("provider", ["gemini", "claude", "fake"])
def test_production_requires_a_paid_plan(provider: str) -> None:
    with pytest.raises(ProviderError):
        assert_provider_allowed(_settings(APP_ENV="production", AI_PROVIDER=provider))


def test_production_accepts_a_confirmed_paid_plan_or_a_local_model() -> None:
    assert_provider_allowed(
        _settings(APP_ENV="production", AI_PROVIDER="claude", AI_PAID_PLAN="true")
    )
    assert_provider_allowed(_settings(APP_ENV="production", AI_PROVIDER="ollama"))


def test_build_detector_uses_the_configured_provider() -> None:
    detector = build_detector(_settings(AI_PROVIDER="fake"), FakeRedis())
    assert detector.provider.name == "fake"


class PickyProvider(FakeProvider):
    """Comme le fournisseur simulé, mais renvoie toujours un code refusé pour une section."""

    def __init__(self, refused: str) -> None:
        self.refused = refused

    def complete(self, request: VisionRequest) -> VisionResult:
        if request.task == "generate" and request.context["name"] == self.refused:
            css = f".{self.refused} {{ color: #ff0000; }}"
            html = f'<section class="{self.refused}"></section>'
            return VisionResult(json.dumps({"html": html, "css": css}), Usage(), self.model)
        return super().complete(request)


def _ir(data: bytes) -> dict[str, Any]:
    ir: dict[str, Any] = json.loads(Detector(FakeProvider(), max_calls=3).detect(data).ir_json)
    return ir


def test_generator_produces_one_component_per_section_with_progress() -> None:
    data = image_bytes(800, 600)
    steps: list[tuple[int, int]] = []
    result = Generator(FakeProvider(), max_calls=40).generate(
        _ir(data), data, lambda i, n: steps.append((i, n))
    )
    assert [c.name for c in result.components] == ["header", "hero", "product-list", "footer"]
    assert steps == [(0, 4), (1, 4), (2, 4), (3, 4)]
    assert "--color-primary" in result.tokens_css and "var(--font-body)" in result.main_css
    assert "assets/images/header-1.png" in result.assets


def _ir_with_cart(data: bytes, *, header_has_cart_icon: bool) -> dict[str, Any]:
    ir = _ir(data)
    header = ir["sections"][0]
    if header_has_cart_icon:
        header["children"].append({"type": "icon", "label": "cart"})
    cart = ir["sections"][1]
    cart["name"] = "cart"
    cart["category"] = "cart"
    return ir


def test_header_cart_icon_opens_the_generated_cart_modal() -> None:
    data = image_bytes(800, 600)
    result = Generator(FakeProvider(), max_calls=40).generate(
        _ir_with_cart(data, header_has_cart_icon=True), data, lambda i, n: None
    )
    components = {component.name: component for component in result.components}
    assert 'data-bs-toggle="modal"' in components["header"].html
    assert 'data-bs-target="#cart-modal"' in components["header"].html
    assert 'class="cart modal fade"' in components["cart"].html
    assert 'id="cart-modal"' in components["cart"].html


def test_header_cart_icon_is_not_a_modal_trigger_without_a_cart_section() -> None:
    data = image_bytes(800, 600)
    ir = _ir(data)
    ir["sections"][0]["children"].append({"type": "icon", "label": "cart"})
    result = Generator(FakeProvider(), max_calls=40).generate(ir, data, lambda i, n: None)
    header = next(component for component in result.components if component.name == "header")
    assert "data-bs-toggle" not in header.html
    assert "data-bs-target" not in header.html


def test_header_without_cart_icon_does_not_open_an_existing_cart_modal() -> None:
    data = image_bytes(800, 600)
    result = Generator(FakeProvider(), max_calls=40).generate(
        _ir_with_cart(data, header_has_cart_icon=False), data, lambda i, n: None
    )
    components = {component.name: component for component in result.components}
    assert "data-bs-toggle" not in components["header"].html
    assert 'id="cart-modal"' in components["cart"].html


def test_a_refused_component_does_not_stop_the_others() -> None:
    data = image_bytes(800, 600)
    result = Generator(PickyProvider("hero"), max_calls=40).generate(
        _ir(data), data, lambda i, n: None
    )
    assert result.failed == ["hero"]
    assert [c.name for c in result.components] == ["header", "product-list", "footer"]
    readme = build_readme(result)
    assert "Composants non générés" in readme and "`hero`" in readme


def test_generation_budget_marks_remaining_sections_as_failed() -> None:
    data = image_bytes(800, 600)
    # 1 appel pour le header, puis 3 appels refusés pour le hero : budget de 4 épuisé.
    result = Generator(PickyProvider("hero"), max_calls=4).generate(
        _ir(data), data, lambda i, n: None
    )
    assert [c.name for c in result.components] == ["header"]
    assert result.failed == ["hero", "product-list", "footer"]


def test_zip_follows_the_spec_structure() -> None:
    data = image_bytes(800, 600)
    result = Generator(FakeProvider(), max_calls=40).generate(_ir(data), data, lambda i, n: None)
    with zipfile.ZipFile(io.BytesIO(build_zip(result))) as archive:
        names = set(archive.namelist())
        index = archive.read("site/index.html").decode()
    assert {
        "site/index.html",
        "site/README.md",
        "site/css/tokens.css",
        "site/css/main.css",
    } <= names
    assert {
        f"site/components/{n}.html" for n in ("header", "hero", "product-list", "footer")
    } <= names
    assert "bootstrap@5.3.9" in index and 'integrity="sha384-' in index
    assert index.index("<main>") < index.index('class="hero') < index.index("</main>")
