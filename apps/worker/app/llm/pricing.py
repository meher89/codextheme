"""Tarifs publics (dollars par million de tokens), pour estimer le coût d'une page.

Sources : documentation Anthropic et page de tarifs Gemini, relevées le 19/11/2026.
Les offres gratuites (Gemini free tier, Ollama local) coûtent 0 $ ; on affiche aussi
le coût « équivalent payant » pour pouvoir comparer.
"""

from dataclasses import dataclass

from app.llm.vision import Usage


@dataclass(frozen=True)
class Price:
    input: float
    output: float
    cached_input: float


PRICES: dict[str, Price] = {
    "claude-opus-5-5": Price(4.0, 20.0, 0.20),
    "claude-sonnet-5-5": Price(2.0, 10.0, 0.10),
    # Lecture du cache non publiée pour Haiku 5.5 : 10 % du prix d'entrée (règle habituelle).
    "claude-haiku-5-5": Price(0.10, 0.50, 0.01),
    # Tarif payant de Gemini 3.8 Flash jusqu'au 31/12/2026 (0 $ sur l'offre gratuite).
    "gemini-3.8-flash": Price(0.75, 3.75, 0.075),
    # Cache non publié pour Flash-Lite : 10 % du prix d'entrée (règle habituelle).
    "gemini-3.5-flash-lite": Price(0.30, 2.50, 0.03),
}


def cost_usd(model: str, usage: Usage) -> float | None:
    """Coût équivalent payant ; None si le modèle n'a pas de tarif connu (ex. Ollama local)."""
    price = PRICES.get(model)
    if price is None:
        return None
    uncached = max(usage.input_tokens - usage.cached_input_tokens, 0)
    total = (
        uncached * price.input
        + usage.cached_input_tokens * price.cached_input
        + usage.output_tokens * price.output
    )
    return round(total / 1_000_000, 6)
