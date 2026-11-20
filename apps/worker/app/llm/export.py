"""Assemblage du ZIP livré au client (structure : SPEC.md § 2, étape 6).

site/
├── index.html            composants insérés directement (le ZIP s'ouvre en file://)
├── components/<nom>.html sources, un fichier par composant
├── css/tokens.css        variables
├── css/main.css          styles de base de la page
├── css/components/<nom>.css
├── assets/images/        images recadrées depuis la capture
└── README.md
"""

import io
import zipfile

from app.llm.formatting import format_code
from app.llm.generate import Component, GenerationResult
from app.llm.icons import CSS_SRI as ICONS_CSS_SRI
from app.llm.icons import CSS_URL as ICONS_CSS_URL

ROOT = "site"
BOOTSTRAP_VERSION = "5.3.9"
BOOTSTRAP_CSS_SRI = "sha384-yEPZ7jP9S0QKiUQ0m3jjsO4ProIW7wvR9gXkI7JOGa2XVsw53Yke2bsdkBbjmmiX"
BOOTSTRAP_JS_SRI = "sha384-WyOxWvTyr1QaMPfiPJSv76iReVthorl5uWlFtZPyK0IEB0hGzo9y5Bp9mYanr8Bu"
CDN = f"https://cdn.jsdelivr.net/npm/bootstrap@{BOOTSTRAP_VERSION}/dist"
OUTSIDE_MAIN = {"header", "footer"}


def build_index(components: list[Component]) -> str:
    links = "\n".join(
        f'    <link rel="stylesheet" href="css/components/{c.name}.css">' for c in components
    )
    before: list[str] = []
    main: list[str] = []
    after: list[str] = []
    for component in components:
        if component.category in OUTSIDE_MAIN:
            (before if not main else after).append(component.html)
        else:
            main.append(component.html)
    body = "\n".join([*before, "<main>", *main, "</main>", *after])
    return f"""<!doctype html>
<html lang="fr">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Page générée</title>
    <link rel="stylesheet" href="{CDN}/css/bootstrap.min.css"
      integrity="{BOOTSTRAP_CSS_SRI}" crossorigin="anonymous">
    <link rel="stylesheet" href="{ICONS_CSS_URL}"
      integrity="{ICONS_CSS_SRI}" crossorigin="anonymous">
    <link rel="stylesheet" href="css/tokens.css">
    <link rel="stylesheet" href="css/main.css">
{links}
  </head>
  <body>
{body}
    <script src="{CDN}/js/bootstrap.bundle.min.js"
      integrity="{BOOTSTRAP_JS_SRI}" crossorigin="anonymous"></script>
  </body>
</html>
"""


def build_readme(result: GenerationResult) -> str:
    lines = [
        "# Code généré",
        "",
        "Ouvrez `index.html` dans un navigateur : la page complète s'affiche directement.",
        "",
        f"- HTML5 + Bootstrap {BOOTSTRAP_VERSION} (chargé depuis le CDN jsDelivr) + CSS.",
        "- Couleurs, polices et espacements : variables dans `css/tokens.css`.",
        "- Un fichier par composant : `components/<nom>.html` et `css/components/<nom>.css`.",
        "- Images recadrées depuis votre capture : `assets/images/`.",
        '- Icônes : Bootstrap Icons (CDN jsDelivr), par exemple `<i class="bi bi-cart"></i>`.',
        "- Aucun JavaScript sur mesure : seul `bootstrap.bundle.min.js` est utilisé.",
        "",
        "## Composants",
        "",
    ]
    lines += [f"- `{c.name}` ({c.category})" for c in result.components]
    if result.failed:
        lines += [
            "",
            "## Composants non générés",
            "",
            "Le code proposé par l'IA ne respectait pas les règles de qualité, "
            "même après plusieurs essais :",
            "",
        ]
        lines += [f"- `{name}`" for name in result.failed]
    return "\n".join(lines) + "\n"


def build_zip(result: GenerationResult) -> bytes:
    files: dict[str, bytes] = {
        "index.html": format_code(build_index(result.components), "index.html").encode(),
        "css/tokens.css": format_code(result.tokens_css, "tokens.css").encode(),
        "css/main.css": format_code(result.main_css, "main.css").encode(),
        "README.md": build_readme(result).encode(),
    }
    for component in result.components:
        files[f"components/{component.name}.html"] = component.html.encode()
        files[f"css/components/{component.name}.css"] = component.css.encode()
    files.update(result.assets)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, data in sorted(files.items()):
            archive.writestr(f"{ROOT}/{path}", data)
    return buffer.getvalue()
