from __future__ import annotations

import argparse
import concurrent.futures
import json
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request


def percentile(values: list[float], rate: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    index = int(round((len(values) - 1) * rate))
    return values[min(max(index, 0), len(values) - 1)]


def run_once(base_url: str, token: str, page_size: int) -> tuple[float, int]:
    query = urllib.parse.urlencode({"page": 1, "page_size": page_size})
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/cart-orders?{query}",
        headers={"Authorization": f"Bearer {token}"},
        method="GET",
    )
    started_at = time.perf_counter()
    with urllib.request.urlopen(request, timeout=15) as response:
        response.read()
        status_code = response.getcode()
    elapsed_ms = (time.perf_counter() - started_at) * 1000
    return elapsed_ms, status_code


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark cart orders admin list API.")
    parser.add_argument("--base-url", required=True, help="API base URL, e.g. http://localhost:8001")
    parser.add_argument("--token", required=True, help="Admin bearer token")
    parser.add_argument("--requests", type=int, default=200, help="Total request count")
    parser.add_argument("--concurrency", type=int, default=20, help="Concurrent workers")
    parser.add_argument("--page-size", type=int, default=20, help="List page_size")
    args = parser.parse_args()

    latencies: list[float] = []
    status_codes: dict[int, int] = {}
    failures: list[str] = []

    def worker(_: int) -> tuple[float, int]:
        return run_once(args.base_url, args.token, args.page_size)

    started_at = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as executor:
        futures = [executor.submit(worker, index) for index in range(args.requests)]
        for future in concurrent.futures.as_completed(futures):
            try:
                latency_ms, status_code = future.result()
                latencies.append(latency_ms)
                status_codes[status_code] = status_codes.get(status_code, 0) + 1
            except urllib.error.HTTPError as exc:  # pragma: no cover - benchmark script
                status_codes[exc.code] = status_codes.get(exc.code, 0) + 1
                failures.append(f"HTTP {exc.code}")
            except Exception as exc:  # pragma: no cover - benchmark script
                failures.append(str(exc))
    total_elapsed = time.perf_counter() - started_at

    latencies.sort()
    report = {
        "total_requests": args.requests,
        "concurrency": args.concurrency,
        "duration_seconds": round(total_elapsed, 3),
        "qps": round(args.requests / total_elapsed, 2) if total_elapsed > 0 else 0,
        "status_codes": status_codes,
        "latency_ms": {
            "avg": round(statistics.mean(latencies), 2) if latencies else 0,
            "p50": round(percentile(latencies, 0.50), 2) if latencies else 0,
            "p95": round(percentile(latencies, 0.95), 2) if latencies else 0,
            "p99": round(percentile(latencies, 0.99), 2) if latencies else 0,
            "max": round(max(latencies), 2) if latencies else 0,
        },
        "failures": failures[:20],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
