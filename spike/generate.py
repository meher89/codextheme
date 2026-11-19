"""Génération du code HTML + Bootstrap 5.3 + CSS, composant par composant (Job 2, prototype).

À lancer après detect.py :
    uv run python generate.py                  # toutes les images déjà analysées
    uv run python generate.py accueil          # une seule (nom du dossier dans spike/output/)

Résultats dans spike/output/<image>/site/ : ouvrez index.html dans le navigateur.
Mesures dans spike/output/<image>/generation.json.
"""

import shutil
import sys
from pathlib import Path
from typing import Any

from PIL import Image

from common.calls import CallFailedError, CallRecord, call_validated
from common.checks import check_component, token_names
from common.config import OUTPUT_DIR, get_settings
from common.console import use_utf8_output
from common.images import Box, crop, model_scale, to_model_input
from common.ir import COMPONENT_SCHEMA
from common.output import format_code, read_json, write_json
from common.prompts import load_prompt
from common.providers import get_provider
from common.vision import ProviderError, VisionProvider, VisionRequest

PROMPT_VERSION = "generate.v2"
BOOTSTRAP_VERSION = "5.3.9"
BOOTSTRAP_CSS_SRI = "sha384-yEPZ7jP9S0QKiUQ0m3jjsO4ProIW7wvR9gXkI7JOGa2XVsw53Yke2bsdkBbjmmiX"
BOOTSTRAP_JS_SRI = "sha384-WyOxWvTyr1QaMPfiPJSv76iReVthorl5uWlFtZPyK0IEB0hGzo9y5Bp9mYanr8Bu"
CDN = f"https://cdn.jsdelivr.net/npm/bootstrap@{BOOTSTRAP_VERSION}/dist"
IMAGE_ELEMENT_TYPES = {"logo", "image", "icon"}
OUTSIDE_MAIN = {"header", "footer"}


def tokens_css(tokens: dict[str, Any]) -> str:
    """tokens.css : toutes les couleurs, polices et tailles du site, en variables CSS."""
    lines = [":root {"]
    lines += [f"  --{c['name']}: {c['value'].lower()};" for c in tokens["colors"]]
    lines += [f'  --{f["name"]}: "{f["family"]}", system-ui, sans-serif;' for f in tokens["fonts"]]
    for group in ("fontSizes", "spacings", "radii"):
        lines += [f"  --{t['name']}: {t['value']:g}px;" for t in tokens[group]]
    lines.append("}")

    names = {t["name"] for group in tokens.values() for t in group}
    body = [
        f"  {prop}: var(--{name});"
        for prop, name in (
            ("font-family", "font-body"),
            ("color", "color-text"),
            ("background-color", "color-background"),
        )
        if name in names
    ]
    if body:
        lines += ["", "body {", *body, "}"]
    return "\n".join(lines) + "\n"


def extract_assets(section: dict[str, Any], image: Image.Image, site: Path) -> list[dict[str, str]]:
    """Recadre logos et images depuis la capture d'origine (pas de placeholders)."""
    assets = []
    images = [c for c in section["children"] if c["type"] in IMAGE_ELEMENT_TYPES and "bbox" in c]
    for index, child in enumerate(images, start=1):
        box = Box.from_dict(child["bbox"])
        if box.width < 8 or box.height < 8:
            continue
        src = f"assets/img/{section['name']}-{index}.png"
        (site / src).parent.mkdir(parents=True, exist_ok=True)
        crop(image, box).save(site / src)
        alt = child.get("label") or child.get("text") or child["type"]
        assets.append({"src": src, "alt": alt, "type": child["type"]})
    return assets


def describe_children(section: dict[str, Any]) -> str:
    lines = []
    for child in section["children"][:30]:
        details = " — ".join(v for v in (child.get("text"), child.get("label")) if v)
        lines.append(f"- {child['type']}" + (f" : {details[:200]}" if details else ""))
    return "\n".join(lines) or "(aucun)"


def generate_component(
    section: dict[str, Any],
    image: Image.Image,
    css_tokens: str,
    site: Path,
    provider: VisionProvider,
) -> tuple[dict[str, str], CallRecord]:
    box = Box.from_dict(section["bbox"])
    section_image = crop(image, box)
    scale = model_scale(box.width, box.height, provider.max_long_edge, provider.max_pixels)
    assets = extract_assets(section, image, site)
    asset_lines = "\n".join(f"- `{a['src']}` ({a['type']}) : {a['alt']}" for a in assets) or "(aucune)"
    prompt = load_prompt(PROMPT_VERSION)
    request = VisionRequest(
        task="generate",
        system=prompt.system,
        prompt=prompt.render_user(
            name=section["name"],
            category=section["category"],
            width=str(box.width),
            height=str(box.height),
            children=describe_children(section),
            assets=asset_lines,
            tokens=css_tokens,
        ),
        images=[to_model_input(section_image, scale)],
        schema=COMPONENT_SCHEMA,
        context={"name": section["name"], "assets": assets},
    )
    allowed = {a["src"] for a in assets}
    tokens = token_names(css_tokens)

    def convert(raw: Any) -> tuple[dict[str, str], list[str]]:
        code = {"html": str(raw["html"]), "css": str(raw["css"])}
        return code, check_component(section["name"], code["html"], code["css"], allowed, tokens)

    return call_validated(
        provider,
        request,
        convert,
        label=f"{section['name']} : génération",
        prompt_version=PROMPT_VERSION,
    )


def build_index(title: str, sections: list[dict[str, Any]], components: dict[str, str]) -> str:
    """index.html : les composants sont insérés directement (pas chargés par fetch)."""
    links = "\n".join(
        f'    <link rel="stylesheet" href="css/components/{s["name"]}.css">'
        for s in sections
        if s["name"] in components
    )
    before: list[str] = []
    main: list[str] = []
    after: list[str] = []
    for section in sections:
        html = components.get(section["name"])
        if html is None:
            continue
        if section["category"] in OUTSIDE_MAIN:
            (before if not main else after).append(html)
        else:
            main.append(html)
    body = "\n".join([*before, "<main>", *main, "</main>", *after])
    return f"""<!doctype html>
<html lang="fr">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{title}</title>
    <link rel="stylesheet" href="{CDN}/css/bootstrap.min.css"
      integrity="{BOOTSTRAP_CSS_SRI}" crossorigin="anonymous">
    <link rel="stylesheet" href="css/tokens.css">
{links}
  </head>
  <body>
{body}
    <script src="{CDN}/js/bootstrap.bundle.min.js"
      integrity="{BOOTSTRAP_JS_SRI}" crossorigin="anonymous"></script>
  </body>
</html>
"""


def build_preview(title: str, size: tuple[int, int]) -> str:
    """apercu.html : la page générée et la capture, à la même largeur, l'une sous l'autre.

    La page générée est du code non fiable (CLAUDE.md, règle 12) : elle est affichée dans une
    iframe `sandbox` sans `allow-same-origin`, qui ne peut pas lire la page d'aperçu.
    """
    width, height = size
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Aperçu — {title}</title>
<style>
  body {{ margin: 0; font-family: system-ui, sans-serif; background: #f3f4f6; color: #111827; }}
  header {{ padding: 12px 20px; background: #111827; color: #fff; }}
  h2 {{ margin: 24px 20px 8px; font-size: 16px; }}
  .frame {{ margin: 0 20px; background: #fff; box-shadow: 0 1px 4px #0002; overflow: hidden; }}
  .frame img {{ display: block; width: 100%; height: auto; }}
  .frame iframe {{ display: block; border: 0; width: {width}px; transform-origin: 0 0; }}
  p {{ margin: 4px 20px; font-size: 13px; color: #4b5563; }}
</style>
</head>
<body>
<header>Aperçu du prototype — {title} ({width} × {height} px)</header>
<h2>1. Page générée (HTML + Bootstrap)</h2>
<p>Affichée à la largeur de la capture ({width} px), réduite pour tenir dans la fenêtre.
   Pour la version responsive, ouvrez <a href="site/index.html">site/index.html</a>.</p>
<div class="frame" id="generated"><iframe src="site/index.html" sandbox="allow-scripts"
  title="Page générée"></iframe></div>
<h2>2. Capture d'origine</h2>
<div class="frame"><img src="normalized.png" alt="Capture d'origine"></div>
<h2>3. Sections détectées (trait fin : IA, trait épais : recalé par OpenCV)</h2>
<div class="frame"><img src="overlay.png" alt="Sections détectées"></div>
<script>
  // Réduit l'iframe (rendue à {width} px de large) pour qu'elle tienne dans la fenêtre.
  const frame = document.querySelector("#generated");
  const iframe = frame.querySelector("iframe");
  function fit() {{
    const scale = Math.min(1, frame.clientWidth / {width});
    const pageHeight = Math.max({height}, 900);
    iframe.style.height = pageHeight + "px";
    iframe.style.transform = "scale(" + scale + ")";
    frame.style.height = pageHeight * scale + "px";
  }}
  window.addEventListener("resize", fit);
  fit();
</script>
</body>
</html>
"""


def generate(folder: Path, provider: VisionProvider) -> dict[str, Any]:
    ir = read_json(folder / "ir.json")
    with Image.open(folder / "normalized.png") as source:
        image = source.convert("RGB")
    site = folder / "site"
    # On repart d'un dossier vide : aucun fichier d'un essai précédent ne doit rester.
    shutil.rmtree(site, ignore_errors=True)
    css_tokens = tokens_css(ir["designTokens"])
    (site / "css" / "components").mkdir(parents=True, exist_ok=True)
    (site / "components").mkdir(parents=True, exist_ok=True)
    (site / "css" / "tokens.css").write_text(format_code(css_tokens, "tokens.css"), encoding="utf-8")

    components: dict[str, str] = {}
    records: list[dict[str, Any]] = []
    for section in ir["sections"]:
        name = section["name"]
        print(f"  • {name} …", end=" ", flush=True)
        try:
            code, record = generate_component(section, image, css_tokens, site, provider)
        except CallFailedError as error:
            records.append(error.record.as_dict())
            print(f"✗ refusé après {error.record.attempts} tentatives : {error.record.errors[-1][:3]}")
            continue
        html = format_code(code["html"], f"{name}.html")
        (site / "components" / f"{name}.html").write_text(html, encoding="utf-8")
        (site / "css" / "components" / f"{name}.css").write_text(
            format_code(code["css"], f"{name}.css"), encoding="utf-8"
        )
        components[name] = html
        records.append(record.as_dict())
        print(f"✓ {record.seconds} s, {record.attempts} tentative(s)")

    index = build_index(folder.name, ir["sections"], components)
    (site / "index.html").write_text(format_code(index, "index.html"), encoding="utf-8")
    (folder / "apercu.html").write_text(build_preview(folder.name, image.size), encoding="utf-8")
    summary = {
        "image": folder.name,
        "componentCount": len(ir["sections"]),
        "generated": len(components),
        "calls": records,
    }
    write_json(folder / "generation.json", summary)
    return summary


def find_folders(arguments: list[str]) -> list[Path]:
    if arguments:
        return [OUTPUT_DIR / Path(argument).stem for argument in arguments]
    return sorted(p.parent for p in OUTPUT_DIR.glob("*/ir.json"))


def main(arguments: list[str]) -> int:
    use_utf8_output()
    folders = find_folders(arguments)
    missing = [f for f in folders if not (f / "ir.json").exists()]
    if not folders or missing:
        print(
            "Lancez d'abord detect.py : aucune analyse trouvée"
            + (f" pour {missing[0].name}" if missing else "")
        )
        return 1
    try:
        provider = get_provider(get_settings())
    except ProviderError as error:
        print(f"Configuration : {error}")
        return 1
    print(f"Fournisseur : {provider.name} ({provider.model}) — prompt {PROMPT_VERSION}")

    failures = 0
    for folder in folders:
        print(f"\n▶ {folder.name}")
        try:
            summary = generate(folder, provider)
        except ProviderError as error:
            failures += 1
            print(f"  ✗ échec : {error}")
            continue
        print(f"  {summary['generated']}/{summary['componentCount']} composants générés")
        print(f"  → ouvrez {folder / 'apercu.html'} (capture et page générée côte à côte)")
        if summary["generated"] < summary["componentCount"]:
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
