"""Formatage du code généré avec Prettier (CLAUDE.md, « code formaté avec Prettier »).

En local, on utilise le Prettier du monorepo. En production, l'image Docker du worker devra
contenir Node et Prettier (à prévoir avec l'hébergement, SPEC § 9, Q1). Sans eux, le code est
livré tel quel : il reste valide, seulement moins bien présenté.
"""

import shutil
import subprocess
from pathlib import Path

PRETTIER = (
    Path(__file__).resolve().parents[4] / "node_modules" / "prettier" / "bin" / "prettier.cjs"
)
TIMEOUT_SECONDS = 30


def format_code(code: str, filename: str) -> str:
    node = shutil.which("node")
    if not node or not PRETTIER.exists():
        return code
    try:
        result = subprocess.run(  # noqa: S603 - arguments fixes, pas d'interpréteur de commandes
            [node, str(PRETTIER), "--stdin-filepath", filename],
            input=code,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return code
    return result.stdout if result.returncode == 0 else code
