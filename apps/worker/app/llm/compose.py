"""Mode composants : les images (une par composant) sont assemblées les unes sous les autres en
une seule image. Chaque composant devient une section dont le rectangle est connu d'avance :
pas besoin de demander à l'IA de découper la page.
"""

import io
from dataclasses import dataclass

from PIL import Image

from app.llm.images import Box, normalize

# Au-delà, l'image assemblée deviendrait trop lourde en mémoire (1 920 × 20 000 ≈ 38 Mpx).
MAX_COMPOSITE_HEIGHT = 20_000
BACKGROUND = (255, 255, 255)


class CompositeTooLargeError(ValueError):
    pass


@dataclass(frozen=True)
class PlacedComponent:
    name: str
    category: str
    box: Box
    image: Image.Image


@dataclass(frozen=True)
class Composite:
    image: Image.Image
    components: list[PlacedComponent]
    original_size: tuple[int, int]

    def png(self) -> bytes:
        buffer = io.BytesIO()
        self.image.save(buffer, format="PNG")
        return buffer.getvalue()


def compose(items: list[tuple[str, str, bytes]]) -> Composite:
    """`items` : (nom, catégorie, octets de l'image), dans l'ordre de la page."""
    normalized = [(name, category, normalize(data)) for name, category, data in items]
    width = max(image.width for _, _, (image, _) in normalized)
    height = sum(image.height for _, _, (image, _) in normalized)
    if height > MAX_COMPOSITE_HEIGHT:
        raise CompositeTooLargeError(
            f"{height} px de haut au total (maximum {MAX_COMPOSITE_HEIGHT})"
        )

    canvas = Image.new("RGB", (width, height), BACKGROUND)
    placed = []
    top = 0
    for name, category, (image, _) in normalized:
        canvas.paste(image, (0, top))
        placed.append(
            PlacedComponent(name, category, Box(0, top, image.width, image.height), image)
        )
        top += image.height
    original_width = max(size[0] for _, _, (_, size) in normalized)
    return Composite(canvas, placed, (original_width, height))
