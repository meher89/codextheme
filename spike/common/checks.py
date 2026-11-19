"""Vérifications automatiques du code généré (CLAUDE.md, « Règles pour le code GÉNÉRÉ »).

Le code produit par l'IA n'est pas fiable : tout écart est renvoyé au modèle pour correction.
"""

import re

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
ALLOWED_URL_PREFIX = "https://cdn.jsdelivr.net/npm/bootstrap@"


def check_component(name: str, html: str, css: str, allowed_images: set[str]) -> list[str]:
    errors: list[str] = []
    errors += _check_html(name, html, allowed_images)
    errors += _check_css(name, css)
    return errors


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
    for url in _URL.findall(html):
        if not url.startswith(ALLOWED_URL_PREFIX):
            errors.append(f"URL externe interdite : {url}")
    for src in _SRC.findall(html):
        if src not in allowed_images:
            errors.append(f"image non autorisée : {src} (utilise uniquement les images fournies)")
    return errors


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
    selectors = "".join(re.findall(r"([^{}]+)\{", code))
    for css_class in sorted(set(_CSS_CLASS.findall(selectors))):
        if not (css_class == name or css_class.startswith((f"{name}__", f"{name}--"))):
            errors.append(f"classe « .{css_class} » : les classes personnalisées commencent par « {name} »")
    return errors
