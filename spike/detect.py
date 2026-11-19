"""Détection des sections d'une capture (Job 1 du produit, version prototype).

Usage :
    uv run python detect.py                       # toutes les images de spike/samples/
    uv run python detect.py samples/accueil.png   # une seule image

Résultats dans spike/output/<image>/ :
    ir.json          l'IR validée (format central du produit)
    overlay.png      la capture avec les rectangles (fin = modèle, épais = recalé OpenCV)
    detection.json   les mesures : temps, tokens, coût, relances, rectangles avant/après
"""

import sys
from pathlib import Path
from typing import Any

from PIL import Image

from common.calls import CallFailedError, call_validated
from common.config import OUTPUT_DIR, SAMPLES_DIR, get_settings
from common.console import use_utf8_output
from common.images import Box, clamp, load_normalized, model_scale, to_model_input
from common.ir import detection_schema, validation_errors
from common.output import read_json, write_json
from common.overlay import draw_overlay
from common.prompts import load_prompt
from common.providers import get_provider
from common.snap import edge_maps, iou, snap_box
from common.vision import CoordinateSpace, ProviderError, VisionProvider, VisionRequest

PROMPT_VERSION = "detect.v1"
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}

_COORDINATES = {
    "pixels": "Donne chaque `bbox` en pixels de cette image : `x`, `y` = coin haut gauche, "
    "`width`, `height` = taille.",
    "per_mille": "Donne chaque `bbox` sur une échelle de 0 à 1000 (0 = bord gauche ou haut, "
    "1000 = bord droit ou bas) : `x`, `y` = coin haut gauche, `width`, `height` = taille, "
    "sur la même échelle.",
}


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


def unique_name(name: str, used: set[str]) -> str:
    if name in BOOTSTRAP_RESERVED_NAMES:
        name = f"{name}-section"
    candidate, index = name, 2
    while candidate in used:
        candidate = f"{name}-{index}"
        index += 1
    used.add(candidate)
    return candidate


def build_ir(
    raw: dict[str, Any],
    space: CoordinateSpace,
    sent: tuple[int, int],
    image: Image.Image,
    original: tuple[int, int],
) -> dict[str, Any]:
    page = (image.width, image.height)
    used: set[str] = set()
    sections = []
    for index, section in enumerate(sorted(raw["sections"], key=lambda s: s["bbox"]["y"])):
        name = unique_name(section["name"], used)
        children = []
        for child in section.get("children", []):
            converted = {**child}
            if "bbox" in child:
                converted["bbox"] = to_page_box(child["bbox"], space, sent, page).as_dict()
            children.append(converted)
        sections.append(
            {
                "id": f"{index + 1}-{name}"[:64],
                "name": name,
                "category": section["category"],
                "bbox": to_page_box(section["bbox"], space, sent, page).as_dict(),
                "confidence": section["confidence"],
                "source": "ai",
                "children": children,
            }
        )
    return {
        "irVersion": "0.1.0",
        "image": {
            "width": image.width,
            "height": image.height,
            "originalWidth": original[0],
            "originalHeight": original[1],
        },
        "designTokens": raw["designTokens"],
        "sections": sections,
    }


def snap_sections(ir: dict[str, Any], image: Image.Image) -> list[dict[str, Any]]:
    """Recale chaque section avec OpenCV ; renvoie le rectangle avant/après de chacune."""
    maps = edge_maps(image)
    changes = []
    for section in ir["sections"]:
        before = Box.from_dict(section["bbox"])
        after = snap_box(maps, before)
        section["bbox"] = after.as_dict()
        changes.append({"id": section["id"], "bboxAi": before.as_dict(), "bbox": after.as_dict()})
    return changes


def reference_iou(sample: Path, changes: list[dict[str, Any]]) -> dict[str, float] | None:
    """Si une référence dessinée à la main existe (<image>.ref.json), mesure le recouvrement."""
    reference_path = sample.with_suffix(".ref.json")
    if not reference_path.exists():
        return None
    references = [Box.from_dict(s["bbox"]) for s in read_json(reference_path)["sections"]]
    if not references:
        return None

    def mean_best(key: str) -> float:
        boxes = [Box.from_dict(change[key]) for change in changes]
        best = [max((iou(ref, box) for box in boxes), default=0.0) for ref in references]
        return round(sum(best) / len(best), 3)

    return {"before": mean_best("bboxAi"), "after": mean_best("bbox")}


def detect(sample: Path, provider: VisionProvider) -> dict[str, Any]:
    image, original = load_normalized(str(sample))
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

    def convert(raw: Any) -> tuple[dict[str, Any], list[str]]:
        ir = build_ir(raw, provider.coordinate_space, sent, image, original)
        return ir, validation_errors(ir)

    ir, record = call_validated(
        provider, request, convert, label=f"{sample.name} : détection", prompt_version=PROMPT_VERSION
    )
    changes = snap_sections(ir, image)
    errors = validation_errors(ir)
    if errors:
        raise ValueError(f"IR invalide après recalage : {errors}")

    out = OUTPUT_DIR / sample.stem
    out.mkdir(parents=True, exist_ok=True)
    image.save(out / "normalized.png")
    write_json(out / "ir.json", ir)
    overlay_sections = [
        {**section, "bboxAi": change["bboxAi"]}
        for section, change in zip(ir["sections"], changes, strict=True)
    ]
    draw_overlay(image, overlay_sections).save(out / "overlay.png")
    summary = {
        "image": sample.name,
        "normalizedSize": [image.width, image.height],
        "sentToModel": list(sent),
        "sectionCount": len(ir["sections"]),
        "iou": reference_iou(sample, changes),
        "call": record.as_dict(),
        "sections": changes,
    }
    write_json(out / "detection.json", summary)
    return summary


def find_samples(arguments: list[str]) -> list[Path]:
    if arguments:
        return [Path(argument) for argument in arguments]
    return sorted(p for p in SAMPLES_DIR.glob("*") if p.suffix.lower() in IMAGE_EXTENSIONS)


def main(arguments: list[str]) -> int:
    use_utf8_output()
    samples = find_samples(arguments)
    if not samples:
        print(f"Aucune image : ajoutez une capture dans {SAMPLES_DIR}")
        return 1
    try:
        provider = get_provider(get_settings())
    except ProviderError as error:
        print(f"Configuration : {error}")
        return 1
    print(f"Fournisseur : {provider.name} ({provider.model}) — prompt {PROMPT_VERSION}")

    failures = 0
    for sample in samples:
        print(f"\n▶ {sample.name}")
        try:
            summary = detect(sample, provider)
        except (CallFailedError, ProviderError, ValueError, OSError) as error:
            failures += 1
            print(f"  ✗ échec : {error}")
            continue
        call = summary["call"]
        cost = "—" if call["cost_usd"] is None else f"{call['cost_usd']:.4f} $"
        print(
            f"  ✓ {summary['sectionCount']} sections en {call['seconds']} s, "
            f"{call['attempts']} tentative(s), {call['input_tokens']} + {call['output_tokens']} tokens, "
            f"coût équivalent {cost}"
        )
        if summary["iou"]:
            print(
                f"  IoU avec la référence : {summary['iou']['before']} → {summary['iou']['after']} (OpenCV)"
            )
        print(f"  → {OUTPUT_DIR / sample.stem / 'overlay.png'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
