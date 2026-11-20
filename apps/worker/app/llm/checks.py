"""Vérifications automatiques du code généré (CLAUDE.md, « Règles pour le code GÉNÉRÉ »).

Le code produit par l'IA n'est pas fiable : tout écart est renvoyé au modèle pour correction.
"""

import re

from app.llm.icons import icon_names

_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_HARDCODED_COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklch|oklab)\s*\(")
# Noms de couleurs CSS les plus courants (la liste complète est longue ; elle suffit au prototype).
_NAMED_COLOR = re.compile(
    r":\s*[^;{}]*\b(white|black|red|green|blue|gray|grey|yellow|orange|purple|pink|brown|"
    r"navy|teal|silver|gold|beige|ivory|maroon|olive|lime|aqua|fuchsia|cyan|magenta)\b",
    re.IGNORECASE,
)
_CSS_CLASS = re.compile(r"\.(-?[_a-zA-Z][\w-]*)")
_URL = re.compile(r"https?://[^\s\"')]+", re.IGNORECASE)
_SRC = re.compile(r"\bsrc(?:set)?\s*=\s*[\"']([^\"']+)[\"']", re.IGNORECASE)
_EVENT_HANDLER = re.compile(r"\son[a-z]+\s*=", re.IGNORECASE)
# xmlns="http://www.w3.org/2000/svg" identifie le format SVG : ce n'est pas un téléchargement.
_XML_NAMESPACE = re.compile(r"\sxmlns(?::\w+)?\s*=\s*[\"'][^\"']*[\"']", re.IGNORECASE)
_HTML_CLASSES = re.compile(r"\bclass\s*=\s*[\"']([^\"']*)[\"']", re.IGNORECASE)
_KEYFRAME_STEP = re.compile(r"^(from|to|\d+(\.\d+)?%)$")
ALLOWED_URL_PREFIX = "https://cdn.jsdelivr.net/npm/bootstrap@"


_CSS_VARIABLE = re.compile(r"var\(\s*--([\w-]+)")
_DECLARED_VARIABLE = re.compile(r"--([\w-]+)\s*:")


def token_names(tokens_css: str) -> set[str]:
    """Noms des variables déclarées dans tokens.css (sans le préfixe --)."""
    return set(_DECLARED_VARIABLE.findall(tokens_css))


def check_component(
    name: str, html: str, css: str, allowed_images: set[str], tokens: set[str]
) -> list[str]:
    errors: list[str] = []
    errors += _check_html(name, html, allowed_images)
    errors += _check_css(name, css)
    errors += _check_variables(css, tokens)
    return errors


def _check_variables(css: str, tokens: set[str]) -> list[str]:
    """Une variable absente de tokens.css est ignorée par le navigateur : le style disparaît."""
    available = ", ".join(f"--{token}" for token in sorted(tokens))
    return [
        f"variable --{variable} absente de tokens.css (disponibles : {available})"
        for variable in sorted(set(_CSS_VARIABLE.findall(_CSS_COMMENT.sub("", css))) - tokens)
    ]


def _check_html(name: str, html: str, allowed_images: set[str]) -> list[str]:
    errors = []
    lowered = html.lower()
    if not html.strip():
        errors.append("le HTML est vide")
    if re.search(r"\sstyle\s*=", html, re.IGNORECASE):
        errors.append("attribut style= interdit : utilise des classes")
    if "<style" in lowered:
        errors.append("balise <style> interdite : mets le CSS dans le champ css")
    if "<script" in lowered:
        errors.append("balise <script> interdite : aucun JavaScript dans le composant")
    if _EVENT_HANDLER.search(html):
        errors.append("attribut d'événement (onclick…) interdit")
    if not re.search(rf"class\s*=\s*[\"'](?:[^\"']*\s)?{re.escape(name)}(?:\s[^\"']*)?[\"']", html):
        errors.append(f"l'élément racine doit porter la classe « {name} »")
    for url in _URL.findall(_XML_NAMESPACE.sub("", html)):
        if not url.startswith(ALLOWED_URL_PREFIX):
            errors.append(f"URL externe interdite : {url}")
    errors += _check_icons(html)
    for src in _SRC.findall(html):
        if src not in allowed_images:
            errors.append(f"image non autorisée : {src} (utilise uniquement les images fournies)")
    return errors


def _check_icons(html: str) -> list[str]:
    """Bootstrap Icons : chaque classe bi-<nom> doit correspondre à une icône qui existe."""
    known = icon_names()
    used = {
        css_class.removeprefix("bi-")
        for classes in _HTML_CLASSES.findall(html)
        for css_class in classes.split()
        if css_class.startswith("bi-")
    }
    return [
        f"icône inconnue « bi-{name} » : choisis un nom existant de Bootstrap Icons"
        for name in sorted(used - known)
    ]


def _check_css(name: str, css: str) -> list[str]:
    errors = []
    code = _CSS_COMMENT.sub("", css)
    for match in _HARDCODED_COLOR.finditer(code):
        errors.append(f"couleur codée en dur « {match.group(0)} » : utilise var(--…) de tokens.css")
    # Les noms de variables (var(--color-gray)) ne sont pas des couleurs écrites en dur.
    for match in _NAMED_COLOR.finditer(re.sub(r"var\(--[\w-]+\)", "", code)):
        errors.append(f"couleur nommée « {match.group(1)} » : utilise var(--…) de tokens.css")
    for url in _URL.findall(code):
        errors.append(f"URL externe interdite dans le CSS : {url}")
    if "@import" in code:
        errors.append("@import interdit dans le CSS")
    errors += _check_selectors(name, code)
    return errors


def _is_component_class(name: str, css_class: str) -> bool:
    return css_class == name or css_class.startswith((f"{name}__", f"{name}--"))


def _check_selectors(name: str, code: str) -> list[str]:
    """Chaque sélecteur doit rester dans le composant : soit il commence par une classe du
    composant (`.hero .btn` retouche Bootstrap sans conflit), soit toutes ses classes sont
    préfixées (`.hero__title`). Un sélecteur global (`.btn-accent`) toucherait toute la page.
    """
    errors = []
    blocks = (block.strip() for block in re.findall(r"([^{}]+)\{", code))
    selectors = [
        s.strip() for block in blocks if not block.startswith("@") for s in block.split(",")
    ]
    for selector in selectors:
        classes = _CSS_CLASS.findall(selector)
        if classes and _is_component_class(name, classes[0]):
            continue
        if not classes:
            # Étapes d'une animation (@keyframes) : from, to, 50 %.
            if not _KEYFRAME_STEP.match(selector):
                errors.append(
                    f"sélecteur global « {selector} » : il doit commencer par « .{name} »"
                )
            continue
        for css_class in classes:
            if not _is_component_class(name, css_class):
                errors.append(
                    f"sélecteur « {selector} » : commence par « .{name} » ou utilise des classes "
                    f"préfixées (« .{name}__… »)"
                )
                break
    return errors
