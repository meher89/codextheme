from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# En local, les variables viennent du .env à la racine du dépôt (le même que l'application web).
# En production, elles sont fournies par l'environnement ; le fichier est alors absent et ignoré.
ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    redis_url: str = Field(alias="REDIS_URL")
    s3_endpoint: str = Field(alias="S3_ENDPOINT")
    s3_region: str = Field(alias="S3_REGION")
    s3_bucket: str = Field(alias="S3_BUCKET")
    s3_access_key: str = Field(alias="S3_ACCESS_KEY")
    s3_secret_key: str = Field(alias="S3_SECRET_KEY")
    web_url: str = Field(alias="WEB_URL")
    worker_url: str = Field("http://localhost:8000", alias="WORKER_URL")
    internal_callback_secret: str = Field(alias="INTERNAL_CALLBACK_SECRET", min_length=32)

    app_env: Literal["development", "production"] = Field("development", alias="APP_ENV")
    # IA : fournisseur configurable (CLAUDE.md, stack). Voir app/llm/factory.py.
    ai_provider: Literal["fake", "gemini", "ollama", "claude"] = Field("fake", alias="AI_PROVIDER")
    ai_model: str = Field("", alias="AI_MODEL")
    gemini_api_key: str = Field("", alias="GEMINI_API_KEY")
    ollama_url: str = Field("http://localhost:11434", alias="OLLAMA_URL")
    anthropic_api_key: str = Field("", alias="ANTHROPIC_API_KEY")
    anthropic_workspace_id: str = Field("", alias="ANTHROPIC_WORKSPACE_ID")
    # Confirme un compte payant avec accord de traitement des données (obligatoire en production).
    ai_paid_plan: bool = Field(False, alias="AI_PAID_PLAN")
    ai_requests_per_minute: int = Field(10, alias="AI_REQUESTS_PER_MINUTE", ge=1)
    # Budget d'appels du job de détection, relances comprises (CLAUDE.md, règle 8).
    ai_detection_max_calls: int = Field(3, alias="AI_DETECTION_MAX_CALLS", ge=1)
    # Budget du job de génération : environ 3 appels par section (1 essai + 2 relances).
    ai_generation_max_calls: int = Field(40, alias="AI_GENERATION_MAX_CALLS", ge=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
