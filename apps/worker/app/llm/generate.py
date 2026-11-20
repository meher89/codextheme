"""Job 2 : génération du code, composant par composant (CLAUDE.md, règle 7). Version intégrée
du prototype spike/generate.py.

Pour chaque section : capture recadrée + description + tokens.css → HTML + CSS, vérifiés
automatiquement (2 relances au plus). Les logos et images sont recadrés depuis la capture.
Un composant refusé n'arrête pas le job : il est listé dans le README du ZIP.
"""

import io
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from PIL import Image

from app.llm.calls import (
    BudgetExceededError,
    CallBudget,
    CallFailedError,
    CallRecord,
    call_validated,
)
from app.llm.checks import check_component, token_names
from app.llm.formatting import format_code
from app.llm.images import Box, model_scale, normalize, to_model_input
from app.llm.limits import RateLimiter
from app.llm.prompts import load_prompt
from app.llm.vision import VisionProvider, VisionRequest

PROMPT_VERSION = "generate.v3"
# Les icônes ne sont pas recadrées : elles deviennent des Bootstrap Icons (prompt generate.v3).
IMAGE_ELEMENT_TYPES = {"logo", "image"}
MIN_ASSET_SIZE = 8

COMPONENT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["html", "css"],
    "properties": {
        "html": {"type": "string", "description": "Fragment HTML du composant (sans <html>)."},
        "css": {"type": "string", "description": "CSS du composant (classes BEM préfixées)."},
    },
}

Progress = Callable[[int, int], None]


@dataclass(frozen=True)
class Component:
    name: str
    category: str
    html: str
    css: str


@dataclass
class GenerationResult:
    tokens_css: str
    main_css: str
    components: list[Component] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    assets: dict[str, bytes] = field(default_factory=dict)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0

    def add_usage(self, record: CallRecord) -> None:
        self.input_tokens += record.input_tokens
        self.output_tokens += record.output_tokens
        self.cost_usd += record.cost_usd or 0.0


def tokens_css(tokens: dict[str, Any]) -> str:
    """tokens.css : uniquement les variables (couleurs, polices, tailles, espacements, arrondis)."""
    lines = [":root {"]
    lines += [f"  --{c['name']}: {c['value'].lower()};" for c in tokens["colors"]]
    lines += [f'  --{f["name"]}: "{f["family"]}", system-ui, sans-serif;' for f in tokens["fonts"]]
    for group in ("fontSizes", "spacings", "radii"):
        lines += [f"  --{t['name']}: {t['value']:g}px;" for t in tokens[group]]
    lines.append("}")
    return "\n".join(lines) + "\n"


def main_css(tokens: dict[str, Any]) -> str:
    """main.css : styles de base de la page, uniquement à partir des variables de tokens.css."""
    names = {t["name"] for group in tokens.values() for t in group}
    rules = [
        f"  {prop}: var(--{name});"
        for prop, name in (
            ("font-family", "font-body"),
            ("color", "color-text"),
            ("background-color", "color-background"),
        )
        if name in names
    ]
    return "body {\n" + "\n".join(rules) + "\n}\n" if rules else ""


def _png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def extract_assets(
    section: dict[str, Any], image: Image.Image
) -> list[tuple[str, str, str, bytes]]:
    """Recadre logos et images depuis la capture : (chemin, type, texte alternatif, PNG)."""
    assets = []
    children = [c for c in section["children"] if c["type"] in IMAGE_ELEMENT_TYPES and "bbox" in c]
    for index, child in enumerate(children, start=1):
        box = Box.from_dict(child["bbox"])
        if box.width < MIN_ASSET_SIZE or box.height < MIN_ASSET_SIZE:
            continue
        path = f"assets/images/{section['name']}-{index}.png"
        alt = child.get("label") or child.get("text") or child["type"]
        cropped = image.crop((box.x, box.y, box.right, box.bottom))
        assets.append((path, child["type"], alt, _png(cropped)))
    return assets


def describe_children(section: dict[str, Any]) -> str:
    lines = []
    for child in section["children"][:30]:
        details = " — ".join(v for v in (child.get("text"), child.get("label")) if v)
        lines.append(f"- {child['type']}" + (f" : {details[:200]}" if details else ""))
    return "\n".join(lines) or "(aucun)"


class Generator:
    def __init__(
        self, provider: VisionProvider, *, max_calls: int, limiter: RateLimiter | None = None
    ) -> None:
        self.provider = provider
        self._max_calls = max_calls
        self._limiter = limiter

    def generate(
        self, ir: dict[str, Any], image_data: bytes, progress: Progress
    ) -> GenerationResult:
        image, _ = normalize(image_data)
        result = GenerationResult(tokens_css(ir["designTokens"]), main_css(ir["designTokens"]))
        tokens = token_names(result.tokens_css)
        budget = CallBudget(self._max_calls)
        sections = ir["sections"]
        for index, section in enumerate(sections):
            progress(index, len(sections))
            try:
                self._generate_one(section, image, result, tokens, budget)
            except BudgetExceededError:
                result.failed += [s["name"] for s in sections[index:]]
                if not result.components:
                    raise
                break
        return result

    def _generate_one(
        self,
        section: dict[str, Any],
        image: Image.Image,
        result: GenerationResult,
        tokens: set[str],
        budget: CallBudget,
    ) -> None:
        box = Box.from_dict(section["bbox"])
        section_image = image.crop((box.x, box.y, box.right, box.bottom))
        scale = model_scale(
            box.width, box.height, self.provider.max_long_edge, self.provider.max_pixels
        )
        assets = extract_assets(section, image)
        asset_lines = "\n".join(f"- `{path}` ({kind}) : {alt}" for path, kind, alt, _ in assets)
        prompt = load_prompt(PROMPT_VERSION)
        request = VisionRequest(
            task="generate",
            system=prompt.system,
            prompt=prompt.render_user(
                name=section["name"],
                category=section["category"],
                width=str(box.width),
                height=str(box.height),
                children=describe_children(section),
                assets=asset_lines or "(aucune)",
                tokens=result.tokens_css,
            ),
            images=[to_model_input(section_image, scale)],
            schema=COMPONENT_SCHEMA,
            context={
                "name": section["name"],
                "assets": [{"src": path, "alt": alt} for path, _, alt, _ in assets],
            },
        )
        allowed = {path for path, _, _, _ in assets}

        def before_call() -> None:
            budget.spend()
            if self._limiter:
                self._limiter.acquire()

        def convert(raw: Any) -> tuple[dict[str, str], list[str]]:
            code = {"html": str(raw["html"]), "css": str(raw["css"])}
            return code, check_component(
                section["name"], code["html"], code["css"], allowed, tokens
            )

        try:
            code, record = call_validated(
                self.provider,
                request,
                convert,
                label=f"{section['name']} : génération",
                prompt_version=PROMPT_VERSION,
                before_call=before_call,
            )
        except CallFailedError as error:
            result.add_usage(error.record)
            result.failed.append(section["name"])
            return
        result.add_usage(record)
        result.assets.update({path: data for path, _, _, data in assets})
        result.components.append(
            Component(
                section["name"],
                section["category"],
                format_code(code["html"], f"{section['name']}.html"),
                format_code(code["css"], f"{section['name']}.css"),
            )
        )
