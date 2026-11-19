"""Préparation des images : normalisation (1 920 px de large au plus), réduction pour le
modèle (chaque fournisseur a une taille maximale utile) et recadrage.
"""

import io
import math
from dataclasses import dataclass

from PIL import Image

from common.vision import ImageInput

MAX_NORMALIZED_WIDTH = 1920


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    def as_dict(self) -> dict[str, int]:
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}

    @classmethod
    def from_dict(cls, data: dict[str, int]) -> "Box":
        return cls(int(data["x"]), int(data["y"]), int(data["width"]), int(data["height"]))


def load_normalized(path: str) -> tuple[Image.Image, tuple[int, int]]:
    """Même règle que l'application : au-delà de 1 920 px de large, on réduit (ratio conservé).

    Renvoie l'image normalisée et la taille d'origine.
    """
    with Image.open(path) as source:
        image = source.convert("RGB")
    original = image.size
    if image.width > MAX_NORMALIZED_WIDTH:
        height = math.floor(image.height * MAX_NORMALIZED_WIDTH / image.width + 0.5)
        image = image.resize((MAX_NORMALIZED_WIDTH, height), Image.Resampling.LANCZOS)
    return image, original


def model_scale(width: int, height: int, max_long_edge: int, max_pixels: int) -> float:
    """Facteur de réduction (≤ 1) pour respecter les limites d'image du fournisseur."""
    by_edge = max_long_edge / max(width, height)
    by_area = math.sqrt(max_pixels / (width * height))
    return min(1.0, by_edge, by_area)


def to_model_input(image: Image.Image, scale: float) -> ImageInput:
    if scale < 1:
        size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
        image = image.resize(size, Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    return ImageInput(buffer.getvalue(), "image/jpeg", image.width, image.height)


def to_png_input(image: Image.Image) -> ImageInput:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return ImageInput(buffer.getvalue(), "image/png", image.width, image.height)


def clamp(box: Box, width: int, height: int) -> Box:
    """Ramène un rectangle dans les limites de l'image (le modèle déborde parfois de 1-2 px)."""
    x = min(max(box.x, 0), width - 1)
    y = min(max(box.y, 0), height - 1)
    right = min(max(box.right, x + 1), width)
    bottom = min(max(box.bottom, y + 1), height)
    return Box(x, y, right - x, bottom - y)


def crop(image: Image.Image, box: Box) -> Image.Image:
    return image.crop((box.x, box.y, box.right, box.bottom))
