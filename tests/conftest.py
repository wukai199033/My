from __future__ import annotations

import asyncio
import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api import deps
from app.api.v1 import assets, pages, payment_configs, uploads
from app.core import cache
from app.db.base import Base
from app.main import app
from app.services import object_storage, payment_gateways
from app.services.customer_service import customer_service_manager


@pytest.fixture()
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    db_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite+pysqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    cache_store: dict[str, dict] = {}
    text_store: dict[str, str] = {}

    class FakePubSub:
        def __init__(self) -> None:
            self.channels: set[str] = set()
            self.messages: list[dict[str, str]] = []

        def subscribe(self, channel: str) -> None:
            self.channels.add(channel)

        def unsubscribe(self, channel: str) -> None:
            self.channels.discard(channel)

        def push(self, channel: str, data: str) -> None:
            if channel in self.channels:
                self.messages.append({"type": "message", "data": data})

        def get_message(self, ignore_subscribe_messages: bool = True, timeout: float = 0.0):  # noqa: ARG002
            if self.messages:
                return self.messages.pop(0)
            return None

        def close(self) -> None:
            self.channels.clear()
            self.messages.clear()

    pubsubs: list[FakePubSub] = []

    class FakeRedisClient:
        def get(self, key: str):
            return text_store.get(key)

        def setex(self, key: str, ttl_seconds: int, value: str) -> None:  # noqa: ARG002
            text_store[key] = value

        def delete(self, *keys: str) -> None:
            for key in keys:
                text_store.pop(key, None)

        def set(self, key: str, value: str, ex: int | None = None, nx: bool = False):  # noqa: ARG002
            if nx and key in text_store:
                return False
            text_store[key] = value
            return True

        def publish(self, channel: str, payload: str) -> int:
            delivered = 0
            for pubsub in pubsubs:
                if channel in pubsub.channels:
                    pubsub.push(channel, payload)
                    delivered += 1
            return delivered

        def ping(self) -> bool:
            return True

        def pubsub(self) -> FakePubSub:
            pubsub = FakePubSub()
            pubsubs.append(pubsub)
            return pubsub

    fake_redis_client = FakeRedisClient()

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def fake_get_json(key: str) -> dict | None:
        return cache_store.get(key)

    def fake_set_json(key: str, value: dict, ttl_seconds: int = 900) -> None:
        del ttl_seconds
        cache_store[key] = value

    app.dependency_overrides[deps.get_db] = override_get_db
    original_get_json = pages.get_json
    original_set_json = pages.set_json
    original_payment_configs_get_json = payment_configs.get_json
    original_payment_configs_set_json = payment_configs.set_json
    original_assets_get_json = assets.get_json
    original_payment_configs_storage_driver = payment_configs.get_object_storage_driver
    original_uploads_storage_driver = uploads.get_object_storage_driver
    original_storage_driver = object_storage.get_object_storage_driver
    original_payment_gateway_remember_once = payment_gateways.remember_once
    original_cache_client = cache.redis_client
    original_after_sale_async_eager = os.environ.get("AFTER_SALE_ASYNC_EAGER")
    pages.get_json = fake_get_json
    pages.set_json = fake_set_json
    payment_configs.get_json = fake_get_json
    payment_configs.set_json = fake_set_json
    assets.get_json = fake_get_json
    payment_configs.get_object_storage_driver = lambda: "filesystem"
    uploads.get_object_storage_driver = lambda: "filesystem"
    object_storage.get_object_storage_driver = lambda: "filesystem"
    payment_gateways.remember_once = lambda *args, **kwargs: True
    cache.redis_client = fake_redis_client
    os.environ["AFTER_SALE_ASYNC_EAGER"] = "1"
    app.state.testing_session_factory = TestingSessionLocal
    asyncio.run(customer_service_manager.reset_runtime_state())

    with TestClient(app) as test_client:
        yield test_client

    asyncio.run(customer_service_manager.reset_runtime_state())
    pages.get_json = original_get_json
    pages.set_json = original_set_json
    payment_configs.get_json = original_payment_configs_get_json
    payment_configs.set_json = original_payment_configs_set_json
    assets.get_json = original_assets_get_json
    payment_configs.get_object_storage_driver = original_payment_configs_storage_driver
    uploads.get_object_storage_driver = original_uploads_storage_driver
    object_storage.get_object_storage_driver = original_storage_driver
    payment_gateways.remember_once = original_payment_gateway_remember_once
    cache.redis_client = original_cache_client
    if original_after_sale_async_eager is None:
        os.environ.pop("AFTER_SALE_ASYNC_EAGER", None)
    else:
        os.environ["AFTER_SALE_ASYNC_EAGER"] = original_after_sale_async_eager
    del app.state.testing_session_factory
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
