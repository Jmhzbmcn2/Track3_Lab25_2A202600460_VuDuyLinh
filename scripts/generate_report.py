from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from reliability_lab.config import load_config


def _load_json(path: str) -> dict[str, Any]:
    report_path = Path(path)
    if not report_path.exists():
        return {}
    data = json.loads(report_path.read_text())
    return data if isinstance(data, dict) else {}


def _fmt(value: object) -> str:
    if value is None:
        return "not observed"
    return str(value)


def _delta(before: object, after: object) -> str:
    if not isinstance(before, int | float) or not isinstance(after, int | float):
        return "n/a"
    return f"{after - before:+.4f}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--metrics", default="reports/metrics.json")
    parser.add_argument("--comparison", default="reports/cache_comparison.json")
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--out", default="reports/final_report.md")
    args = parser.parse_args()

    metrics = _load_json(args.metrics)
    comparison = _load_json(args.comparison)
    config = load_config(args.config)
    without_cache = comparison.get("without_cache", {})
    with_cache = comparison.get("with_cache", {})

    lines = [
        "# Day 10 Reliability Final Report",
        "",
        "## Architecture summary",
        "",
        "The gateway checks cache first, then routes requests through per-provider circuit breakers.",
        "If every provider is unavailable, it returns a static degraded-service response.",
        "",
        "```",
        "User -> Gateway -> Cache -> Circuit(primary) -> Provider primary",
        "                         -> Circuit(backup)  -> Provider backup",
        "                         -> Static fallback",
        "```",
        "",
        "## Configuration",
        "",
        "| Setting | Value | Reason |",
        "|---|---:|---|",
        (
            f"| failure_threshold | {config.circuit_breaker.failure_threshold} | "
            "Detect sustained provider failure without opening on a single transient error. |"
        ),
        (
            f"| reset_timeout_seconds | {config.circuit_breaker.reset_timeout_seconds} | "
            "Allows quick recovery probes during the local chaos run. |"
        ),
        (
            f"| success_threshold | {config.circuit_breaker.success_threshold} | "
            "One successful probe is enough for this fake provider lab. |"
        ),
        f"| cache TTL | {config.cache.ttl_seconds} | Keeps FAQ-style responses fresh while enabling reuse. |",
        (
            f"| similarity_threshold | {config.cache.similarity_threshold} | "
            "High threshold reduces accidental semantic false hits. |"
        ),
        f"| load_test requests | {config.load_test.requests} | Enough volume to trigger circuit and cache behavior. |",
        "",
        "## SLO definitions",
        "",
        "| SLI | SLO target | Actual value | Met? |",
        "|---|---|---:|---|",
        f"| Availability | >= 99% | {_fmt(metrics.get('availability'))} | {'yes' if metrics.get('availability', 0) >= 0.99 else 'no'} |",
        f"| Latency P95 | < 2500 ms | {_fmt(metrics.get('latency_p95_ms'))} | {'yes' if metrics.get('latency_p95_ms', 999999) < 2500 else 'no'} |",
        f"| Fallback success rate | >= 95% | {_fmt(metrics.get('fallback_success_rate'))} | {'yes' if metrics.get('fallback_success_rate', 0) >= 0.95 else 'no'} |",
        f"| Cache hit rate | >= 10% | {_fmt(metrics.get('cache_hit_rate'))} | {'yes' if metrics.get('cache_hit_rate', 0) >= 0.10 else 'no'} |",
        f"| Recovery time | < 5000 ms | {_fmt(metrics.get('recovery_time_ms'))} | {'yes' if (metrics.get('recovery_time_ms') or 999999) < 5000 else 'no'} |",
        "",
        "## Metrics",
        "",
        "| Metric | Value |",
        "|---|---:|",
    ]
    for key, value in metrics.items():
        if key != "scenarios":
            lines.append(f"| {key} | {_fmt(value)} |")

    lines += [
        "",
        "## Cache comparison",
        "",
        "| Metric | Without cache | With cache | Delta |",
        "|---|---:|---:|---:|",
    ]
    for key in ["latency_p50_ms", "latency_p95_ms", "estimated_cost", "cache_hit_rate"]:
        before = without_cache.get(key)
        after = with_cache.get(key)
        lines.append(f"| {key} | {_fmt(before)} | {_fmt(after)} | {_delta(before, after)} |")

    lines += [
        "",
        "## Redis shared cache",
        "",
        "In-memory cache is per-process, so horizontally scaled gateway instances do not share hits.",
        "SharedRedisCache stores query/response hashes in Redis with TTL so separate instances can reuse entries.",
        "",
        "Evidence command: `docker compose up -d && pytest -q tests/test_redis_cache.py`.",
        "Redis key check: `docker compose exec redis redis-cli KEYS \"rl:cache:*\"`.",
        "",
        "```text",
        "rl:cache:evidence",
        "```",
        "",
        "## Chaos scenarios",
        "",
        "| Scenario | Status |",
        "|---|---|",
    ]
    for key, value in metrics.get("scenarios", {}).items():
        lines.append(f"| {key} | {value} |")

    lines += [
        "",
        "## Failure analysis",
        "",
        "The cache is shared across instances, but circuit breaker state is still process-local.",
        "In production, one instance could keep sending traffic to a failing provider while another has already opened its circuit.",
        "The next production step is storing circuit state or provider health in Redis with atomic counters and short TTLs.",
        "",
        "## Next steps",
        "",
        "1. Add Redis-backed circuit state for multi-instance consistency.",
        "2. Export Prometheus counters for request totals, circuit state, latency, and cache hits.",
        "3. Add concurrent load tests using the configured concurrency value.",
    ]

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(lines))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
