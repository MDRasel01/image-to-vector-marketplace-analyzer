"""Storage abstraction (spec 11.3 / 20.1).

Local filesystem backend for development; an S3-compatible adapter interface is
provided so production can switch via VMIP_STORAGE_BACKEND=s3 without changing
call sites. Signed, short-lived URL generation is part of the interface
(spec 13.1); the local backend serves through an authenticated API route.
"""
from __future__ import annotations

import hashlib
import os
from abc import ABC, abstractmethod
from pathlib import Path

from .config import get_settings


class StorageBackend(ABC):
    @abstractmethod
    def put(self, key: str, data: bytes) -> str: ...

    @abstractmethod
    def get(self, key: str) -> bytes: ...

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def signed_url(self, key: str, expires_seconds: int = 300) -> str: ...


class LocalStorage(StorageBackend):
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, key: str) -> Path:
        # Prevent path traversal (UP-006 / security §14).
        if ".." in key.split("/") or key.startswith("/") or "\\" in key:
            raise ValueError("Unsafe storage key")
        normalized = os.path.normpath("/" + key).lstrip("/")
        p = (self.root / normalized).resolve()
        if not str(p).startswith(str(self.root.resolve())):
            raise ValueError("Unsafe storage key")
        return p

    def put(self, key: str, data: bytes) -> str:
        p = self._safe_path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return key

    def get(self, key: str) -> bytes:
        return self._safe_path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._safe_path(key).exists()

    def delete(self, key: str) -> None:
        p = self._safe_path(key)
        if p.exists():
            p.unlink()

    def signed_url(self, key: str, expires_seconds: int = 300) -> str:
        # Local dev: downloads are served through the authenticated API, so we
        # return the internal API path rather than a public URL.
        return f"/api/v1/storage/{key}"


class S3Storage(StorageBackend):
    """S3-compatible adapter. Requires boto3 and credentials via environment.

    This is an interface stub that raises a truthful 'unavailable' error until
    configured (spec 18.1: do not fake connectivity). To enable:
      pip install boto3 ; set VMIP_STORAGE_BACKEND=s3 and S3_* env vars.
    """

    def __init__(self) -> None:
        self._bucket = os.getenv("VMIP_S3_BUCKET")
        self._available = bool(self._bucket) and self._try_client()

    def _try_client(self) -> bool:
        try:
            import boto3  # type: ignore
            self._client = boto3.client(
                "s3",
                endpoint_url=os.getenv("VMIP_S3_ENDPOINT") or None,
                region_name=os.getenv("VMIP_S3_REGION") or None,
            )
            return True
        except Exception:
            self._client = None
            return False

    def _check(self) -> None:
        if not self._available:
            raise RuntimeError(
                "S3 storage not configured. Install boto3 and set VMIP_S3_BUCKET "
                "and credentials, or use VMIP_STORAGE_BACKEND=local."
            )

    def put(self, key: str, data: bytes) -> str:
        self._check()
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data)
        return key

    def get(self, key: str) -> bytes:
        self._check()
        return self._client.get_object(Bucket=self._bucket, Key=key)["Body"].read()

    def exists(self, key: str) -> bool:
        self._check()
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
            return True
        except Exception:
            return False

    def delete(self, key: str) -> None:
        self._check()
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def signed_url(self, key: str, expires_seconds: int = 300) -> str:
        self._check()
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": key},
            ExpiresIn=expires_seconds,
        )


_backend: StorageBackend | None = None


def get_storage() -> StorageBackend:
    global _backend
    if _backend is None:
        s = get_settings()
        _backend = S3Storage() if s.storage_backend == "s3" else LocalStorage(s.storage_dir)
    return _backend


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
