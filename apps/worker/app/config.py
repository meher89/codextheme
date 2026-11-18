from functools import lru_cache
from pathlib import Path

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


@lru_cache
def get_settings() -> Settings:
    return Settings()
