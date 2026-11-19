from PIL import Image, ImageDraw

from common.images import Box
from common.snap import edge_maps, iou, snap_box
from tests.conftest import page_image


def test_snaps_approximate_box_onto_real_edges() -> None:
    maps = edge_maps(page_image())
    # Le hero réel va de y=200 à y=800 ; le modèle s'est trompé de quelques dizaines de pixels.
    snapped = snap_box(maps, Box(0, 225, 1200, 550))
    assert snapped == Box(0, 200, 1200, 600)


def test_prefers_a_full_width_boundary_over_a_line_of_text() -> None:
    # Cas réel : menu foncé avec une ligne de texte blanc (y = 220 à 236), puis bandeau bleu à y = 253.
    # Sur la vraie capture, le texte couvre au plus ~40 % de la largeur d'une ligne.
    image = Image.new("RGB", (1900, 380), (37, 56, 74))
    draw = ImageDraw.Draw(image)
    for x in range(50, 1850, 180):
        draw.rectangle((x, 220, x + 70, 236), fill=(255, 255, 255))
    draw.rectangle((0, 253, 1899, 379), fill=(0, 133, 184))
    snapped = snap_box(edge_maps(image), Box(0, 0, 1900, 256))
    assert snapped.bottom == 253


def test_snaps_to_image_borders() -> None:
    maps = edge_maps(page_image())
    snapped = snap_box(maps, Box(5, 6, 1190, 190))
    assert (snapped.x, snapped.y, snapped.right) == (0, 0, 1200)
    assert snapped.bottom == 200


def test_keeps_box_when_no_clear_edge() -> None:
    blank = Image.new("RGB", (800, 800), (255, 255, 255))
    box = Box(100, 100, 300, 300)
    assert snap_box(edge_maps(blank), box) == box


def test_iou() -> None:
    assert iou(Box(0, 0, 10, 10), Box(0, 0, 10, 10)) == 1.0
    assert iou(Box(0, 0, 10, 10), Box(20, 20, 5, 5)) == 0.0
    assert round(iou(Box(0, 0, 10, 10), Box(5, 0, 10, 10)), 3) == 0.333
