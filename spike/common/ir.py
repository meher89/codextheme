"""Lien avec packages/schema/ir.schema.json, la source de vérité (CLAUDE.md, règle 1).

- On en dérive le schéma demandé au modèle (sans les champs que nous remplissons nous-mêmes,
  et sans les contraintes que certains fournisseurs refusent en sortie structurée).
- On valide l'IR finale avec le schéma complet : c'est lui qui fait foi.
"""

import json
from functools import lru_cache
from typing import Any

from jsonschema import Draft202012Validator

from common.config import IR_SCHEMA_PATH

# Contraintes retirées du schéma envoyé au modèle ; elles restent vérifiées après coup.
_UNSUPPORTED_KEYWORDS = {
    "$schema",
    "$id",
    "title",
    "pattern",
    "minLength",
    "maxLength",
    "minItems",
    "maxItems",
    "minimum",
    "maximum",
    "const",
}

COMPONENT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["html", "css"],
    "properties": {
        "html": {"type": "string", "description": "Fragment HTML du composant (sans <html>)."},
        "css": {"type": "string", "description": "CSS du composant (classes BEM préfixées)."},
    },
}


@lru_cache
def ir_schema() -> dict[str, Any]:
    schema: dict[str, Any] = json.loads(IR_SCHEMA_PATH.read_text(encoding="utf-8"))
    return schema


def ir_validator() -> Draft202012Validator:
    return Draft202012Validator(ir_schema())


def validation_errors(document: Any) -> list[str]:
    """Messages d'erreur lisibles (chemin + raison), vides si le document est valide."""
    errors = sorted(ir_validator().iter_errors(document), key=lambda error: list(error.path))
    return [f"{'/'.join(str(p) for p in error.path) or '(racine)'} : {error.message}" for error in errors]


def _resolve(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        if "$ref" in node:
            return _resolve(defs[node["$ref"].removeprefix("#/$defs/")], defs)
        return {
            key: _resolve(value, defs)
            for key, value in node.items()
            if key not in _UNSUPPORTED_KEYWORDS and key != "$defs"
        }
    if isinstance(node, list):
        return [_resolve(item, defs) for item in node]
    return node


def detection_schema() -> dict[str, Any]:
    """Ce que le modèle doit renvoyer : les sections (sans id ni source) et les design tokens."""
    defs = ir_schema()["$defs"]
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
