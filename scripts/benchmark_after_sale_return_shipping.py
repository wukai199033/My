from __future__ import annotations

import argparse
import asyncio
import concurrent.futures
from datetime import datetime
import json
import statistics
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode, urlparse, urlunparse
from pathlib import Path
from typing import Any
import websockets


def percentile(values: list[float], rate: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    index = int(round((len(values) - 1) * rate))
    return values[min(max(index, 0), len(values) - 1)]


def summarize_latencies(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {
        "avg": round(statistics.mean(ordered), 2) if ordered else 0,
        "p50": round(percentile(ordered, 0.50), 2) if ordered else 0,
        "p95": round(percentile(ordered, 0.95), 2) if ordered else 0,
        "p99": round(percentile(ordered, 0.99), 2) if ordered else 0,
        "max": round(max(ordered), 2) if ordered else 0,
    }


def build_tracking_no(tracking_prefix: str, request_index: int, mode: str) -> str:
    base = f"{tracking_prefix}{request_index:06d}"
    if mode == "submit_to_finished":
        return f"{base}OK"
    return f"{base}AA"


def fetch_after_sale_detail(base_url: str, after_sale_id: int, token: str) -> dict:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/after-sales/{after_sale_id}",
        headers={"Authorization": f"Bearer {token}"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def build_store_realtime_ws_url(base_url: str, token: str) -> str:
    parsed = urlparse(base_url.rstrip("/"))
    scheme = "wss" if parsed.scheme == "https" else "ws"
    query = urlencode({"token": token})
    return urlunparse((scheme, parsed.netloc, "/api/ws/store/orders", "", query, ""))


def fetch_after_sale_transaction_traces(base_url: str, after_sale_id: int, admin_token: str) -> list[dict]:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/admin/after-sales/{after_sale_id}/transaction-traces",
        headers={"Authorization": f"Bearer {admin_token}"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def parse_timestamp_ms(value: str | None) -> int | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    try:
        return int(datetime.fromisoformat(normalized).timestamp() * 1000)
    except ValueError:
        return None


def collect_pipeline_stage_metrics(traces: list[dict]) -> dict[str, dict[str, float]]:
    metrics: dict[str, dict[str, float]] = {}
    for trace in traces:
        branch_name = str(trace.get("branch_name") or "")
        if not branch_name.startswith("pipeline_") or str(trace.get("branch_status") or "") != "success":
            continue
        payload = trace.get("payload") or {}
        if not isinstance(payload, dict):
            continue
        stage = str(payload.get("stage") or branch_name.removeprefix("pipeline_"))
        metrics[stage] = {
            "queue_wait_ms": round(float(payload.get("queue_wait_ms") or 0), 2),
            "duration_ms": round(float(payload.get("duration_ms") or 0), 2),
            "total_ms": round(float(payload.get("queue_wait_ms") or 0) + float(payload.get("duration_ms") or 0), 2),
        }
    return metrics


def submit_return_ship_request(
    *,
    base_url: str,
    token: str,
    after_sale_id: int,
    company: str,
    tracking_no: str,
    return_address_token: str,
    request_index: int,
) -> tuple[dict, int]:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/after-sales/{after_sale_id}/return-ship",
        data=json.dumps(
            {
                "return_logistics_company": company,
                "return_tracking_no": tracking_no,
                "return_address_token": return_address_token,
            }
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Idempotency-Key": f"bench-after-sale-{request_index}-{int(time.time() * 1000)}",
        },
        method="PUT",
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        payload = json.loads(response.read().decode("utf-8"))
        status_code = response.getcode()
    return payload, status_code


async def wait_for_after_sale_finished_event(
    *,
    websocket: Any,
    after_sale_id: int,
    completion_timeout_seconds: float,
) -> dict[str, float | int | str]:
    deadline = time.perf_counter() + completion_timeout_seconds
    while True:
        remaining = deadline - time.perf_counter()
        if remaining <= 0:
            raise TimeoutError("Timed out waiting for after-sale finished event")
        message = await asyncio.wait_for(websocket.recv(), timeout=remaining)
        payload = json.loads(message)
        detail = payload.get("detail") or {}
        if (
            payload.get("type") == "after_sale.status_changed"
            and int(payload.get("after_sale_id") or 0) == after_sale_id
            and isinstance(detail, dict)
            and detail.get("status") == "finished"
        ):
            return {
                "event_type": str(payload.get("type") or ""),
                "event_status": str(detail.get("status") or ""),
                "status_version": int(detail.get("status_version") or 0),
            }


def run_once(
    *,
    base_url: str,
    token: str,
    after_sale_id: int,
    company: str,
    tracking_prefix: str,
    request_index: int,
    return_address_token: str,
    mode: str,
    completion_timeout_seconds: float,
    poll_interval_seconds: float,
    admin_token: str | None = None,
    completion_source: str = "polling",
) -> dict[str, float | int | str]:
    tracking_no = build_tracking_no(tracking_prefix, request_index, mode)
    if completion_source == "websocket" and mode != "submit_to_finished":
        completion_source = "polling"

    if completion_source == "websocket":
        ws_url = build_store_realtime_ws_url(base_url, token)

        async def _submit_and_wait() -> dict[str, float | int | str]:
            async with websockets.connect(ws_url, open_timeout=15, close_timeout=2) as websocket:
                try:
                    initial_message = await asyncio.wait_for(websocket.recv(), timeout=2)
                    initial_payload = json.loads(initial_message)
                    if initial_payload.get("type") != "connected":
                        raise RuntimeError(f"Unexpected websocket bootstrap payload: {initial_payload}")
                except TimeoutError:
                    raise TimeoutError("Timed out waiting for websocket connected event") from None

                wait_task = asyncio.create_task(
                    wait_for_after_sale_finished_event(
                        websocket=websocket,
                        after_sale_id=after_sale_id,
                        completion_timeout_seconds=completion_timeout_seconds,
                    )
                )
                try:
                    submit_started_at = time.perf_counter()
                    submit_payload, submit_status_code = await asyncio.to_thread(
                        submit_return_ship_request,
                        base_url=base_url,
                        token=token,
                        after_sale_id=after_sale_id,
                        company=company,
                        tracking_no=tracking_no,
                        return_address_token=return_address_token,
                        request_index=request_index,
                    )
                    submit_elapsed_ms = (time.perf_counter() - submit_started_at) * 1000
                    event_payload = await wait_task
                    return {
                        "payload": submit_payload,
                        "status_code": submit_status_code,
                        "submit_latency_ms": round(submit_elapsed_ms, 2),
                        "event": event_payload,
                    }
                except Exception:
                    wait_task.cancel()
                    raise

        started_at = time.perf_counter()
        completed = asyncio.run(_submit_and_wait())
        submit_payload = completed["payload"]
        event_detail = completed["event"]
        result: dict[str, float | int | str] = {
            "submit_latency_ms": float(completed["submit_latency_ms"]),
            "status_code": int(completed["status_code"]),
            "final_status": str(event_detail.get("event_status") or (submit_payload or {}).get("status") or ""),
            "completion_source": completion_source,
            "completion_latency_ms": round((time.perf_counter() - started_at) * 1000, 2),
            "event_type": str(event_detail.get("event_type") or ""),
            "event_status": str(event_detail.get("event_status") or ""),
            "status_version": int(event_detail.get("status_version") or 0),
        }
        if admin_token:
            traces = fetch_after_sale_transaction_traces(base_url, after_sale_id, admin_token)
            stage_metrics = collect_pipeline_stage_metrics(traces)
            if stage_metrics:
                result["pipeline_stage_metrics"] = stage_metrics
        return result

    started_at = time.perf_counter()
    payload, status_code = submit_return_ship_request(
        base_url=base_url,
        token=token,
        after_sale_id=after_sale_id,
        company=company,
        tracking_no=tracking_no,
        return_address_token=return_address_token,
        request_index=request_index,
    )
    submit_elapsed_ms = (time.perf_counter() - started_at) * 1000
    result: dict[str, float | int | str] = {
        "submit_latency_ms": submit_elapsed_ms,
        "status_code": status_code,
        "final_status": str(payload.get("status") or ""),
        "completion_source": completion_source,
    }
    if mode != "submit_to_finished":
        return result

    deadline = time.perf_counter() + completion_timeout_seconds
    final_status = str(payload.get("status") or "")
    poll_rounds = 0
    while time.perf_counter() < deadline:
        if final_status == "finished":
            result["completion_latency_ms"] = (time.perf_counter() - started_at) * 1000
            result["final_status"] = final_status
            return result
        time.sleep(poll_interval_seconds)
        poll_rounds += 1
        detail = fetch_after_sale_detail(base_url, after_sale_id, token)
        final_status = str(detail.get("status") or "")
        if final_status == "finished":
            result["completion_latency_ms"] = (time.perf_counter() - started_at) * 1000
            result["final_status"] = final_status
            result["poll_rounds"] = poll_rounds
            finished_at_ms = parse_timestamp_ms(str(detail.get("finished_at") or ""))
            if finished_at_ms is not None:
                observed_at_ms = int(time.time() * 1000)
                result["poll_observation_delay_ms"] = max(0, observed_at_ms - finished_at_ms)
            if admin_token:
                traces = fetch_after_sale_transaction_traces(base_url, after_sale_id, admin_token)
                stage_metrics = collect_pipeline_stage_metrics(traces)
                if stage_metrics:
                    result["pipeline_stage_metrics"] = stage_metrics
            return result

    result["completion_latency_ms"] = (time.perf_counter() - started_at) * 1000
    result["final_status"] = final_status
    result["completion_timeout"] = 1
    result["poll_rounds"] = poll_rounds
    return result


def load_cases(file_path: str) -> dict[str, object]:
    payload = json.loads(Path(file_path).read_text(encoding="utf-8"))
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("cases file must contain a non-empty 'cases' array")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark after-sale return shipping submit API.")
    parser.add_argument("--base-url", required=True, help="API base URL, e.g. http://localhost:8000")
    parser.add_argument("--token", help="Buyer bearer token")
    parser.add_argument("--after-sale-id", type=int, help="Target after-sale ID in wait_return status")
    parser.add_argument("--return-address-token", help="Signed return address token returned by after-sale detail")
    parser.add_argument("--company", default="SF", help="Logistics company code or display name")
    parser.add_argument("--tracking-prefix", default="SFBENCH", help="Tracking number prefix")
    parser.add_argument("--requests", type=int, default=50, help="Total request count. When --cases-file is set, defaults to case count")
    parser.add_argument("--concurrency", type=int, default=10, help="Concurrent workers")
    parser.add_argument("--cases-file", help="JSON file containing benchmark cases")
    parser.add_argument("--output", help="Optional JSON output file")
    parser.add_argument("--mode", choices=["submit_only", "submit_to_finished"], default="submit_only", help="Benchmark mode")
    parser.add_argument("--completion-timeout-seconds", type=float, default=20.0, help="Wait timeout for async finish mode")
    parser.add_argument("--poll-interval-seconds", type=float, default=0.5, help="Polling interval for async finish mode")
    parser.add_argument("--completion-source", choices=["polling", "websocket"], default="polling", help="Completion detection source")
    parser.add_argument("--admin-token", help="Optional admin bearer token for fetching transaction traces")
    args = parser.parse_args()

    submit_latencies: list[float] = []
    completion_latencies: list[float] = []
    status_codes: dict[int, int] = {}
    failures: list[str] = []
    final_statuses: dict[str, int] = {}
    completion_timeouts = 0
    poll_observation_delays: list[float] = []
    poll_round_values: list[float] = []
    pipeline_stage_samples: dict[str, dict[str, list[float]]] = {}
    admin_token = args.admin_token

    if args.cases_file:
        cases_payload = load_cases(args.cases_file)
        cases = cases_payload["cases"]
        if admin_token is None:
            loaded_admin_token = cases_payload.get("admin_token")
            if isinstance(loaded_admin_token, str) and loaded_admin_token:
                admin_token = loaded_admin_token
        request_plan = [
            {
                "token": str(item["buyer_token"]),
                "after_sale_id": int(item["after_sale_id"]),
                "return_address_token": str(item["return_address_token"]),
                "company": str(item.get("company") or args.company),
            }
            for item in cases
        ]
    else:
        if not args.token or not args.after_sale_id or not args.return_address_token:
            raise SystemExit("--token, --after-sale-id and --return-address-token are required when --cases-file is not provided")
        request_plan = [
            {
                "token": args.token,
                "after_sale_id": args.after_sale_id,
                "return_address_token": args.return_address_token,
                "company": args.company,
            }
            for _ in range(args.requests)
        ]

    started_at = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as executor:
        futures = [
            executor.submit(
                run_once,
                base_url=args.base_url,
                token=str(plan["token"]),
                after_sale_id=int(plan["after_sale_id"]),
                company=str(plan["company"]),
                tracking_prefix=args.tracking_prefix,
                request_index=index,
                return_address_token=str(plan["return_address_token"]),
                mode=args.mode,
                completion_timeout_seconds=args.completion_timeout_seconds,
                poll_interval_seconds=args.poll_interval_seconds,
                admin_token=admin_token,
                completion_source=args.completion_source,
            )
            for index, plan in enumerate(request_plan, start=1)
        ]
        for future in concurrent.futures.as_completed(futures):
            try:
                result = future.result()
                status_code = int(result["status_code"])
                submit_latencies.append(float(result["submit_latency_ms"]))
                status_codes[status_code] = status_codes.get(status_code, 0) + 1
                final_status = str(result.get("final_status") or "")
                final_statuses[final_status] = final_statuses.get(final_status, 0) + 1
                if "completion_latency_ms" in result:
                    completion_latencies.append(float(result["completion_latency_ms"]))
                if "poll_observation_delay_ms" in result:
                    poll_observation_delays.append(float(result["poll_observation_delay_ms"]))
                if "poll_rounds" in result:
                    poll_round_values.append(float(result["poll_rounds"]))
                stage_metrics = result.get("pipeline_stage_metrics")
                if isinstance(stage_metrics, dict):
                    for stage_name, metrics in stage_metrics.items():
                        if not isinstance(metrics, dict):
                            continue
                        samples = pipeline_stage_samples.setdefault(
                            str(stage_name),
                            {"queue_wait_ms": [], "duration_ms": [], "total_ms": []},
                        )
                        for metric_name in ("queue_wait_ms", "duration_ms", "total_ms"):
                            metric_value = metrics.get(metric_name)
                            if metric_value is not None:
                                samples[metric_name].append(float(metric_value))
                if result.get("completion_timeout"):
                    completion_timeouts += 1
            except urllib.error.HTTPError as exc:  # pragma: no cover - benchmark script
                status_codes[exc.code] = status_codes.get(exc.code, 0) + 1
                failures.append(f"HTTP {exc.code}")
            except Exception as exc:  # pragma: no cover - benchmark script
                failures.append(str(exc))
    total_elapsed = time.perf_counter() - started_at

    report = {
        "mode": args.mode,
        "total_requests": len(request_plan),
        "concurrency": args.concurrency,
        "duration_seconds": round(total_elapsed, 3),
        "qps": round(len(request_plan) / total_elapsed, 2) if total_elapsed > 0 else 0,
        "completion_source": args.completion_source,
        "poll_interval_seconds": args.poll_interval_seconds,
        "status_codes": status_codes,
        "submit_latency_ms": summarize_latencies(submit_latencies),
        "final_statuses": final_statuses,
        "failures": failures[:20],
    }
    if args.mode == "submit_to_finished":
        report["completion_latency_ms"] = summarize_latencies(completion_latencies)
        report["completion_timeouts"] = completion_timeouts
        report["poll_rounds"] = summarize_latencies(poll_round_values)
        report["poll_observation_delay_ms"] = summarize_latencies(poll_observation_delays)
        if pipeline_stage_samples:
            report["pipeline_stage_metrics"] = {
                stage_name: {
                    metric_name: summarize_latencies(values)
                    for metric_name, values in metrics.items()
                }
                for stage_name, metrics in pipeline_stage_samples.items()
            }
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
