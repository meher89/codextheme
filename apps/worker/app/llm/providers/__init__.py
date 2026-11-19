from app.config import Settings
from app.llm.vision import VisionProvider


def get_provider(settings: Settings) -> VisionProvider:
    """Crée le fournisseur choisi dans AI_PROVIDER (import à la demande : SDK optionnels)."""
    match settings.ai_provider:
        case "fake":
            from app.llm.providers.fake import FakeProvider

            return FakeProvider()
        case "gemini":
            from app.llm.providers.gemini import GeminiProvider

            return GeminiProvider(settings)
        case "ollama":
            from app.llm.providers.ollama import OllamaProvider

            return OllamaProvider(settings)
        case "claude":
            from app.llm.providers.claude import ClaudeProvider

            return ClaudeProvider(settings)
