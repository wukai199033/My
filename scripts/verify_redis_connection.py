from __future__ import annotations

import argparse
import json
import time
from uuid import uuid4

import redis

from app.core.config import settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Redis connectivity for after-sale enterprise features.")
    parser.add_argument("--redis-url", default=settings.redis_url, help="Redis URL. Defaults to REDIS_URL from settings.")
    parser.add_argument("--timeout", type=float, default=3.0, help="Socket timeout in seconds")
    args = parser.parse_args()

    client = redis.Redis.from_url(args.redis_url, decode_responses=True, socket_timeout=args.timeout)
    probe_id = uuid4().hex[:8]
    key = f"verify:after-sale:{probe_id}"
    channel = f"verify:after-sale:channel:{probe_id}"
    payload = {"probe_id": probe_id, "ts": int(time.time())}

    report: dict[str, object] = {
        "redis_url": args.redis_url,
        "ping": False,
        "set_get_delete": False,
        "pubsub": False,
    }

    pubsub = client.pubsub()
    try:
        report["ping"] = bool(client.ping())

        client.setex(key, 60, json.dumps(payload, ensure_ascii=False))
        cached = client.get(key)
        client.delete(key)
        report["set_get_delete"] = cached == json.dumps(payload, ensure_ascii=False)

        pubsub.subscribe(channel)
        deadline = time.time() + args.timeout
        while time.time() < deadline:
            message = pubsub.get_message(ignore_subscribe_messages=True, timeout=0.2)
            if message:
                break
            time.sleep(0.05)

        client.publish(channel, json.dumps(payload, ensure_ascii=False))
        matched = False
        deadline = time.time() + args.timeout
        while time.time() < deadline:
            message = pubsub.get_message(ignore_subscribe_messages=True, timeout=0.2)
            if not message:
                time.sleep(0.05)
                continue
            if message.get("type") == "message" and message.get("data") == json.dumps(payload, ensure_ascii=False):
                matched = True
                break
        report["pubsub"] = matched
    finally:
        try:
            pubsub.unsubscribe(channel)
            pubsub.close()
        except Exception:
            pass

    report["success"] = bool(report["ping"] and report["set_get_delete"] and report["pubsub"])
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
