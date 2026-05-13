from __future__ import annotations

import json
import logging
from typing import Any

import redis

from app.core.config import settings

logger = logging.getLogger(__name__)
redis_client = redis.Redis.from_url(settings.redis_url, decode_responses=True)


def get_json(key: str) -> dict[str, Any] | None:
    try:
        payload = redis_client.get(key)
        return json.loads(payload) if payload else None
    except Exception as exc:
        logger.warning("Redis get failed: %s", exc)
        return None


def set_json(key: str, value: dict[str, Any], ttl_seconds: int = 900) -> None:
    try:
        redis_client.setex(key, ttl_seconds, json.dumps(value, default=str))
    except Exception as exc:
        logger.warning("Redis set failed: %s", exc)


def delete_keys(*keys: str) -> None:
    try:
        filtered_keys = [key for key in keys if key]
        if filtered_keys:
            redis_client.delete(*filtered_keys)
    except Exception as exc:
        logger.warning("Redis delete failed: %s", exc)


def remember_once(key: str, value: str = "1", ttl_seconds: int = 600) -> bool | None:
    try:
        return bool(redis_client.set(key, value, ex=ttl_seconds, nx=True))
    except Exception as exc:
        logger.error("Redis remember_once failed: %s", exc)
        return None


def get_text(key: str) -> str | None:
    try:
        return redis_client.get(key)
    except Exception as exc:
        logger.warning("Redis get text failed: %s", exc)
        return None


def set_text(key: str, value: str, ttl_seconds: int = 900) -> None:
    try:
        redis_client.setex(key, ttl_seconds, value)
    except Exception as exc:
        logger.warning("Redis set text failed: %s", exc)


def publish(channel: str, payload: dict[str, Any]) -> None:
    try:
        redis_client.publish(channel, json.dumps(payload, default=str))
    except Exception as exc:
        logger.warning("Redis publish failed: %s", exc)
