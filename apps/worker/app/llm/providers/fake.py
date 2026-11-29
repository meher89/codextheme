"""Fournisseur simulé : réponses fixes mais valides, sans réseau ni coût.

Il sert aux tests et à vérifier que toute la chaîne fonctionne. Il ne mesure pas la qualité.
"""

import json
from typing import Any

from app.llm.vision import CoordinateSpace, Usage, VisionRequest, VisionResult

# Découpage fixe de la page, en fraction de la hauteur : (nom, catégorie, début, fin).
_LAYOUT = [
    ("header", "header", 0.00, 0.10),
    ("hero", "hero", 0.10, 0.40),
    ("product-list", "product-list", 0.40, 0.88),
    ("footer", "footer", 0.88, 1.00),
]


class FakeProvider:
    name = "fake"
    model = "fake"
    coordinate_space: CoordinateSpace = "pixels"
    max_long_edge = 4000
    max_pixels = 20_000_000

    def complete(self, request: VisionRequest) -> VisionResult:
        if request.task == "detect":
            payload = _detection(request.images[0].width, request.images[0].height)
        elif request.task == "analyze":
            payload = _analysis(request.images[0].width, request.images[0].height)
        else:
            payload = _component(
                str(request.context["name"]),
                request.context.get("assets", []),
                request.context.get("cart_trigger_target"),
                request.context.get("cart_modal_id"),
            )
        return VisionResult(text=json.dumps(payload), usage=Usage(), model=self.model)


def _detection(width: int, height: int) -> dict[str, Any]:
    sections = []
    for name, category, start, end in _LAYOUT:
        top, bottom = round(height * start), round(height * end)
        bbox = {"x": 0, "y": top, "width": width, "height": max(bottom - top, 1)}
        children: list[dict[str, Any]] = [
            {"type": "heading", "text": name.replace("-", " ").title()}
        ]
        if name == "header":
            logo = {"x": 20, "y": top + 10, "width": 120, "height": max(bottom - top - 20, 1)}
            children.append({"type": "logo", "bbox": logo, "label": "Logo"})
        sections.append(
            {
                "name": name,
                "category": category,
                "bbox": bbox,
                "confidence": 0.9,
                "children": children,
            }
        )
    tokens = {
        "colors": [
            {"name": "color-primary", "value": "#0d6efd"},
            {"name": "color-text", "value": "#212529"},
            {"name": "color-background", "value": "#ffffff"},
        ],
        "fonts": [{"name": "font-body", "family": "Inter", "weights": [400, 700]}],
        "fontSizes": [{"name": "font-size-base", "value": 16}],
        "spacings": [{"name": "spacing-md", "value": 24}],
        "radii": [{"name": "radius-md", "value": 8}],
    }
    return {"sections": sections, "designTokens": tokens}


def _analysis(width: int, height: int) -> dict[str, Any]:
    icon = {"x": max(width - 40, 0), "y": 4, "width": min(32, width), "height": min(32, height)}
    children = [
        {"type": "heading", "text": "Composant"},
        {"type": "icon", "label": "cart", "bbox": icon},
    ]
    tokens = _detection(width, height)["designTokens"]
    return {"children": children, "designTokens": tokens}


def _component(
    name: str,
    assets: list[dict[str, str]],
    cart_trigger_target: object = None,
    cart_modal_id: object = None,
) -> dict[str, str]:
    images = "".join(
        f'<img class="{name}__image img-fluid" src="{asset["src"]}" alt="{asset["alt"]}">'
        for asset in assets
    )
    if isinstance(cart_modal_id, str):
        html = (
            f'<div class="{name} modal fade" id="{cart_modal_id}" tabindex="-1" '
            f'aria-labelledby="{cart_modal_id}-label" aria-hidden="true">'
            '<div class="modal-dialog"><div class="modal-content"><div class="modal-header">'
            f'<h2 class="{name}__title modal-title" id="{cart_modal_id}-label">'
            f"{name.replace('-', ' ').title()}</h2>"
            '<button type="button" class="btn-close" data-bs-dismiss="modal" '
            'aria-label="Fermer"></button></div>'
            f'<div class="modal-body">{images}</div></div></div></div>'
        )
    else:
        cart_icon = '<i class="bi bi-cart" aria-hidden="true"></i>'
        if isinstance(cart_trigger_target, str):
            cart_icon = (
                f'<button type="button" aria-label="Ouvrir le panier" data-bs-toggle="modal" '
                f'data-bs-target="{cart_trigger_target}">{cart_icon}</button>'
            )
        html = (
            f'<section class="{name} py-4"><div class="container">'
            f'<h2 class="{name}__title">{name.replace("-", " ").title()}</h2>{images}'
            f"{cart_icon}</div></section>"
        )
    css = (
        f".{name} {{ background-color: var(--color-background); color: var(--color-text); }}\n"
        f".{name}__title {{ font-family: var(--font-body); margin-bottom: var(--spacing-md); }}\n"
    )
    return {"html": html, "css": css}
