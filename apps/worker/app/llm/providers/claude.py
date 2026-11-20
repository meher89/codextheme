"""Fournisseur Claude (API Anthropic, payante). Cible du produit."""

import base64
from typing import Literal, cast

import anthropic
from anthropic.types import ContentBlockParam, ImageBlockParam, TextBlockParam

from app.config import Settings
from app.llm.vision import CoordinateSpace, ProviderError, Usage, VisionRequest, VisionResult

DEFAULT_MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 16_000


class ClaudeProvider:
    name = "claude"
    # Les modèles Claude récents donnent des coordonnées 1:1 avec les pixels de l'image reçue.
    coordinate_space: CoordinateSpace = "pixels"
    max_long_edge = 2576
    max_pixels = 3_750_000

    def __init__(self, settings: Settings) -> None:
        if not settings.anthropic_api_key:
            raise ProviderError("ANTHROPIC_API_KEY manquant dans .env")
        self.model = settings.ai_model or DEFAULT_MODEL
        # Clé non rattachée à un workspace : Anthropic exige l'en-tête anthropic-workspace-id.
        headers = (
            {"anthropic-workspace-id": settings.anthropic_workspace_id}
            if settings.anthropic_workspace_id
            else None
        )
        self._client = anthropic.Anthropic(
            api_key=settings.anthropic_api_key, default_headers=headers
        )

    def complete(self, request: VisionRequest) -> VisionResult:
        content: list[ContentBlockParam] = [
            _image_block(image.data, image.mime_type) for image in request.images
        ]
        content.append(TextBlockParam(type="text", text=request.prompt))
        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                # Le prompt système est identique d'un appel à l'autre : mis en cache.
                system=[
                    {"type": "text", "text": request.system, "cache_control": {"type": "ephemeral"}}
                ],
                messages=[{"role": "user", "content": content}],
                output_config={"format": {"type": "json_schema", "schema": request.schema}},
            )
        except anthropic.APIError as error:
            raise ProviderError(f"Claude : {error}") from error

        if response.stop_reason in {"refusal", "max_tokens"}:
            raise ProviderError(f"Claude : réponse interrompue ({response.stop_reason})")
        text = next((block.text for block in response.content if block.type == "text"), "")
        cached = response.usage.cache_read_input_tokens or 0
        created = response.usage.cache_creation_input_tokens or 0
        usage = Usage(
            input_tokens=response.usage.input_tokens + cached + created,
            output_tokens=response.usage.output_tokens,
            cached_input_tokens=cached,
        )
        return VisionResult(text=text, usage=usage, model=self.model)


ImageMediaType = Literal["image/jpeg", "image/png", "image/gif", "image/webp"]


def _image_block(data: bytes, mime_type: str) -> ImageBlockParam:
    return ImageBlockParam(
        type="image",
        source={
            "type": "base64",
            "media_type": cast(ImageMediaType, mime_type),
            "data": base64.standard_b64encode(data).decode(),
        },
    )
