from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from io import BytesIO
from mimetypes import guess_type
from pathlib import Path
from urllib.parse import urlsplit

from app.core.config import settings


@dataclass(frozen=True)
class ObjectInfo:
    object_key: str
    size: int
    last_modified_ts: float


def get_object_storage_driver() -> str:
    return settings.object_storage_driver.lower()


def _normalized_minio_endpoint() -> tuple[str, bool]:
    raw_endpoint = settings.minio_endpoint.strip()
    if "://" in raw_endpoint:
        parsed = urlsplit(raw_endpoint)
        endpoint = parsed.netloc or parsed.path
        secure = parsed.scheme == "https"
        return endpoint, secure
    return raw_endpoint.rstrip("/"), settings.minio_secure


def _public_minio_base_url() -> str:
    raw_endpoint = (settings.minio_public_endpoint or settings.minio_endpoint).strip()
    if "://" in raw_endpoint:
        return raw_endpoint.rstrip("/")
    scheme = "https" if settings.minio_secure else "http"
    return f"{scheme}://{raw_endpoint.rstrip('/')}"


def _normalized_public_minio_endpoint() -> tuple[str, bool]:
    raw_endpoint = (settings.minio_public_endpoint or settings.minio_endpoint).strip()
    if "://" in raw_endpoint:
        parsed = urlsplit(raw_endpoint)
        endpoint = parsed.netloc or parsed.path
        secure = parsed.scheme == "https"
        return endpoint, secure
    return raw_endpoint.rstrip("/"), settings.minio_secure


@lru_cache
def get_minio_client():
    try:
        from minio import Minio
    except ImportError as exc:  # pragma: no cover - triggered only when minio extras are missing
        raise RuntimeError("minio dependency is required when OBJECT_STORAGE_DRIVER=minio") from exc

    endpoint, secure = _normalized_minio_endpoint()
    return Minio(
        endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        secure=secure,
        region=settings.minio_region,
    )


@lru_cache
def get_minio_presign_client():
    try:
        from minio import Minio
    except ImportError as exc:  # pragma: no cover - triggered only when minio extras are missing
        raise RuntimeError("minio dependency is required when OBJECT_STORAGE_DRIVER=minio") from exc

    endpoint, secure = _normalized_public_minio_endpoint()
    return Minio(
        endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        secure=secure,
        region=settings.minio_region,
    )


def build_public_url(object_key: str) -> str:
    return f"/uploads/{object_key.lstrip('/')}"


def normalize_public_asset_url(value: str | None) -> str | None:
    if value is None:
        return None
    normalized_value = value.strip()
    if not normalized_value:
        return None
    if normalized_value.startswith("/uploads/"):
        return normalized_value
    if "://" not in normalized_value:
        return build_public_url(normalized_value)

    parsed = urlsplit(normalized_value)
    path = parsed.path.lstrip("/")
    minio_hosts = {
        _normalized_minio_endpoint()[0].lower(),
        _normalized_public_minio_endpoint()[0].lower(),
    }
    bucket_prefix = f"{settings.minio_bucket.strip('/')}/"
    if parsed.netloc.lower() in minio_hosts and path.startswith(bucket_prefix):
        object_key = path[len(bucket_prefix) :]
        return build_public_url(object_key)
    return normalized_value


def build_presigned_put_url(object_key: str, expires_seconds: int | None = None) -> str:
    if get_object_storage_driver() != "minio":
        raise RuntimeError("Presigned URLs are only available when OBJECT_STORAGE_DRIVER=minio")
    client = get_minio_presign_client()
    return client.presigned_put_object(
        settings.minio_bucket,
        object_key.lstrip("/"),
        expires=timedelta(seconds=expires_seconds or settings.object_storage_presign_expire_seconds),
    )


def _private_filesystem_root() -> Path:
    return Path(settings.payment_asset_storage_root)


def _public_filesystem_root() -> Path:
    return Path(settings.public_asset_storage_root)


def _is_private_object_key(object_key: str) -> bool:
    normalized_key = object_key.lstrip("/")
    return normalized_key.startswith("payments/") or normalized_key.startswith("_pending/")


def _filesystem_path(object_key: str, *, public: bool) -> Path:
    root = _public_filesystem_root() if public else _private_filesystem_root()
    return root.joinpath(*object_key.lstrip("/").split("/"))


def put_text_object(object_key: str, content: str) -> None:
    normalized_key = object_key.lstrip("/")
    if get_object_storage_driver() == "minio":
        client = get_minio_client()
        payload = content.encode("utf-8")
        client.put_object(
            settings.minio_bucket,
            normalized_key,
            BytesIO(payload),
            length=len(payload),
            content_type="text/plain; charset=utf-8",
        )
        return

    target_path = _filesystem_path(normalized_key, public=False)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(content, encoding="utf-8")


def put_binary_object(object_key: str, content: bytes, content_type: str | None = None) -> None:
    normalized_key = object_key.lstrip("/")
    if get_object_storage_driver() == "minio":
        client = get_minio_client()
        payload = BytesIO(content)
        client.put_object(
            settings.minio_bucket,
            normalized_key,
            payload,
            length=len(content),
            content_type=content_type or "application/octet-stream",
        )
        return

    target_path = _filesystem_path(normalized_key, public=not _is_private_object_key(normalized_key))
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(content)


def get_text_object(object_key: str) -> str:
    normalized_key = object_key.lstrip("/")
    if get_object_storage_driver() == "minio":
        client = get_minio_client()
        response = client.get_object(settings.minio_bucket, normalized_key)
        try:
            return response.read().decode("utf-8")
        finally:
            response.close()
            response.release_conn()

    return _filesystem_path(normalized_key, public=False).read_text(encoding="utf-8")


def get_binary_object(object_key: str) -> tuple[bytes, str]:
    normalized_key = object_key.lstrip("/")
    if get_object_storage_driver() == "minio":
        client = get_minio_client()
        response = client.get_object(settings.minio_bucket, normalized_key)
        try:
            content_type = response.headers.get("Content-Type") or guess_type(normalized_key)[0] or "application/octet-stream"
            return response.read(), content_type
        finally:
            response.close()
            response.release_conn()

    target_path = _filesystem_path(normalized_key, public=True)
    if not target_path.exists():
        # Backward compatibility for environments where public uploads were stored under the private asset root.
        legacy_path = _filesystem_path(normalized_key, public=False)
        if legacy_path.exists():
            target_path = legacy_path
        else:
            raise FileNotFoundError(normalized_key)
    content_type = guess_type(target_path.name)[0] or "application/octet-stream"
    return target_path.read_bytes(), content_type


def delete_object(object_key: str) -> bool:
    normalized_key = object_key.lstrip("/")
    if get_object_storage_driver() == "minio":
        client = get_minio_client()
        try:
            client.remove_object(settings.minio_bucket, normalized_key)
            return True
        except Exception:
            return False

    preferred_path = _filesystem_path(normalized_key, public=not _is_private_object_key(normalized_key))
    fallback_path = _filesystem_path(normalized_key, public=not (not _is_private_object_key(normalized_key)))
    for target_path in (preferred_path, fallback_path):
        if target_path.exists():
            target_path.unlink()
            return True
    return False


def list_object_keys(prefix: str = "") -> list[str]:
    return [item.object_key for item in list_objects(prefix)]


def list_objects(prefix: str = "") -> list[ObjectInfo]:
    normalized_prefix = prefix.lstrip("/")
    if get_object_storage_driver() == "minio":
        client = get_minio_client()
        return [
            ObjectInfo(
                object_key=item.object_name,
                size=int(item.size or 0),
                last_modified_ts=item.last_modified.timestamp() if item.last_modified is not None else 0.0,
            )
            for item in client.list_objects(settings.minio_bucket, prefix=normalized_prefix, recursive=True)
            if not item.is_dir
        ]

    root_path = _filesystem_path(normalized_prefix, public=False) if normalized_prefix else _private_filesystem_root()
    if not root_path.exists():
        return []
    storage_root = _private_filesystem_root()
    return [
        ObjectInfo(
            object_key=path.relative_to(storage_root).as_posix(),
            size=path.stat().st_size,
            last_modified_ts=path.stat().st_mtime,
        )
        for path in root_path.rglob("*")
        if path.is_file()
    ]
