import json

import pytest

from common.ir import detection_schema, validation_errors
from common.prompts import load_prompt
from common.providers.fake import FakeProvider
from common.vision import ImageInput, VisionRequest
from detect import build_ir, to_page_box, unique_name
from tests.conftest import page_image


def _walk_keys(node: object) -> set[str]:
    if isinstance(node, dict):
        return set(node) | {key for value in node.values() for key in _walk_keys(value)}
    if isinstance(node, list):
        return {key for item in node for key in _walk_keys(item)}
    return set()


def test_detection_schema_is_derived_from_ir_without_server_fields() -> None:
    schema = detection_schema()
    section = schema["properties"]["sections"]["items"]
    assert "id" not in section["properties"] and "source" not in section["properties"]
    assert "header" in section["properties"]["category"]["enum"]
    assert not {"$ref", "pattern", "minimum", "maxItems"} & _walk_keys(schema)


def test_fake_detection_becomes_a_valid_ir() -> None:
    image = page_image()
    request = VisionRequest("detect", "", "", [ImageInput(b"", "image/jpeg", image.width, image.height)], {})
    raw = json.loads(FakeProvider().complete(request).text)
    ir = build_ir(raw, "pixels", image.size, image, image.size)
    assert validation_errors(ir) == []
    assert [s["source"] for s in ir["sections"]] == ["ai"] * 4


def test_validation_reports_readable_errors() -> None:
    image = page_image()
    raw = {
        "sections": [
            {
                "name": "Header Principal",
                "category": "navbar",
                "bbox": {"x": 0, "y": 0, "width": 100, "height": 100},
                "confidence": 2,
                "children": [],
            }
        ],
        "designTokens": {"colors": [], "fonts": [], "fontSizes": [], "spacings": [], "radii": []},
    }
    errors = validation_errors(build_ir(raw, "pixels", image.size, image, image.size))
    joined = "\n".join(errors)
    assert "category" in joined and "confidence" in joined and "name" in joined


def test_converts_per_mille_and_scaled_pixels_to_page_pixels() -> None:
    box = {"x": 500, "y": 100, "width": 250, "height": 50}
    assert to_page_box(box, "per_mille", (0, 0), (1920, 4000)).as_dict() == {
        "x": 960,
        "y": 400,
        "width": 480,
        "height": 200,
    }
    # Image envoyée réduite de moitié : les coordonnées doublent.
    assert to_page_box(box, "pixels", (960, 2000), (1920, 4000)).x == 1000


def test_clamps_boxes_overflowing_the_page() -> None:
    box = {"x": 1900, "y": -5, "width": 100, "height": 50}
    assert to_page_box(box, "pixels", (1920, 1000), (1920, 1000)).as_dict() == {
        "x": 1900,
        "y": 0,
        "width": 20,
        "height": 45,
    }


def test_unique_names() -> None:
    used: set[str] = set()
    assert [unique_name(n, used) for n in ("banner", "banner", "banner")] == [
        "banner",
        "banner-2",
        "banner-3",
    ]


def test_renames_sections_that_would_collide_with_bootstrap_classes() -> None:
    used: set[str] = set()
    assert [unique_name(n, used) for n in ("breadcrumb", "navbar", "hero", "breadcrumb")] == [
        "breadcrumb-section",
        "navbar-section",
        "hero",
        "breadcrumb-section-2",
    ]


@pytest.mark.parametrize("version", ["detect.v1", "generate.v1", "generate.v2"])
def test_prompts_have_system_and_user_parts(version: str) -> None:
    prompt = load_prompt(version)
    assert prompt.system and prompt.user
    assert "{{" not in prompt.system  # le prompt système reste identique : il peut être mis en cache


def test_missing_prompt_variable_is_an_error() -> None:
    with pytest.raises(KeyError):
        load_prompt("detect.v1").render_user(width="10")
