"""Appel au modèle avec validation de la réponse et relance (CLAUDE.md, règle 5).

Si la réponse n'est pas du JSON ou ne respecte pas les règles, on renvoie la demande avec
la liste des erreurs, au plus 2 fois. Le temps, les tokens et le coût de toutes les
tentatives sont additionnés.
"""

import json
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from typing import Any

from app.llm.pricing import cost_usd
from app.llm.vision import Usage, VisionProvider, VisionRequest

MAX_RETRIES = 2


@dataclass
class CallRecord:
    task: str
    label: str
    provider: str
    model: str
    prompt_version: str
    seconds: float = 0.0
    attempts: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cached_input_tokens: int = 0
    cost_usd: float | None = None
    errors: list[list[str]] = field(default_factory=list)
    succeeded: bool = False

    def add(self, usage: Usage, model: str, seconds: float) -> None:
        self.attempts += 1
        self.seconds = round(self.seconds + seconds, 2)
        self.input_tokens += usage.input_tokens
        self.output_tokens += usage.output_tokens
        self.cached_input_tokens += usage.cached_input_tokens
        self.model = model
        self.cost_usd = cost_usd(
            model, Usage(self.input_tokens, self.output_tokens, self.cached_input_tokens)
        )

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class CallFailedError(Exception):
    def __init__(self, record: CallRecord) -> None:
        super().__init__(f"{record.label} : réponse invalide après {record.attempts} tentatives")
        self.record = record


class BudgetExceededError(Exception):
    """Le job a atteint son nombre maximal d'appels à l'IA (CLAUDE.md, règle 8)."""


class CallBudget:
    """Nombre maximal d'appels pour tout un job, relances comprises."""

    def __init__(self, max_calls: int) -> None:
        self.max_calls = max_calls
        self.used = 0

    def spend(self) -> None:
        if self.used >= self.max_calls:
            raise BudgetExceededError(f"budget de {self.max_calls} appels atteint")
        self.used += 1


type Convert[T] = Callable[[Any], tuple[T, list[str]]]


def call_validated[T](
    provider: VisionProvider,
    request: VisionRequest,
    convert: Convert[T],
    *,
    label: str,
    prompt_version: str,
    before_call: Callable[[], None] = lambda: None,
) -> tuple[T, CallRecord]:
    """`convert` transforme le JSON reçu en résultat et renvoie la liste des erreurs trouvées.

    `before_call` s'exécute avant chaque tentative : budget du job, limiteur de débit.
    """
    record = CallRecord(request.task, label, provider.name, provider.model, prompt_version)
    current = request
    for _ in range(MAX_RETRIES + 1):
        before_call()
        started = time.perf_counter()
        result = provider.complete(current)
        record.add(result.usage, result.model, time.perf_counter() - started)

        value, errors = _parse_and_convert(result.text, convert)
        if not errors and value is not None:
            record.succeeded = True
            return value, record
        record.errors.append(errors)
        current = replace(request, prompt=_retry_prompt(request.prompt, errors))
    raise CallFailedError(record)


def _parse_and_convert[T](text: str, convert: Convert[T]) -> tuple[T | None, list[str]]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        return None, [f"JSON invalide : {error}"]
    try:
        return convert(data)
    except (KeyError, TypeError, ValueError) as error:
        return None, [f"structure inattendue : {error!r}"]


def _retry_prompt(prompt: str, errors: list[str]) -> str:
    listed = "\n".join(f"- {error}" for error in errors[:20])
    return (
        f"{prompt}\n\nTa réponse précédente était invalide :\n{listed}\n"
        "Renvoie une réponse complète et corrigée, au même format."
    )
