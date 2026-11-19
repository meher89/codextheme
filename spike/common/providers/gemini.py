"""Fournisseur Gemini (Google). L'offre gratuite sert aux essais internes uniquement :
ses conditions autorisent Google à réutiliser les données envoyées (SPEC.md § 7).
"""

import time

from google import genai
from google.genai import errors, types

from common.config import Settings
from common.vision import CoordinateSpace, ProviderError, Usage, VisionRequest, VisionResult

DEFAULT_MODEL = "gemini-3.8-flash"
RATE_LIMIT_RETRIES = 3
RATE_LIMIT_WAIT_SECONDS = 30


class GeminiProvider:
    name = "gemini"
    # Gemini est entraîné à donner ses rectangles sur une échelle de 0 à 1000.
    coordinate_space: CoordinateSpace = "per_mille"
    max_long_edge = 3072
    max_pixels = 10_000_000

    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key:
            raise ProviderError("GEMINI_API_KEY manquant dans .env (clé gratuite : aistudio.google.com)")
        self.model = settings.ai_model or DEFAULT_MODEL
        self._client = genai.Client(api_key=settings.gemini_api_key)

    def complete(self, request: VisionRequest) -> VisionResult:
        parts: list[types.Part] = [
            types.Part.from_bytes(data=image.data, mime_type=image.mime_type) for image in request.images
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
        for attempt in range(RATE_LIMIT_RETRIES + 1):
            try:
                return self._client.models.generate_content(
                    model=self.model, contents=types.Content(role="user", parts=parts), config=config
                )
            except errors.ClientError as error:
                # Offre gratuite : quelques requêtes par minute. On attend puis on réessaie.
                if error.code == 429 and attempt < RATE_LIMIT_RETRIES:
                    print(f"  quota Gemini atteint, nouvelle tentative dans {RATE_LIMIT_WAIT_SECONDS} s")
                    time.sleep(RATE_LIMIT_WAIT_SECONDS)
                    continue
                raise ProviderError(f"Gemini : {error}") from error
            except errors.APIError as error:
                raise ProviderError(f"Gemini : {error}") from error
        raise ProviderError("Gemini : quota épuisé, réessayez plus tard")
