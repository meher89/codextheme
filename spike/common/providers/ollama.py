"""Fournisseur Ollama : modèle installé sur la machine, gratuit et privé, mais lent sans
carte graphique dédiée (plusieurs minutes par image sur un processeur).
"""

import base64
import json

import httpx

from common.config import Settings
from common.vision import CoordinateSpace, ProviderError, Usage, VisionRequest, VisionResult

DEFAULT_MODEL = "gemma4"
TIMEOUT_SECONDS = 30 * 60


class OllamaProvider:
    name = "ollama"
    coordinate_space: CoordinateSpace = "pixels"
    # Image plus petite : le calcul se fait sur le processeur.
    max_long_edge = 1536
    max_pixels = 2_000_000

    def __init__(self, settings: Settings) -> None:
        self.model = settings.ai_model or DEFAULT_MODEL
        self._url = settings.ollama_url.rstrip("/")

    def complete(self, request: VisionRequest) -> VisionResult:
        body = {
            "model": self.model,
            "stream": False,
            "format": request.schema,
            "options": {"temperature": 0, "num_ctx": 16_384},
            "messages": [
                {"role": "system", "content": request.system},
                {
                    "role": "user",
                    # Ollama recommande de rappeler le schéma dans le prompt.
                    "content": f"{request.prompt}\n\nSchéma JSON attendu :\n"
                    f"{json.dumps(request.schema, ensure_ascii=False)}",
                    "images": [base64.b64encode(image.data).decode() for image in request.images],
                },
            ],
        }
        try:
            response = httpx.post(f"{self._url}/api/chat", json=body, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
        except httpx.ConnectError as error:
            raise ProviderError(f"Ollama injoignable sur {self._url} : est-il lancé ?") from error
        except httpx.HTTPStatusError as error:
            raise ProviderError(f"Ollama : {error.response.text}") from error

        data = response.json()
        usage = Usage(
            input_tokens=data.get("prompt_eval_count", 0),
            output_tokens=data.get("eval_count", 0),
            cached_input_tokens=data.get("prompt_eval_cached_count", 0),
        )
        return VisionResult(text=data["message"]["content"], usage=usage, model=self.model)
