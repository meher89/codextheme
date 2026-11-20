"""Mode composants : détection d'une page assemblée à partir d'images de composants.

Les sections sont connues d'avance (type et nom choisis par le client) : l'IA ne découpe rien.
Un appel par composant relève ses éléments (textes, images, icônes Bootstrap Icons) et ses
design tokens ; les couleurs sont ensuite remplacées par celles mesurées dans les pixels.
"""

import io
import json
from dataclasses import dataclass, field
from typing import Any

from app.llm.calls import CallBudget, CallRecord, call_validated
from app.llm.compose import Composite, PlacedComponent
from app.llm.detect import DetectionResult, to_page_box
from app.llm.images import model_scale, to_model_input
from app.llm.limits import DetectionCache, RateLimiter
from app.llm.palette import dominant_colors, snap_colors
from app.llm.prompts import load_prompt
from app.llm.schema import analysis_schema, validation_errors
from app.llm.vision import VisionProvider, VisionRequest
from app.models.ir import IrDocument

PROMPT_VERSION = "analyze.v1"
TOKEN_GROUPS = ("colors", "fonts", "fontSizes", "spacings", "radii")
# Limites du schéma de l'IR pour chaque groupe de design tokens.
TOKEN_LIMITS = {"colors": 64, "fonts": 8, "fontSizes": 32, "spacings": 32, "radii": 16}

_COORDINATES = {
    "pixels": "Donne chaque `bbox` en pixels de cette image : `x`, `y` = coin haut gauche, "
    "`width`, `height` = taille.",
    "per_mille": "Donne chaque `bbox` sur une échelle de 0 à 1000 (0 = bord gauche ou haut, "
    "1000 = bord droit ou bas) : `x`, `y` = coin haut gauche, `width`, `height` = taille.",
}


@dataclass
class _Totals:
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    tokens: dict[str, list[dict[str, Any]]] = field(
        default_factory=lambda: {group: [] for group in TOKEN_GROUPS}
    )

    def add(self, record: CallRecord) -> None:
        self.input_tokens += record.input_tokens
        self.output_tokens += record.output_tokens
        self.cost_usd += record.cost_usd or 0.0

    def merge_tokens(self, tokens: dict[str, Any]) -> None:
        """Réunit les tokens des composants : le premier qui définit un nom l'emporte."""
        for group in TOKEN_GROUPS:
            names = {token["name"] for token in self.tokens[group]}
            for token in tokens.get(group, []):
                if token["name"] not in names and len(self.tokens[group]) < TOKEN_LIMITS[group]:
                    self.tokens[group].append(token)
                    names.add(token["name"])


def _section(
    index: int, component: PlacedComponent, children: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "id": f"{index + 1}-{component.name}"[:64],
        "name": component.name,
        "category": component.category,
        "bbox": component.box.as_dict(),
        "confidence": 1.0,
        # Zone définie par le client (il a choisi le type et fourni l'image), pas par l'IA.
        "source": "user",
        "children": children,
    }


class ComponentAnalyzer:
    def __init__(
        self,
        provider: VisionProvider,
        *,
        max_calls_per_component: int,
        limiter: RateLimiter | None = None,
        cache: DetectionCache | None = None,
    ) -> None:
        self.provider = provider
        self._max_calls_per_component = max_calls_per_component
        self._limiter = limiter
        self._cache = cache

    def analyze(self, composite: Composite, kinds: list[str]) -> DetectionResult:
        budget = CallBudget(self._max_calls_per_component * len(composite.components))
        totals = _Totals()
        sections = []
        for index, (component, kind) in enumerate(zip(composite.components, kinds, strict=True)):
            analysis = self._analyze_one(component, kind, composite, budget, totals)
            children = [self._to_page(child, component) for child in analysis["children"]]
            sections.append(_section(index, component, children))
            totals.merge_tokens(analysis["designTokens"])

        ir = {
            "irVersion": "0.1.0",
            "image": {
                "width": composite.image.width,
                "height": composite.image.height,
                "originalWidth": composite.original_size[0],
                "originalHeight": composite.original_size[1],
            },
            # Couleurs exactes : celles réellement présentes dans les pixels (CLAUDE.md).
            "designTokens": snap_colors(totals.tokens, dominant_colors(composite.image)),
            "sections": sections,
        }
        document = IrDocument.model_validate(ir)
        ir_json = json.dumps(
            document.model_dump(mode="json", exclude_none=True), ensure_ascii=False
        )
        return DetectionResult(
            ir_json,
            PROMPT_VERSION,
            totals.input_tokens,
            totals.output_tokens,
            totals.cost_usd,
            False,
        )

    def _analyze_one(
        self,
        component: PlacedComponent,
        kind: str,
        composite: Composite,
        budget: CallBudget,
        totals: _Totals,
    ) -> dict[str, Any]:
        provider = self.provider
        image = component.image
        cache_key = DetectionCache.key(_png(image), provider.name, provider.model, PROMPT_VERSION)
        cached = self._cache.get(cache_key) if self._cache else None
        if cached is not None:
            result: dict[str, Any] = json.loads(cached)
            return result

        scale = model_scale(image.width, image.height, provider.max_long_edge, provider.max_pixels)
        model_image = to_model_input(image, scale)
        sent = (model_image.width, model_image.height)
        prompt = load_prompt(PROMPT_VERSION)
        request = VisionRequest(
            task="analyze",
            system=prompt.system,
            prompt=prompt.render_user(
                name=component.name,
                kind=kind,
                width=str(sent[0]),
                height=str(sent[1]),
                coordinates=_COORDINATES[provider.coordinate_space],
            ),
            images=[model_image],
            schema=analysis_schema(),
        )

        def before_call() -> None:
            budget.spend()
            if self._limiter:
                self._limiter.acquire()

        def convert(raw: Any) -> tuple[dict[str, Any], list[str]]:
            children = [
                self._to_component(child, sent, (image.width, image.height))
                for child in raw["children"]
            ]
            analysis = {"children": children, "designTokens": raw["designTokens"]}
            check = {
                "irVersion": "0.1.0",
                "image": {
                    "width": composite.image.width,
                    "height": composite.image.height,
                    "originalWidth": composite.original_size[0],
                    "originalHeight": composite.original_size[1],
                },
                "designTokens": raw["designTokens"],
                "sections": [
                    _section(0, component, [self._to_page(c, component) for c in children])
                ],
            }
            return analysis, validation_errors(check)

        analysis, record = call_validated(
            provider,
            request,
            convert,
            label=f"{component.name} : analyse",
            prompt_version=PROMPT_VERSION,
            before_call=before_call,
        )
        totals.add(record)
        if self._cache:
            self._cache.put(cache_key, json.dumps(analysis, ensure_ascii=False))
        return analysis

    def _to_component(
        self, child: dict[str, Any], sent: tuple[int, int], size: tuple[int, int]
    ) -> dict[str, Any]:
        """Rectangle du modèle → pixels de l'image du composant (normalisée)."""
        converted = {key: value for key, value in child.items() if value is not None}
        if "bbox" in converted:
            box = to_page_box(converted["bbox"], self.provider.coordinate_space, sent, size)
            converted["bbox"] = box.as_dict()
        return converted

    @staticmethod
    def _to_page(child: dict[str, Any], component: PlacedComponent) -> dict[str, Any]:
        """Pixels du composant → pixels de l'image assemblée (décalage vertical)."""
        if "bbox" not in child:
            return child
        box = child["bbox"]
        return {**child, "bbox": {**box, "y": box["y"] + component.box.y}}


def _png(image: Any) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
