"""Accès au stockage S3 (RustFS en local, Cloudflare R2 en production)."""

from typing import Protocol

import boto3
from botocore.config import Config
from mypy_boto3_s3 import S3Client

from app.config import Settings

# Au-delà, le fichier ne peut pas venir d'un envoi conforme (10 Mo max côté web).
MAX_DOWNLOAD_BYTES = 10 * 1024 * 1024


class ObjectTooLargeError(Exception):
    pass


class Storage(Protocol):
    def read(self, key: str, max_bytes: int) -> bytes: ...

    def write(self, key: str, data: bytes, content_type: str) -> None: ...


class S3Storage:
    def __init__(self, client: S3Client, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    def read(self, key: str, max_bytes: int) -> bytes:
        response = self._client.get_object(Bucket=self._bucket, Key=key)
        if response["ContentLength"] > max_bytes:
            raise ObjectTooLargeError(key)
        return response["Body"].read(max_bytes + 1)

    def write(self, key: str, data: bytes, content_type: str) -> None:
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)


def create_s3_client(settings: Settings) -> S3Client:
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 3}),
    )


def create_storage(settings: Settings) -> S3Storage:
    return S3Storage(create_s3_client(settings), settings.s3_bucket)
