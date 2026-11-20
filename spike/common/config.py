from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SPIKE_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = SPIKE_DIR.parent
SAMPLES_DIR = SPIKE_DIR / "samples"
OUTPUT_DIR = SPIKE_DIR / "output"
PROMPTS_DIR = SPIKE_DIR / "prompts"
IR_SCHEMA_PATH = REPO_DIR / "packages" / "schema" / "ir.schema.json"

ProviderName = Literal["fake", "gemini", "ollama", "claude"]


class Settings(BaseSettings):
    """Réglages lus dans le .env à la racine du dépôt (le même que l'application)."""

    model_config = SettingsConfigDict(env_file=REPO_DIR / ".env", extra="ignore")

    ai_provider: ProviderName = Field("fake", alias="AI_PROVIDER")
    ai_model: str = Field("", alias="AI_MODEL")
    gemini_api_key: str = Field("", alias="GEMINI_API_KEY")
    ollama_url: str = Field("http://localhost:11434", alias="OLLAMA_URL")
    anthropic_api_key: str = Field("", alias="ANTHROPIC_API_KEY")
    anthropic_workspace_id: str = Field("", alias="ANTHROPIC_WORKSPACE_ID")


@lru_cache
def get_settings() -> Settings:
    return Settings()
