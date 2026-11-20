"""Schéma demandé au modèle et validation de l'IR, à partir des modèles Pydantic générés
depuis packages/schema/ir.schema.json (CLAUDE.md, règle 1 : aucun type écrit à la main).
"""

from functools import lru_cache
from typing import Any

from pydantic import ValidationError

from app.models.ir import IrDocument

# Contraintes retirées du schéma envoyé au modèle (certains fournisseurs les refusent en sortie
# structurée) ; elles restent vérifiées par Pydantic après coup.
_UNSUPPORTED_KEYWORDS = {
    "title",
    "pattern",
    "minLength",
    "maxLength",
    "minItems",
    "maxItems",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "const",
    "default",
}


def _without_null(node: dict[str, Any]) -> dict[str, Any] | None:
    """Pydantic décrit un champ facultatif par `anyOf: [X, null]` ; le schéma d'origine (et Zod
    côté web) attend simplement X, absent si inconnu. On revient donc à X.
    """
    options = node.get("anyOf")
    if not isinstance(options, list) or {"type": "null"} not in options:
        return None
    rest = [option for option in options if option != {"type": "null"}]
    if len(rest) != 1:
        return None
    merged: dict[str, Any] = {key: value for key, value in node.items() if key != "anyOf"}
    merged.update(rest[0])
    return merged


def _resolve(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        if "$ref" in node:
            return _resolve(defs[node["$ref"].removeprefix("#/$defs/")], defs)
        simplified = _without_null(node)
        if simplified is not None:
            return _resolve(simplified, defs)
        return {
            key: _resolve(value, defs)
            for key, value in node.items()
            if key not in _UNSUPPORTED_KEYWORDS and key != "$defs"
        }
    if isinstance(node, list):
        return [_resolve(item, defs) for item in node]
    return node


@lru_cache
def detection_schema() -> dict[str, Any]:
    """Ce que le modèle renvoie : les sections (sans id ni source) et les design tokens."""
    full = IrDocument.model_json_schema()
    defs = full["$defs"]
    section = _resolve(defs["Section"], defs)
    for field in ("id", "source"):
        section["properties"].pop(field)
        section["required"].remove(field)
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["sections", "designTokens"],
        "properties": {
            "sections": {"type": "array", "items": section},
            "designTokens": _resolve(defs["DesignTokens"], defs),
        },
    }


@lru_cache
def analysis_schema() -> dict[str, Any]:
    """Mode composants : les éléments d'un composant isolé et ses design tokens."""
    full = IrDocument.model_json_schema()
    defs = full["$defs"]
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["children", "designTokens"],
        "properties": {
            "children": {"type": "array", "items": _resolve(defs["Element"], defs)},
            "designTokens": _resolve(defs["DesignTokens"], defs),
        },
    }


def validation_errors(document: Any) -> list[str]:
    """Messages lisibles (chemin + raison), renvoyés au modèle en cas de relance."""
    try:
        IrDocument.model_validate(document)
    except ValidationError as error:
        return [
            f"{'/'.join(str(part) for part in issue['loc']) or '(racine)'} : {issue['msg']}"
            for issue in error.errors()
        ]
    return []
