"""Couleurs exactes : relevées dans les pixels de l'image, pas seulement estimées par l'IA.

L'IA nomme bien les couleurs (principale, texte, fond…) mais donne des valeurs approximatives.
On extrait les couleurs réellement présentes (k-means OpenCV), puis on remplace chaque couleur
de l'IA par la couleur réelle la plus proche.
"""

from typing import Any

import cv2
import numpy as np
from PIL import Image

PALETTE_SIZE = 12
SAMPLE_SIDE = 200
# Distance RGB maximale pour remplacer une couleur de l'IA par une couleur mesurée.
MAX_SNAP_DISTANCE = 60.0


def dominant_colors(image: Image.Image, count: int = PALETTE_SIZE) -> list[tuple[int, int, int]]:
    """Les `count` couleurs les plus présentes, de la plus fréquente à la moins fréquente."""
    sample = image.convert("RGB")
    sample.thumbnail((SAMPLE_SIDE, SAMPLE_SIDE), Image.Resampling.NEAREST)
    pixels = np.asarray(sample, dtype=np.float32).reshape(-1, 3)
    colors, counts = np.unique(pixels, axis=0, return_counts=True)
    if len(colors) <= count:
        # Peu de couleurs différentes (aplats, petites images) : on les compte directement.
        centers, frequencies = colors, counts
    else:
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
        # bestLabels=None est accepté par OpenCV, mais pas par ses annotations de types.
        _, labels, centers = cv2.kmeans(  # type: ignore[call-overload]
            pixels, count, None, criteria, 3, cv2.KMEANS_PP_CENTERS
        )
        frequencies = np.bincount(np.asarray(labels).flatten(), minlength=count)
    centers = np.asarray(centers).reshape(-1, 3)
    order = np.argsort(-frequencies)
    return [(round(float(c[0])), round(float(c[1])), round(float(c[2]))) for c in centers[order]]


def _rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.lstrip("#")[:6]
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def snap_colors(tokens: dict[str, Any], palette: list[tuple[int, int, int]]) -> dict[str, Any]:
    """Remplace chaque couleur de l'IA par la couleur mesurée la plus proche (si assez proche)."""
    snapped = []
    for color in tokens["colors"]:
        original = _rgb(color["value"])
        nearest = min(
            palette, key=lambda c: sum((a - b) ** 2 for a, b in zip(c, original, strict=True))
        )
        distance = sum((a - b) ** 2 for a, b in zip(nearest, original, strict=True)) ** 0.5
        value = _hex(nearest) if distance <= MAX_SNAP_DISTANCE else color["value"].lower()
        snapped.append({**color, "value": value})
    return {**tokens, "colors": snapped}
