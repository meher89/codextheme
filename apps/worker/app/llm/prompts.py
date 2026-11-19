"""Prompts versionnés (CLAUDE.md, règle 6) : apps/worker/app/llm/prompts/<nom>.<version>.md.

Un fichier contient deux parties, séparées par les marqueurs `<!-- system -->` et
`<!-- user -->`. Les `{{variables}}` sont remplacées au moment de l'appel.
"""

import re
from dataclasses import dataclass
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

_SYSTEM_MARKER = "<!-- system -->"
_USER_MARKER = "<!-- user -->"
_VARIABLE = re.compile(r"\{\{(\w+)\}\}")


@dataclass(frozen=True)
class Prompt:
    version: str
    system: str
    user: str

    def render_user(self, **values: str) -> str:
        def substitute(match: re.Match[str]) -> str:
            name = match.group(1)
            if name not in values:
                raise KeyError(f"variable {{{{{name}}}}} manquante pour {self.version}")
            return values[name]

        return _VARIABLE.sub(substitute, self.user)


def load_prompt(version: str) -> Prompt:
    text = (PROMPTS_DIR / f"{version}.md").read_text(encoding="utf-8")
    _, _, rest = text.partition(_SYSTEM_MARKER)
    system, _, user = rest.partition(_USER_MARKER)
    if not system.strip() or not user.strip():
        raise ValueError(
            f"{version}.md doit contenir les marqueurs {_SYSTEM_MARKER} et {_USER_MARKER}"
        )
    return Prompt(version, system.strip(), user.strip())
