"""Pluggable object storage.

Two backends:

* ``S3Storage`` — anything S3-compatible (AWS S3, Cloudflare R2, MinIO, B2).
  Activated when ``S3_BUCKET`` and credentials are set. Public URL is built
  from ``S3_PUBLIC_BASE_URL`` if provided, otherwise from the endpoint.
* ``LocalStorage`` — writes to ``STORAGE_LOCAL_DIR`` and serves through FastAPI
  ``StaticFiles`` mount under ``STORAGE_PUBLIC_BASE_URL``. Default backend.

The factory ``get_storage()`` picks the right one based on env. All call sites
just see ``put_bytes(key, data, content_type) -> public_url``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from loguru import logger

from app.core.config import settings


class Storage(Protocol):
    name: str

    def put_bytes(self, key: str, data: bytes, content_type: str) -> str: ...


class LocalStorage:
    name = "local"

    def __init__(self, root: Path, public_base_url: str) -> None:
        self.root = root
        self.public_base_url = public_base_url.rstrip("/")
        self.root.mkdir(parents=True, exist_ok=True)

    def put_bytes(self, key: str, data: bytes, content_type: str) -> str:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        logger.debug("local storage wrote {} bytes to {}", len(data), path)
        return f"{self.public_base_url}/{key}"


class S3Storage:
    name = "s3"

    def __init__(
        self,
        *,
        bucket: str,
        endpoint: str,
        region: str,
        access_key: str,
        secret_key: str,
        public_base_url: str,
    ) -> None:
        import boto3

        self.bucket = bucket
        self.public_base_url = public_base_url.rstrip("/") if public_base_url else ""
        self.endpoint = endpoint
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint or None,
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )

    def put_bytes(self, key: str, data: bytes, content_type: str) -> str:
        self._client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            ACL="public-read",
        )
        if self.public_base_url:
            return f"{self.public_base_url}/{key}"
        if self.endpoint:
            return f"{self.endpoint.rstrip('/')}/{self.bucket}/{key}"
        return f"https://{self.bucket}.s3.amazonaws.com/{key}"


def get_storage() -> Storage:
    if settings.s3_bucket and settings.s3_access_key and settings.s3_secret_key:
        return S3Storage(
            bucket=settings.s3_bucket,
            endpoint=settings.s3_endpoint,
            region=settings.s3_region,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            public_base_url=settings.s3_public_base_url,
        )
    return LocalStorage(
        root=Path(settings.storage_local_dir),
        public_base_url=settings.storage_public_base_url,
    )
