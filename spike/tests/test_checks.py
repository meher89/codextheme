import pytest

from common.checks import check_component

VALID_HTML = (
    '<section class="hero py-5"><div class="container">'
    '<h1 class="hero__title">Soldes</h1>'
    '<img class="img-fluid" src="assets/img/hero-1.png" alt="Bannière"></div></section>'
)
VALID_CSS = ".hero { background-color: var(--color-primary); }\n.hero__title { color: var(--color-gray); }"
IMAGES = {"assets/img/hero-1.png"}


def test_accepts_valid_component() -> None:
    assert check_component("hero", VALID_HTML, VALID_CSS, IMAGES) == []


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        (VALID_HTML.replace('class="hero py-5"', 'class="hero" style="color:red"'), "style="),
        (VALID_HTML + "<style>.x{}</style>", "<style>"),
        (VALID_HTML + "<script>alert(1)</script>", "<script>"),
        (VALID_HTML.replace("<h1", '<h1 onclick="x()"'), "événement"),
        (VALID_HTML.replace('class="hero py-5"', 'class="banner"'), "classe « hero »"),
        (VALID_HTML.replace("assets/img/hero-1.png", "https://placehold.co/600"), "URL externe"),
        (VALID_HTML.replace("assets/img/hero-1.png", "assets/img/autre.png"), "image non autorisée"),
    ],
)
def test_rejects_forbidden_html(html: str, expected: str) -> None:
    errors = check_component("hero", html, VALID_CSS, IMAGES)
    assert any(expected in error for error in errors), errors


@pytest.mark.parametrize(
    ("css", "expected"),
    [
        (".hero { color: #ffffff; }", "codée en dur"),
        (".hero { background: rgba(0, 0, 0, 0.5); }", "codée en dur"),
        (".hero { color: white; }", "couleur nommée"),
        (".banner__title { margin: 0; }", "commencent par « hero »"),
        ("@import url('https://fonts.googleapis.com/css');", "URL externe"),
    ],
)
def test_rejects_forbidden_css(css: str, expected: str) -> None:
    errors = check_component("hero", VALID_HTML, css, IMAGES)
    assert any(expected in error for error in errors), errors


def test_allows_bootstrap_cdn_and_comments() -> None:
    css = "/* couleur #fff dans un commentaire */\n.hero--dark { color: var(--color-text); }"
    assert check_component("hero", VALID_HTML, css, IMAGES) == []
