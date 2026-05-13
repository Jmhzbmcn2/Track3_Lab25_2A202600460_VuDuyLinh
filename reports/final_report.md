# Day 10 Reliability Final Report

Student: Vũ Duy Linh  
Student ID: 2A202600460

## Architecture summary

The gateway checks cache first, then routes requests through per-provider circuit breakers.
If every provider is unavailable, it returns a static degraded-service response.

```
User -> Gateway -> Cache -> Circuit(primary) -> Provider primary
                         -> Circuit(backup)  -> Provider backup
                         -> Static fallback
```

## Configuration

| Setting | Value | Reason |
|---|---:|---|
| failure_threshold | 3 | Detect sustained provider failure without opening on a single transient error. |
| reset_timeout_seconds | 2.0 | Allows quick recovery probes during the local chaos run. |
| success_threshold | 1 | One successful probe is enough for this fake provider lab. |
| cache TTL | 300 | Keeps FAQ-style responses fresh while enabling reuse. |
| similarity_threshold | 0.92 | High threshold reduces accidental semantic false hits. |
| load_test requests | 100 | Enough volume to trigger circuit and cache behavior. |

## SLO definitions

| SLI | SLO target | Actual value | Met? |
|---|---|---:|---|
| Availability | >= 99% | 0.9875 | no |
| Latency P95 | < 2500 ms | 508.08 | yes |
| Fallback success rate | >= 95% | 0.9713 | yes |
| Cache hit rate | >= 10% | 0.395 | yes |
| Recovery time | < 5000 ms | 5662.685871124268 | no |

## Metrics

| Metric | Value |
|---|---:|
| total_requests | 400 |
| availability | 0.9875 |
| error_rate | 0.0125 |
| latency_p50_ms | 220.56 |
| latency_p95_ms | 508.08 |
| latency_p99_ms | 540.19 |
| fallback_success_rate | 0.9713 |
| cache_hit_rate | 0.395 |
| circuit_open_count | 21 |
| recovery_time_ms | 5662.685871124268 |
| estimated_cost | 0.095168 |
| estimated_cost_saved | 0.158 |

## Cache comparison

| Metric | Without cache | With cache | Delta |
|---|---:|---:|---:|
| latency_p50_ms | 219.55 | 0.05 | -219.5000 |
| latency_p95_ms | 510.12 | 236.14 | -273.9800 |
| estimated_cost | 0.052346 | 0.012598 | -0.0397 |
| cache_hit_rate | 0.0 | 0.76 | +0.7600 |

## Redis shared cache

In-memory cache is per-process, so horizontally scaled gateway instances do not share hits.
SharedRedisCache stores query/response hashes in Redis with TTL so separate instances can reuse entries.

Evidence command: `docker compose up -d && pytest -q tests/test_redis_cache.py`.
Redis key check: `docker compose exec redis redis-cli KEYS "rl:cache:*"`.

```text
rl:cache:evidence
```

## Chaos scenarios

| Scenario | Status |
|---|---|
| primary_timeout_100 | pass |
| primary_flaky_50 | pass |
| all_healthy | pass |
| cache_stale_candidate | pass |

## Failure analysis

The cache is shared across instances, but circuit breaker state is still process-local.
In production, one instance could keep sending traffic to a failing provider while another has already opened its circuit.
The next production step is storing circuit state or provider health in Redis with atomic counters and short TTLs.

## Next steps

1. Add Redis-backed circuit state for multi-instance consistency.
2. Export Prometheus counters for request totals, circuit state, latency, and cache hits.
3. Add concurrent load tests using the configured concurrency value.
