"""Job 1 : détection des sections (SPEC § 2, étape 2). Version intégrée du prototype spike/.

Image → modèle de vision (prompt versionné) → JSON validé par le schéma (2 relances au plus)
→ rectangles recalés avec OpenCV → IR. Le tout sous un budget d'appels, derrière le limiteur
de débit Redis, avec un cache par hash d'image.
"""

import json
from dataclasses import dataclass
from typing import Any

from PIL import Image

from app.llm.calls import CallBudget, CallRecord, call_validated
from app.llm.images import Box, clamp, model_scale, normalize, to_model_input
from app.llm.limits import DetectionCache, RateLimiter
from app.llm.palette import dominant_colors, snap_colors
from app.llm.prompts import load_prompt
from app.llm.schema import detection_schema, validation_errors
from app.llm.snap import edge_maps, snap_box
from app.llm.vision import CoordinateSpace, VisionProvider, VisionRequest
from app.models.ir import IrDocument

PROMPT_VERSION = "detect.v2"

_COORDINATES = {
    "pixels": "Donne chaque `bbox` en pixels de cette image : `x`, `y` = coin haut gauche, "
    "`width`, `height` = taille.",
    "per_mille": "Donne chaque `bbox` sur une échelle de 0 à 1000 (0 = bord gauche ou haut, "
    "1000 = bord droit ou bas) : `x`, `y` = coin haut gauche, `width`, `height` = taille, "
    "sur la même échelle.",
}

# Noms de composants Bootstrap 5.3 : une section qui porterait ce nom recevrait aussi les styles
# de Bootstrap (ex. `.breadcrumb` est un conteneur flex). On les suffixe donc avec « -section ».
BOOTSTRAP_RESERVED_NAMES = {
    "accordion",
    "alert",
    "badge",
    "breadcrumb",
    "btn",
    "card",
    "carousel",
    "collapse",
    "container",
    "dropdown",
    "figure",
    "list-group",
    "modal",
    "nav",
    "navbar",
    "offcanvas",
    "pagination",
    "placeholder",
    "popover",
    "progress",
    "row",
    "spinner",
    "table",
    "toast",
    "tooltip",
}


@dataclass(frozen=True)
class DetectionResult:
    ir_json: str
    prompt_version: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    from_cache: bool


def to_page_box(
    raw: dict[str, Any], space: CoordinateSpace, sent: tuple[int, int], page: tuple[int, int]
) -> Box:
    """Convertit un rectangle du modèle en pixels de l'image normalisée."""
    sent_width, sent_height = sent
    page_width, page_height = page
    if space == "per_mille":
        scale_x, scale_y = page_width / 1000, page_height / 1000
    else:
        scale_x, scale_y = page_width / sent_width, page_height / sent_height
    box = Box(
        round(raw["x"] * scale_x),
        round(raw["y"] * scale_y),
        max(1, round(raw["width"] * scale_x)),
        max(1, round(raw["height"] * scale_y)),
    )
    return clamp(box, page_width, page_height)


def unique_name(name: str, used: set[str]) -> str:
    if name in BOOTSTRAP_RESERVED_NAMES:
        name = f"{name}-section"
    candidate, index = name, 2
    while candidate in used:
        candidate = f"{name}-{index}"
        index += 1
    used.add(candidate)
    return candidate


def _convert_child(
    child: dict[str, Any], space: CoordinateSpace, sent: tuple[int, int], page: tuple[int, int]
) -> dict[str, Any]:
    converted = {key: value for key, value in child.items() if value is not None}
    if "bbox" in converted:
        converted["bbox"] = to_page_box(converted["bbox"], space, sent, page).as_dict()
    return converted


def build_ir(
    raw: dict[str, Any],
    space: CoordinateSpace,
    sent: tuple[int, int],
    page: tuple[int, int],
    original: tuple[int, int],
) -> dict[str, Any]:
    used: set[str] = set()
    sections = []
    for index, section in enumerate(sorted(raw["sections"], key=lambda s: s["bbox"]["y"])):
        name = unique_name(section["name"], used)
        sections.append(
            {
                "id": f"{index + 1}-{name}"[:64],
                "name": name,
                "category": section["category"],
                "bbox": to_page_box(section["bbox"], space, sent, page).as_dict(),
                "confidence": section["confidence"],
                "source": "ai",
                "children": [
                    _convert_child(c, space, sent, page) for c in section.get("children", [])
                ],
            }
        )
    return {
        "irVersion": "0.1.0",
        "image": {
            "width": page[0],
            "height": page[1],
            "originalWidth": original[0],
            "originalHeight": original[1],
        },
        "designTokens": raw["designTokens"],
        "sections": sections,
    }


def snap_sections(ir: dict[str, Any], image: Image.Image) -> None:
    """Recale chaque section sur les vrais bords de l'image (OpenCV)."""
    maps = edge_maps(image)
    for section in ir["sections"]:
        section["bbox"] = snap_box(maps, Box.from_dict(section["bbox"])).as_dict()


class Detector:
    def __init__(
        self,
        provider: VisionProvider,
        *,
        max_calls: int,
        limiter: RateLimiter | None = None,
        cache: DetectionCache | None = None,
    ) -> None:
        self.provider = provider
        self._max_calls = max_calls
        self._limiter = limiter
        self._cache = cache

    def detect(self, data: bytes) -> DetectionResult:
        cache_key = DetectionCache.key(
            data, self.provider.name, self.provider.model, PROMPT_VERSION
        )
        cached = self._cache.get(cache_key) if self._cache else None
        if cached is not None:
            return DetectionResult(cached, PROMPT_VERSION, 0, 0, 0.0, from_cache=True)

        ir, record = self._call_model(data)
        ir_json = json.dumps(ir, ensure_ascii=False)
        if self._cache:
            self._cache.put(cache_key, ir_json)
        return DetectionResult(
            ir_json,
            PROMPT_VERSION,
            record.input_tokens,
            record.output_tokens,
            record.cost_usd or 0.0,
            from_cache=False,
        )

    def _call_model(self, data: bytes) -> tuple[dict[str, Any], CallRecord]:
        image, original = normalize(data)
        provider = self.provider
        scale = model_scale(image.width, image.height, provider.max_long_edge, provider.max_pixels)
        model_image = to_model_input(image, scale)
        sent = (model_image.width, model_image.height)
        prompt = load_prompt(PROMPT_VERSION)
        request = VisionRequest(
            task="detect",
            system=prompt.system,
            prompt=prompt.render_user(
                width=str(sent[0]),
                height=str(sent[1]),
                coordinates=_COORDINATES[provider.coordinate_space],
            ),
            images=[model_image],
            schema=detection_schema(),
        )
        budget = CallBudget(self._max_calls)

        def before_call() -> None:
            budget.spend()
            if self._limiter:
                self._limiter.acquire()

        def convert(raw: Any) -> tuple[dict[str, Any], list[str]]:
            ir = build_ir(raw, provider.coordinate_space, sent, image.size, original)
            return ir, validation_errors(ir)

        ir, record = call_validated(
            provider,
            request,
            convert,
            label="détection",
            prompt_version=PROMPT_VERSION,
            before_call=before_call,
        )
        snap_sections(ir, image)
        # Couleurs exactes : celles réellement présentes dans les pixels (CLAUDE.md).
        ir["designTokens"] = snap_colors(ir["designTokens"], dominant_colors(image))
        # Validation finale après recalage, puis sérialisation sans champs vides (format Zod/web).
        document = IrDocument.model_validate(ir)
        return document.model_dump(mode="json", exclude_none=True), record
