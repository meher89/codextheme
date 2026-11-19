"""Toute la chaîne avec le fournisseur simulé : détection, génération, rapport."""

from pathlib import Path

import detect
import generate
import report
from common.checks import check_component, token_names
from common.ir import validation_errors
from common.output import read_json
from common.providers.fake import FakeProvider


def test_detect_generate_report(sample: Path, output_dir: Path) -> None:
    summary = detect.detect(sample, FakeProvider())
    folder = output_dir / "boutique"
    assert summary["sectionCount"] == 4
    assert validation_errors(read_json(folder / "ir.json")) == []
    assert (folder / "overlay.png").exists()
    # Le header simulé (0 → 200 px) tombe exactement sur le bord réel : OpenCV ne le déplace pas.
    header = summary["sections"][0]
    assert header["bbox"]["height"] == 200

    result = generate.generate(folder, FakeProvider())
    site = folder / "site"
    assert result["generated"] == 4
    index = (site / "index.html").read_text(encoding="utf-8")
    assert "bootstrap@5.3.9" in index and 'integrity="sha384-' in index
    assert '<section class="hero' in index and "<main>" in index
    assert (site / "assets" / "img" / "header-1.png").exists()
    tokens = (site / "css" / "tokens.css").read_text(encoding="utf-8")
    assert "--color-primary: #0d6efd;" in tokens
    for name in ("header", "hero", "product-list", "footer"):
        html = (site / "components" / f"{name}.html").read_text(encoding="utf-8")
        css = (site / "css" / "components" / f"{name}.css").read_text(encoding="utf-8")
        allowed = {"assets/img/header-1.png"} if name == "header" else set()
        assert check_component(name, html, css, allowed, token_names(tokens)) == []

    preview = (folder / "apercu.html").read_text(encoding="utf-8")
    assert 'sandbox="allow-scripts"' in preview and "allow-same-origin" not in preview

    assert report.main() == 0
    text = report.REPORT_PATH.read_text(encoding="utf-8")
    assert "boutique.png" in text and "fake / fake" in text


def test_reference_iou_is_measured_when_a_reference_exists(sample: Path, output_dir: Path) -> None:
    sample.with_suffix(".ref.json").write_text(
        '{"sections": [{"name": "hero", "bbox": {"x": 0, "y": 200, "width": 1200, "height": 600}}]}',
        encoding="utf-8",
    )
    summary = detect.detect(sample, FakeProvider())
    assert summary["iou"]["after"] == 1.0
    assert summary["iou"]["before"] <= summary["iou"]["after"]


def test_tokens_css_only_declares_variables_and_body_defaults() -> None:
    css = generate.tokens_css(
        {
            "colors": [{"name": "color-text", "value": "#1A1A1A"}],
            "fonts": [{"name": "font-body", "family": "Inter"}],
            "fontSizes": [{"name": "font-size-base", "value": 16}],
            "spacings": [],
            "radii": [{"name": "radius-md", "value": 4.5}],
        }
    )
    assert "--color-text: #1a1a1a;" in css
    assert '--font-body: "Inter", system-ui, sans-serif;' in css
    assert "--radius-md: 4.5px;" in css
    assert "color: var(--color-text);" in css and "background-color" not in css


def test_generate_removes_files_from_a_previous_run(sample: Path, output_dir: Path) -> None:
    detect.detect(sample, FakeProvider())
    folder = output_dir / "boutique"
    stale = folder / "site" / "components" / "ancien.html"
    stale.parent.mkdir(parents=True)
    stale.write_text("ancien essai", encoding="utf-8")
    generate.generate(folder, FakeProvider())
    assert not stale.exists()
