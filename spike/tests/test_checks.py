import pytest

from common.checks import check_component, token_names

VALID_HTML = (
    '<section class="hero py-5"><div class="container">'
    '<h1 class="hero__title">Soldes</h1>'
    '<img class="img-fluid" src="assets/img/hero-1.png" alt="Bannière"></div></section>'
)
VALID_CSS = ".hero { background-color: var(--color-primary); }\n.hero__title { color: var(--color-gray); }"
IMAGES = {"assets/img/hero-1.png"}
TOKENS = {"color-primary", "color-gray", "color-text", "radius-md", "font-size-base"}


def test_accepts_valid_component() -> None:
    assert check_component("hero", VALID_HTML, VALID_CSS, IMAGES, TOKENS) == []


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
    errors = check_component("hero", html, VALID_CSS, IMAGES, TOKENS)
    assert any(expected in error for error in errors), errors


@pytest.mark.parametrize(
    ("css", "expected"),
    [
        (".hero { color: #ffffff; }", "codée en dur"),
        (".hero { background: rgba(0, 0, 0, 0.5); }", "codée en dur"),
        (".hero { color: white; }", "couleur nommée"),
        (".banner__title { margin: 0; }", "commence par « .hero »"),
        (".btn-accent { padding: 0; }", "commence par « .hero »"),
        ("a { text-decoration: none; }", "sélecteur global"),
        (".hero__a, .btn { margin: 0; }", "« .btn »"),
        ("@import url('https://fonts.googleapis.com/css');", "URL externe"),
    ],
)
def test_rejects_forbidden_css(css: str, expected: str) -> None:
    errors = check_component("hero", VALID_HTML, css, IMAGES, TOKENS)
    assert any(expected in error for error in errors), errors


def test_allows_bootstrap_classes_scoped_under_the_component() -> None:
    css = (
        ".hero .nav-link:hover { color: var(--color-primary); }\n"
        ".hero .btn, .hero__cta { border-radius: var(--radius-md); }\n"
        "@media (max-width: 767.98px) { .hero__title { font-size: var(--font-size-base); } }\n"
        "@keyframes hero-fade { from { opacity: 0; } 50% { opacity: 0.5; } to { opacity: 1; } }"
    )
    assert check_component("hero", VALID_HTML, css, IMAGES, TOKENS) == []


def test_allows_svg_namespace_identifiers() -> None:
    svg = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"></svg>'
    html = VALID_HTML.replace("</div>", f"{svg}</div>")
    assert check_component("hero", html, VALID_CSS, IMAGES, TOKENS) == []


def test_allows_bootstrap_cdn_and_comments() -> None:
    css = "/* couleur #fff dans un commentaire */\n.hero--dark { color: var(--color-text); }"
    assert check_component("hero", VALID_HTML, css, IMAGES, TOKENS) == []


def test_rejects_variables_missing_from_tokens_css() -> None:
    css = ".hero { font-size: var(--font-size-sm); color: var(--color-text); }"
    errors = check_component("hero", VALID_HTML, css, IMAGES, TOKENS)
    assert len(errors) == 1
    assert "--font-size-sm absente" in errors[0] and "--font-size-base" in errors[0]


def test_token_names_reads_declared_variables() -> None:
    css = ":root {\n  --color-text: #111;\n  --radius-md: 8px;\n}"
    assert token_names(css) == {"color-text", "radius-md"}
