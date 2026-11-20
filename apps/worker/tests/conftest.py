import io
import os
from collections.abc import Iterator
from uuid import UUID, uuid4

import boto3
import pytest
from moto import mock_aws
from PIL import Image

# Valeurs de test, prioritaires sur le .env local : les tests ne touchent jamais aux vrais services.
TEST_ENV = {
    "REDIS_URL": "redis://localhost:6379/15",
    "S3_ENDPOINT": "http://s3.test",
    "S3_REGION": "us-east-1",
    "S3_BUCKET": "test-bucket",
    "S3_ACCESS_KEY": "test",
    "S3_SECRET_KEY": "test",
    "WEB_URL": "http://web.test",
    "INTERNAL_CALLBACK_SECRET": "test-secret-0123456789-0123456789-abcdef",
    # Jamais de vrai fournisseur d'IA ni de vraie clé pendant les tests.
    "APP_ENV": "development",
    "AI_PROVIDER": "fake",
    "AI_MODEL": "",
    "AI_PAID_PLAN": "false",
    "GEMINI_API_KEY": "",
    "ANTHROPIC_API_KEY": "",
}
os.environ.update(TEST_ENV)

from app.models.worker import JobRequest  # noqa: E402
from app.storage import S3Storage  # noqa: E402

USER_ID = "user_123"
PROJECT_ID = "0b6f3d4e-8f1a-4c2b-9d3e-1a2b3c4d5e6f"


def image_bytes(width: int, height: int, image_format: str = "PNG") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (240, 240, 240)).save(buffer, format=image_format)
    return buffer.getvalue()


def source_key(extension: str = "png") -> str:
    return f"users/{USER_ID}/projects/{PROJECT_ID}/source.{extension}"


def job_request(
    job_type: str = "detection", image_key: str | None = None, ir_key: str | None = None
) -> JobRequest:
    payload = {
        "jobId": str(uuid4()),
        "jobType": job_type,
        "imageKey": image_key or source_key(),
        "callbackUrl": "http://web.test/api/internal/jobs/callback",
    }
    if ir_key:
        payload["irKey"] = ir_key
    return JobRequest.model_validate(payload)


@pytest.fixture
def storage() -> Iterator[S3Storage]:
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=TEST_ENV["S3_BUCKET"])
        yield S3Storage(client, TEST_ENV["S3_BUCKET"])


@pytest.fixture
def job_id() -> UUID:
    return uuid4()
