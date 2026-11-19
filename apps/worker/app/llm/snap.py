"""Recalage des rectangles sur les vrais bords de l'image (SPEC § 2, étape 2).

Les coordonnées d'un modèle de vision sont approximatives. Pour chaque côté d'un rectangle,
on cherche, à quelques pixels près, la ligne où l'image change le plus nettement (séparation,
changement de fond). Si aucun bord net n'est trouvé, le côté reste où le modèle l'a placé.

La force d'une ligne est la **médiane** des différences sur toute la largeur (ou hauteur) du
rectangle : une vraie séparation traverse tout le bloc, alors qu'une ligne de texte ne crée que
des pics isolés (la moyenne les confondait).
"""

from dataclasses import dataclass

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image

from app.llm.images import Box

# Différence médiane de gris (0-255) en dessous de laquelle on ne considère pas qu'il y a un bord.
MIN_EDGE_STRENGTH = 6.0
# Les bords de l'image comptent comme des bords très nets.
BORDER_STRENGTH = 1_000.0


@dataclass(frozen=True)
class EdgeMaps:
    """Différences entre lignes voisines (rows[r-1] = bord entre r-1 et r) et entre colonnes."""

    rows: NDArray[np.float32]
    cols: NDArray[np.float32]
    width: int
    height: int


def edge_maps(image: Image.Image) -> EdgeMaps:
    gray = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY).astype(np.float32)
    rows = np.abs(np.diff(gray, axis=0))
    cols = np.abs(np.diff(gray, axis=1))
    return EdgeMaps(rows, cols, image.width, image.height)


def _tolerance(length: int) -> int:
    return max(8, min(60, round(length * 0.15)))


def _best_line(strengths: dict[int, float], current: int) -> int:
    position, strength = max(strengths.items(), key=lambda item: (item[1], -abs(item[0] - current)))
    return position if strength >= MIN_EDGE_STRENGTH else current


def _horizontal_line(maps: EdgeMaps, y: int, x0: int, x1: int, tolerance: int) -> int:
    strengths: dict[int, float] = {}
    for row in range(max(0, y - tolerance), min(maps.height, y + tolerance) + 1):
        if row in (0, maps.height):
            strengths[row] = BORDER_STRENGTH
        else:
            strengths[row] = float(np.median(maps.rows[row - 1, x0:x1]))
    return _best_line(strengths, y)


def _vertical_line(maps: EdgeMaps, x: int, y0: int, y1: int, tolerance: int) -> int:
    strengths: dict[int, float] = {}
    for col in range(max(0, x - tolerance), min(maps.width, x + tolerance) + 1):
        if col in (0, maps.width):
            strengths[col] = BORDER_STRENGTH
        else:
            strengths[col] = float(np.median(maps.cols[y0:y1, col - 1]))
    return _best_line(strengths, x)


def snap_box(maps: EdgeMaps, box: Box) -> Box:
    vertical_tolerance = _tolerance(box.height)
    horizontal_tolerance = _tolerance(box.width)
    top = _horizontal_line(maps, box.y, box.x, box.right, vertical_tolerance)
    bottom = _horizontal_line(maps, box.bottom, box.x, box.right, vertical_tolerance)
    left = _vertical_line(maps, box.x, box.y, box.bottom, horizontal_tolerance)
    right = _vertical_line(maps, box.right, box.y, box.bottom, horizontal_tolerance)
    if bottom - top < 2 or right - left < 2:
        return box
    return Box(left, top, right - left, bottom - top)


def iou(a: Box, b: Box) -> float:
    """Recouvrement de deux rectangles (Intersection over Union), de 0 à 1."""
    width = min(a.right, b.right) - max(a.x, b.x)
    height = min(a.bottom, b.bottom) - max(a.y, b.y)
    if width <= 0 or height <= 0:
        return 0.0
    intersection = width * height
    union = a.width * a.height + b.width * b.height - intersection
    return intersection / union
