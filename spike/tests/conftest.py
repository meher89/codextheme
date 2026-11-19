from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

import detect
import generate
import report


def page_image(width: int = 1200, height: int = 2000) -> Image.Image:
    """Page synthétique : fond blanc, header gris foncé, hero bleu, footer gris."""
    image = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width - 1, 199), fill=(40, 40, 40))
    draw.rectangle((0, 200, width - 1, 799), fill=(30, 90, 200))
    draw.rectangle((0, 1760, width - 1, height - 1), fill=(120, 120, 120))
    return image


@pytest.fixture
def output_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Les scripts écrivent dans un dossier temporaire pendant les tests."""
    out = tmp_path / "output"
    for module in (detect, generate, report):
        monkeypatch.setattr(module, "OUTPUT_DIR", out)
    monkeypatch.setattr(report, "REPORT_PATH", tmp_path / "report.md")
    yield out


@pytest.fixture
def sample(tmp_path: Path) -> Path:
    path = tmp_path / "samples" / "boutique.png"
    path.parent.mkdir()
    page_image().save(path)
    return path
