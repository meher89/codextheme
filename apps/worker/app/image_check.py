"""Contrôle de l'image avant tout traitement (SPEC § 6) : type réel et nombre de pixels.

Le navigateur et l'application web ont déjà vérifié le fichier, mais on ne fait confiance
qu'à son contenu : un fichier renommé ou une « bombe de décompression » est refusé ici.
"""

import io
import math
import warnings
from dataclasses import dataclass

from PIL import Image

MAX_SOURCE_PIXELS = 50_000_000
MAX_NORMALIZED_WIDTH = 1920
MAX_NORMALIZED_HEIGHT = 6000

_FORMATS_BY_MAGIC: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "PNG"),
    (b"\xff\xd8\xff", "JPEG"),
)


class ImageRejectedError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class CheckedImage:
    format: str
    width: int
    height: int

    @property
    def normalized_width(self) -> int:
        return min(self.width, MAX_NORMALIZED_WIDTH)

    @property
    def normalized_height(self) -> int:
        # Même arrondi que normalizedHeight() côté web (Math.round).
        return max(1, math.floor(self.height * self.normalized_width / self.width + 0.5))


def detect_format(data: bytes) -> str | None:
    for magic, image_format in _FORMATS_BY_MAGIC:
        if data.startswith(magic):
            return image_format
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


def check_image(data: bytes, max_normalized_height: int = MAX_NORMALIZED_HEIGHT) -> CheckedImage:
    """`max_normalized_height` : plus grand pour l'image assemblée du mode composants."""
    expected_format = detect_format(data)
    if expected_format is None:
        raise ImageRejectedError("invalid_image", "Type de fichier non pris en charge")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=[expected_format]) as image:
                width, height = image.size
                _check_dimensions(width, height, max_normalized_height)
                image.load()
    except ImageRejectedError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ImageRejectedError("image_too_large", "Image trop grande") from error
    except Exception as error:
        raise ImageRejectedError("invalid_image", "Image illisible") from error

    return CheckedImage(expected_format, width, height)


def _check_dimensions(width: int, height: int, max_normalized_height: int) -> None:
    if width * height > MAX_SOURCE_PIXELS:
        raise ImageRejectedError("image_too_large", "Image trop grande")
    normalized = CheckedImage("", width, height).normalized_height
    if normalized > max_normalized_height:
        raise ImageRejectedError("image_too_large", "Image trop haute")
