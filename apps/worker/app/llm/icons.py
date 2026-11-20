"""Bootstrap Icons : liste officielle des noms (data/bootstrap-icons.json, version 1.13.2).

Sert à vérifier que le code généré n'utilise que des icônes qui existent vraiment.
"""

import json
from functools import lru_cache
from pathlib import Path

ICONS_FILE = Path(__file__).resolve().parent / "data" / "bootstrap-icons.json"
VERSION = "1.13.2"
CSS_URL = f"https://cdn.jsdelivr.net/npm/bootstrap-icons@{VERSION}/font/bootstrap-icons.min.css"
CSS_SRI = "sha384-nWN3KqaaVcbEsCjLSV+2jMjh62Iny/+mN3srM8TZeM8N6aj7eDl5wwYggjAJ4/sJ"


@lru_cache
def icon_names() -> frozenset[str]:
    data = json.loads(ICONS_FILE.read_text(encoding="utf-8"))
    return frozenset(data["names"])
