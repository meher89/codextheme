"""Mode « composants séparés » : assemblage, couleurs exactes, analyse, icônes, pipeline."""

import io
import json
import zipfile

from PIL import Image

from app.keys import composite_key, is_composite, project_dir
from app.llm.analyze import ComponentAnalyzer
from app.llm.checks import check_component
from app.llm.compose import MAX_COMPOSITE_HEIGHT, CompositeTooLargeError, compose
from app.llm.palette import dominant_colors, snap_colors
from app.llm.providers.fake import FakeProvider
from app.models.ir import IrDocument
from app.models.worker import JobCallback
from app.pipeline import run_job
from app.storage import S3Storage
from tests.conftest import PROJECT_ID, USER_ID, image_bytes, job_request
from tests.test_pipeline import ENGINES, Recorder

FOLDER = f"users/{USER_ID}/projects/{PROJECT_ID}"


def _solid(width: int, height: int, color: tuple[int, int, int]) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buffer, format="PNG")
    return buffer.getvalue()


def test_compose_stacks_components_and_knows_their_boxes() -> None:
    composite = compose(
        [
            ("header", "header", _solid(1920, 120, (30, 30, 30))),
            ("carousel", "banner", _solid(3840, 1000, (200, 30, 30))),
        ]
    )
    assert composite.image.size == (1920, 120 + 500)
    assert [c.box.as_dict() for c in composite.components] == [
        {"x": 0, "y": 0, "width": 1920, "height": 120},
        {"x": 0, "y": 120, "width": 1920, "height": 500},
    ]


def test_compose_refuses_a_too_tall_page() -> None:
    tall = _solid(100, 3000, (0, 0, 0))
    count = MAX_COMPOSITE_HEIGHT // 3000 + 1
    try:
        compose([(f"c{i}", "custom", tall) for i in range(count)])
    except CompositeTooLargeError:
        return
    raise AssertionError("une page trop haute aurait dû être refusée")


def test_colors_are_snapped_to_the_real_pixels() -> None:
    image = Image.new("RGB", (100, 100), (13, 110, 253))
    tokens = {
        "colors": [
            {"name": "color-primary", "value": "#1070F0"},
            {"name": "color-accent", "value": "#ff00ff"},
        ]
    }
    snapped = snap_colors(tokens, dominant_colors(image))
    assert snapped["colors"][0]["value"] == "#0d6efd"
    assert snapped["colors"][1]["value"] == "#ff00ff", "trop loin de toute couleur mesurée"


def test_analyzer_builds_an_ir_with_user_sections_and_icons() -> None:
    composite = compose(
        [
            ("header", "header", image_bytes(1920, 120)),
            ("panier-mobile", "custom", image_bytes(800, 400)),
        ]
    )
    result = ComponentAnalyzer(FakeProvider(), max_calls_per_component=3).analyze(
        composite, ["header", "other"]
    )
    ir = IrDocument.model_validate(json.loads(result.ir_json))
    assert [(s.name, s.category, s.source) for s in ir.sections] == [
        ("header", "header", "user"),
        ("panier-mobile", "custom", "user"),
    ]
    icon = next(child for child in ir.sections[1].children if child.type == "icon")
    assert icon.label == "cart" and icon.bbox is not None and icon.bbox.y >= 120
    assert result.prompt_version == "analyze.v1"


def test_checks_reject_unknown_bootstrap_icons() -> None:
    html = '<section class="hero"><i class="bi bi-cart" aria-hidden="true"></i></section>'
    assert check_component("hero", html, "", set(), set()) == []
    wrong = html.replace("bi-cart", "bi-panier")
    assert any("bi-panier" in error for error in check_component("hero", wrong, "", set(), set()))


def test_checks_enforce_the_cart_modal_contract() -> None:
    header = (
        '<header class="header"><button type="button" data-bs-toggle="modal" '
        'data-bs-target="#cart-modal"><i class="bi bi-cart"></i></button></header>'
    )
    assert (
        check_component("header", header, "", set(), set(), cart_trigger_target="#cart-modal") == []
    )
    assert check_component(
        "header",
        header.replace(' data-bs-target="#cart-modal"', ""),
        "",
        set(),
        set(),
        cart_trigger_target="#cart-modal",
    )

    cart = (
        '<div class="cart modal fade" id="cart-modal">'
        '<div class="modal-dialog"><div class="modal-content"></div></div></div>'
    )
    assert check_component("cart", cart, "", set(), set(), cart_modal_id="cart-modal") == []
    assert check_component(
        "cart",
        cart.replace(' id="cart-modal"', ""),
        "",
        set(),
        set(),
        cart_modal_id="cart-modal",
    )


def test_keys_accept_component_images_and_the_composite() -> None:
    assert project_dir(f"{FOLDER}/images/3.webp") == FOLDER
    assert composite_key(f"{FOLDER}/images/0.png") == f"{FOLDER}/composite.png"
    assert is_composite(f"{FOLDER}/composite.png")


def _put_components(storage: S3Storage) -> str:
    components = []
    for position, (name, category, kind, size) in enumerate(
        [
            ("header", "header", "header", (1920, 120)),
            ("carousel", "banner", "carousel", (1920, 600)),
        ]
    ):
        key = f"{FOLDER}/images/{position}.png"
        storage.write(key, image_bytes(*size), "image/png")
        components.append(
            {
                "position": position,
                "kind": kind,
                "name": name,
                "category": category,
                "imageKey": key,
            }
        )
    manifest_key = f"{FOLDER}/manifest.json"
    storage.write(manifest_key, json.dumps({"components": components}).encode(), "application/json")
    return manifest_key


def test_components_project_end_to_end(storage: S3Storage) -> None:
    manifest_key = _put_components(storage)
    detection = job_request(image_key=f"{FOLDER}/images/0.png")
    detection = detection.model_copy(update={"manifestKey": manifest_key})
    notify = Recorder()
    run_job(detection, storage, notify, ENGINES)

    final: JobCallback = notify.events[-1]
    assert final.event == "succeeded" and final.resultKey is not None
    ir_json = storage.read(final.resultKey, 1_000_000)
    with Image.open(io.BytesIO(storage.read(f"{FOLDER}/composite.png", 10_000_000))) as composite:
        assert composite.size == (1920, 720)

    ir_key = f"{FOLDER}/jobs/input/ir.json"
    storage.write(ir_key, ir_json, "application/json")
    generation = job_request("generation", image_key=f"{FOLDER}/composite.png", ir_key=ir_key)
    notify = Recorder()
    run_job(generation, storage, notify, ENGINES)

    final = notify.events[-1]
    assert final.event == "succeeded" and final.resultKey is not None
    with zipfile.ZipFile(io.BytesIO(storage.read(final.resultKey, 5_000_000))) as archive:
        names = set(archive.namelist())
        index = archive.read("site/index.html").decode()
    assert {"site/components/header.html", "site/components/carousel.html"} <= names
    assert "bootstrap-icons@1.13.2" in index and "bi bi-cart" in index


def test_manifest_outside_the_project_is_refused(storage: S3Storage) -> None:
    request = job_request(image_key=f"{FOLDER}/images/0.png").model_copy(
        update={"manifestKey": "users/autre/projects/x/manifest.json"}
    )
    notify = Recorder()
    run_job(request, storage, notify, ENGINES)
    final = notify.events[-1]
    assert (
        final.event == "failed" and final.error is not None and final.error.code == "internal_error"
    )


def test_dominant_colors_handles_tiny_and_flat_images() -> None:
    assert dominant_colors(Image.new("RGB", (1, 1), (10, 20, 30))) == [(10, 20, 30)]
    two = Image.new("RGB", (10, 10), (255, 255, 255))
    two.paste((0, 0, 0), (0, 0, 10, 3))
    assert dominant_colors(two) == [(255, 255, 255), (0, 0, 0)]


def test_dominant_colors_on_a_rich_image_returns_the_palette_size() -> None:
    import numpy as np

    rng = np.random.default_rng(0)
    noisy = Image.fromarray(rng.integers(0, 255, (60, 60, 3), dtype=np.uint8))
    assert len(dominant_colors(noisy, count=5)) == 5
