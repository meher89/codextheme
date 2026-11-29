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

PROMPT_VERSION = "generate.v4"
# Les icônes ne sont pas recadrées : elles deviennent des Bootstrap Icons (prompt generate.v4).
IMAGE_ELEMENT_TYPES = {"logo", "image"}
MIN_ASSET_SIZE = 8
CART_ICON_PREFIXES = ("cart", "basket", "bag")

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


def _has_cart_icon(section: dict[str, Any]) -> bool:
    return any(
        child.get("type") == "icon"
        and str(child.get("label", "")).lower().startswith(CART_ICON_PREFIXES)
        for child in section["children"]
    )


def _interaction(
    section: dict[str, Any], sections: list[dict[str, Any]]
) -> tuple[str, str | None, str | None]:
    cart = next((item for item in sections if item["category"] == "cart"), None)
    trigger_target = (
        f"#{cart['name']}-modal"
        if cart and section["category"] == "header" and _has_cart_icon(section)
        else None
    )
    modal_id = f"{section['name']}-modal" if section["category"] == "cart" else None
    if trigger_target:
        instruction = (
            "L’icône panier de cet en-tête ouvre la section panier dans une modal Bootstrap. "
            "Place l’icône dans un bouton ou un lien accessible avec "
            f'`data-bs-toggle="modal"` et `data-bs-target="{trigger_target}"`.'
        )
    elif modal_id:
        instruction = (
            "Ce composant panier est le contenu d’une modal Bootstrap. Son élément racine doit "
            f"avoir les classes `{section['name']} modal fade`, l’id `{modal_id}` et contenir "
            "la structure `modal-dialog` puis `modal-content`, avec un bouton de fermeture "
            '`data-bs-dismiss="modal"`.'
        )
    else:
        instruction = "Aucune interaction entre composants n’est requise."
    return instruction, trigger_target, modal_id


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
                self._generate_one(section, sections, image, result, tokens, budget)
            except BudgetExceededError:
                result.failed += [s["name"] for s in sections[index:]]
                if not result.components:
                    raise
                break
        return result

    def _generate_one(
        self,
        section: dict[str, Any],
        sections: list[dict[str, Any]],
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
        interaction, cart_trigger_target, cart_modal_id = _interaction(section, sections)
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
                interaction=interaction,
            ),
            images=[to_model_input(section_image, scale)],
            schema=COMPONENT_SCHEMA,
            context={
                "name": section["name"],
                "assets": [{"src": path, "alt": alt} for path, _, alt, _ in assets],
                "cart_trigger_target": cart_trigger_target,
                "cart_modal_id": cart_modal_id,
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
                section["name"],
                code["html"],
                code["css"],
                allowed,
                tokens,
                cart_trigger_target=cart_trigger_target,
                cart_modal_id=cart_modal_id,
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
