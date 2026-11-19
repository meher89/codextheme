"""Dessin des rectangles détectés sur une copie de l'image, pour juger le résultat à l'œil."""

from typing import Any

from PIL import Image, ImageDraw

from common.images import Box

_COLORS = {
    "header": (37, 99, 235),
    "footer": (71, 85, 105),
    "hero": (219, 39, 119),
    "banner": (234, 88, 12),
    "product-card": (22, 163, 74),
    "product-list": (5, 150, 105),
    "product-details": (13, 148, 136),
    "product-gallery": (8, 145, 178),
    "cart": (202, 138, 4),
    "modal": (147, 51, 234),
}
_DEFAULT_COLOR = (220, 38, 38)


def draw_overlay(image: Image.Image, sections: list[dict[str, Any]]) -> Image.Image:
    """Trait fin : rectangle du modèle. Trait épais + étiquette : rectangle recalé par OpenCV."""
    canvas = image.copy()
    draw = ImageDraw.Draw(canvas, "RGBA")
    for section in sections:
        color = _COLORS.get(section["category"], _DEFAULT_COLOR)
        ai_box = Box.from_dict(section["bboxAi"])
        box = Box.from_dict(section["bbox"])
        draw.rectangle(
            (ai_box.x, ai_box.y, ai_box.right - 1, ai_box.bottom - 1), outline=(*color, 140), width=1
        )
        draw.rectangle((box.x, box.y, box.right - 1, box.bottom - 1), outline=(*color, 255), width=4)
        label = f"{section['name']} ({section['confidence']:.2f})"
        text_box = draw.textbbox((box.x + 6, box.y + 6), label)
        draw.rectangle(
            (text_box[0] - 4, text_box[1] - 3, text_box[2] + 4, text_box[3] + 3), fill=(*color, 230)
        )
        draw.text((box.x + 6, box.y + 6), label, fill=(255, 255, 255, 255))
    return canvas
