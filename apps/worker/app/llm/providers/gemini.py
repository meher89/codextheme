"""Fournisseur Gemini (Google). L'offre gratuite sert aux essais internes uniquement :
ses conditions autorisent Google à réutiliser les données envoyées (SPEC.md § 7).
"""

import time
from collections.abc import Callable

from google import genai
from google.genai import errors, types

from app.config import Settings
from app.llm.vision import CoordinateSpace, ProviderError, Usage, VisionRequest, VisionResult

DEFAULT_MODEL = "gemini-3.8-flash"
MAX_RETRIES = 4
# 429 = quota de l'offre gratuite dépassé ; 5xx = serveurs de Google surchargés (temporaire).
QUOTA_WAIT_SECONDS = 30
OVERLOAD_FIRST_WAIT_SECONDS = 10
RETRYABLE_CODES = {429, 500, 502, 503, 504}


def retry_wait_seconds(code: int, attempt: int) -> int:
    """Attente avant la tentative suivante : fixe pour le quota, doublée à chaque surcharge."""
    if code == 429:
        return QUOTA_WAIT_SECONDS
    return int(OVERLOAD_FIRST_WAIT_SECONDS * 2**attempt)


class GeminiProvider:
    name = "gemini"
    # Gemini est entraîné à donner ses rectangles sur une échelle de 0 à 1000.
    coordinate_space: CoordinateSpace = "per_mille"
    max_long_edge = 3072
    max_pixels = 10_000_000

    def __init__(self, settings: Settings, sleep: Callable[[float], None] = time.sleep) -> None:
        if not settings.gemini_api_key:
            raise ProviderError(
                "GEMINI_API_KEY manquant dans .env (clé gratuite : aistudio.google.com)"
            )
        self.model = settings.ai_model or DEFAULT_MODEL
        self._client = genai.Client(api_key=settings.gemini_api_key)
        self._sleep = sleep

    def complete(self, request: VisionRequest) -> VisionResult:
        parts: list[types.Part] = [
            types.Part.from_bytes(data=image.data, mime_type=image.mime_type)
            for image in request.images
        ]
        parts.append(types.Part.from_text(text=request.prompt))
        config = types.GenerateContentConfig(
            system_instruction=request.system,
            response_mime_type="application/json",
            response_json_schema=request.schema,
        )
        response = self._generate(parts, config)
        metadata = response.usage_metadata
        usage = Usage(
            input_tokens=(metadata.prompt_token_count or 0) if metadata else 0,
            # Les tokens de réflexion sont facturés comme des tokens de sortie.
            output_tokens=(
                (metadata.candidates_token_count or 0) + (metadata.thoughts_token_count or 0)
                if metadata
                else 0
            ),
            cached_input_tokens=(metadata.cached_content_token_count or 0) if metadata else 0,
        )
        return VisionResult(text=response.text or "", usage=usage, model=self.model)

    def _generate(
        self, parts: list[types.Part], config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse:
        for attempt in range(MAX_RETRIES + 1):
            try:
                return self._client.models.generate_content(
                    model=self.model,
                    contents=types.Content(role="user", parts=parts),
                    config=config,
                )
            except errors.APIError as error:
                if error.code not in RETRYABLE_CODES or attempt == MAX_RETRIES:
                    raise ProviderError(f"Gemini : {error}") from error
                wait = retry_wait_seconds(error.code, attempt)
                reason = "quota atteint" if error.code == 429 else "serveurs surchargés"
                print(f"  Gemini : {reason} ({error.code}), nouvelle tentative dans {wait} s")
                self._sleep(wait)
        raise ProviderError("Gemini : indisponible, réessayez plus tard")
