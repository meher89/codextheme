"""Tests croisés : Pydantic doit accepter et refuser les mêmes exemples que Zod.

Les exemples sont partagés avec packages/schema/tests/schema.test.ts.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.models.ir import IrDocument

EXAMPLES_DIR = Path(__file__).resolve().parents[3] / "packages" / "schema" / "examples"


def _examples(kind: str) -> list[tuple[str, Any]]:
    files = sorted((EXAMPLES_DIR / kind).glob("*.json"))
    assert files, f"aucun exemple dans {EXAMPLES_DIR / kind}"
    return [(path.name, json.loads(path.read_text(encoding="utf-8"))) for path in files]


@pytest.mark.parametrize(("name", "document"), _examples("valid"))
def test_accepts_valid_example(name: str, document: Any) -> None:
    IrDocument.model_validate(document)


@pytest.mark.parametrize(("name", "document"), _examples("invalid"))
def test_rejects_invalid_example(name: str, document: Any) -> None:
    with pytest.raises(ValidationError):
        IrDocument.model_validate(document)
