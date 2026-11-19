from PIL import Image

from common.images import Box
from common.snap import edge_maps, iou, snap_box
from tests.conftest import page_image


def test_snaps_approximate_box_onto_real_edges() -> None:
    maps = edge_maps(page_image())
    # Le hero réel va de y=200 à y=800 ; le modèle s'est trompé de quelques dizaines de pixels.
    snapped = snap_box(maps, Box(0, 225, 1200, 550))
    assert snapped == Box(0, 200, 1200, 600)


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
