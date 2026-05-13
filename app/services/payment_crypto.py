from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from uuid import uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings
from app.services.object_storage import delete_object, get_text_object, put_text_object

ENCRYPTED_PREFIX = "enc::"
OBJECT_URI_PREFIX = "object://"
SENSITIVE_MAPPING_KEYS = {
    "api_key",
    "private_key",
    "public_key",
    "api_v3_key",
    "private_key_path",
    "public_key_path",
}


def _get_fernet() -> Fernet:
    secret_source = settings.payment_secret_key or settings.jwt_secret_key
    digest = hashlib.sha256(secret_source.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret_value(plaintext: str | None) -> str | None:
    if not plaintext:
        return plaintext
    if plaintext.startswith(ENCRYPTED_PREFIX):
        return plaintext
    token = _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")
    return f"{ENCRYPTED_PREFIX}{token}"


def decrypt_secret_value(ciphertext: str | None) -> str | None:
    if not ciphertext:
        return ciphertext
    if not ciphertext.startswith(ENCRYPTED_PREFIX):
        return ciphertext
    token = ciphertext[len(ENCRYPTED_PREFIX) :]
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Invalid encrypted payment secret") from exc


def encrypt_sensitive_mapping(payload: dict | None) -> dict | None:
    if payload is None:
        return None
    result: dict = {}
    for key, value in payload.items():
        if isinstance(value, dict):
            result[key] = encrypt_sensitive_mapping(value)
        elif key in SENSITIVE_MAPPING_KEYS and isinstance(value, str):
            result[key] = encrypt_secret_value(value)
        else:
            result[key] = value
    return result


def decrypt_sensitive_mapping(payload: dict | None) -> dict | None:
    if payload is None:
        return None
    result: dict = {}
    for key, value in payload.items():
        if isinstance(value, dict):
            result[key] = decrypt_sensitive_mapping(value)
        elif key in SENSITIVE_MAPPING_KEYS and isinstance(value, str):
            result[key] = decrypt_secret_value(value)
        else:
            result[key] = value
    return result


def mask_sensitive_mapping(payload: dict | None) -> dict | None:
    if payload is None:
        return None
    result: dict = {}
    for key, value in payload.items():
        if isinstance(value, dict):
            result[key] = mask_sensitive_mapping(value)
        elif key in SENSITIVE_MAPPING_KEYS and value:
            result[key] = "***masked***"
        else:
            result[key] = value
    return result


def load_secret_value(value: str | None = None, file_path: str | None = None) -> str | None:
    if value:
        return decrypt_secret_value(value)
    if file_path:
        if file_path.startswith(OBJECT_URI_PREFIX):
            return decrypt_secret_value(get_text_object(extract_object_key(file_path)))
        try:
            return Path(file_path).read_text(encoding="utf-8")
        except OSError:
            return None
    return None


def extract_object_key(object_uri: str) -> str:
    if not object_uri.startswith(OBJECT_URI_PREFIX):
        raise ValueError("Unsupported object uri")
    return object_uri[len(OBJECT_URI_PREFIX) :]


def resolve_object_asset_path(object_uri: str) -> Path:
    object_key = extract_object_key(object_uri)
    return Path(settings.payment_asset_storage_root).joinpath(*object_key.split("/"))


def build_object_uri(object_key: str) -> str:
    return f"{OBJECT_URI_PREFIX}{object_key.lstrip('/')}"


def write_secret_asset_by_key(*, object_key: str, plaintext: str) -> str:
    put_text_object(object_key, encrypt_secret_value(plaintext) or "")
    return build_object_uri(object_key)


def delete_object_asset(object_uri: str) -> bool:
    return delete_object(extract_object_key(object_uri))


def write_secret_asset(*, object_prefix: str, file_name: str, plaintext: str) -> tuple[str, str]:
    suffix = Path(file_name or "secret.pem").suffix or ".pem"
    object_key = f"{object_prefix.rstrip('/')}/{uuid4().hex}{suffix}"
    return object_key, write_secret_asset_by_key(object_key=object_key, plaintext=plaintext)


def rsa_sha256_sign(message: str, private_key_pem: str) -> str:
    private_key = serialization.load_pem_private_key(private_key_pem.encode("utf-8"), password=None)
    signature = private_key.sign(message.encode("utf-8"), padding.PKCS1v15(), hashes.SHA256())
    return base64.b64encode(signature).decode("utf-8")


def rsa_sha256_verify(message: str, signature: str, public_key_pem: str) -> bool:
    public_key = serialization.load_pem_public_key(public_key_pem.encode("utf-8"))
    try:
        public_key.verify(base64.b64decode(signature), message.encode("utf-8"), padding.PKCS1v15(), hashes.SHA256())
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def decrypt_aes_gcm_resource(api_v3_key: str, nonce: str, ciphertext: str, associated_data: str | None = None) -> str:
    aesgcm = AESGCM(api_v3_key.encode("utf-8"))
    plaintext = aesgcm.decrypt(
        nonce.encode("utf-8"),
        base64.b64decode(ciphertext),
        associated_data.encode("utf-8") if associated_data else None,
    )
    return plaintext.decode("utf-8")
