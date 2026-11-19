"""Écriture des fichiers du prototype et formatage avec Prettier (installé à la racine)."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from common.config import REPO_DIR

PRETTIER = REPO_DIR / "node_modules" / "prettier" / "bin" / "prettier.cjs"


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def format_code(code: str, filename: str) -> str:
    """Formate avec Prettier ; si Node ou Prettier manque, renvoie le code tel quel."""
    node = shutil.which("node")
    if not node or not PRETTIER.exists():
        return code
    result = subprocess.run(  # noqa: S603 - arguments fixes, pas d'interpréteur de commandes
        [node, str(PRETTIER), "--stdin-filepath", filename],
        input=code,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return result.stdout if result.returncode == 0 else code
