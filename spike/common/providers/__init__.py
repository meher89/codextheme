from common.config import Settings
from common.vision import VisionProvider


def get_provider(settings: Settings) -> VisionProvider:
    """Crée le fournisseur choisi dans AI_PROVIDER (import à la demande : SDK optionnels)."""
    match settings.ai_provider:
        case "fake":
            from common.providers.fake import FakeProvider

            return FakeProvider()
        case "gemini":
            from common.providers.gemini import GeminiProvider

            return GeminiProvider(settings)
        case "ollama":
            from common.providers.ollama import OllamaProvider

            return OllamaProvider(settings)
        case "claude":
            from common.providers.claude import ClaudeProvider

            return ClaudeProvider(settings)
