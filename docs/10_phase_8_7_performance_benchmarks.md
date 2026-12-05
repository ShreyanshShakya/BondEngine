# Phase 8.7 — Performance Benchmark Register

**Status:** Benchmark coverage implemented and merged; final CI benchmark execution completed successfully on `4f7fac943f8d3dde440f49b2ce52b5e355a441d2` (PR #49).
**Measurement policy:** Non-gating, environment-specific baselines. No production SLO or capacity claim is implied.

This document inventories the Phase 8.7 benchmark coverage, defines reproducible commands, and records the limits of each measurement. The results below are tied to one GitHub Actions run and are informational rather than performance acceptance thresholds.

## 1. Coverage inventory

| Area | Test module | Workload / dimensions | Captured evidence |
|---|---|---|---|
| Existing batch baseline | `tests/performance/test_batch_pricing_benchmark.py` | 25-item yield-based batch | pytest-benchmark latency |
| Existing curve-batch baseline | `tests/performance/test_curve_batch_pricing_benchmark.py` | 25-item curve-based batch | pytest-benchmark latency |
| Batch scaling | `tests/performance/test_batch_scaling_benchmark.py` | Yield and curve batches of 1, 25, 100, 500, and 1,000 | Latency by endpoint and batch size; response summary assertions |
| API concurrency | `tests/performance/test_api_concurrency_benchmark.py` | Yield and curve single-pricing endpoints; concurrency 1, 2, 4, and 8; 32 requests per run | Aggregate elapsed time and throughput derivable as 32 / elapsed time |
| Curve registry scaling | `tests/performance/test_curve_registry_benchmark.py` | `get()` and `list_curves()` at registry sizes 10, 100, 1,000, and 5,000 | Operation latency and registry-size metadata |
| Curve registry memory | `tests/performance/test_curve_registry_memory.py` | Registry sizes 10, 100, 1,000, and 5,000 | Retained and peak Python-traced allocation; retained bytes per curve |
| Mixed API workload | `tests/performance/test_mixed_api_workload_benchmark.py` | Pricing, analytics, and yield solving; concurrency 1, 2, 4, and 8; 30 requests per run | Aggregate elapsed time, workload composition, response success, solver convergence |

## 2. Reproducible execution

Install development and API dependencies in the project environment:

```bash
python -m pip install -e ".[dev,api]"
```

Run the complete performance suite and export pytest-benchmark data:

```bash
pytest tests/performance -v --benchmark-only --benchmark-json=benchmark-results.json
```

Run focused benchmark groups when investigating a specific dimension:

```bash
pytest tests/performance/test_batch_scaling_benchmark.py -v --benchmark-only --benchmark-json=batch-scaling.json
pytest tests/performance/test_api_concurrency_benchmark.py -v --benchmark-only --benchmark-json=api-concurrency.json
pytest tests/performance/test_curve_registry_benchmark.py -v --benchmark-only --benchmark-json=registry-lookup.json
pytest tests/performance/test_mixed_api_workload_benchmark.py -v --benchmark-only --benchmark-json=mixed-workload.json
```

The memory-growth test uses `tracemalloc` and prints its measurements; it is not a pytest-benchmark fixture:

```bash
pytest tests/performance/test_curve_registry_memory.py -v -s
```

Keep raw JSON outputs with the commit SHA, Python version, dependency versions, operating system, CPU, and available memory. Compare runs only when the environments and benchmark parameters are materially equivalent.

## 3. Interpretation rules

- Treat pytest-benchmark values as measurements from the specific execution environment, not portable latency guarantees.
- For concurrency tests, aggregate requests per second can be calculated as `requests_per_run / benchmark_mean_seconds`. The benchmark's measured function includes thread-pool creation and shutdown.
- Batch scaling measures the in-process FastAPI `TestClient` path, including request/response serialization and application execution.
- API concurrency and mixed-workload tests use an in-process ASGI/TestClient path. They do not measure sockets, reverse proxies, network latency, multiple worker processes, or deployment capacity.
- Registry benchmarks measure in-memory operations and do not cover persistence, distributed coordination, or concurrent mutation contention.
- `tracemalloc` reports Python-tracked allocations. It does not represent total process RSS or all native-library allocations.
- Do not introduce hard timing or memory thresholds without stable baselines across supported CI environments and an explicit acceptance rationale.

## 4. Final execution and observed results

- Workflow: [Performance benchmarks run 47546591625](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47546591625), successful on `main` commit `4f7fac943f8d3dde440f49b2ce52b5e355a441d2`.
- Artifact: `bondforge-performance-4f7fac943f8d3dde440f49b2ce52b5e355a441d2` (benchmark JSON, environment capture, memory log and JUnit XML; 90-day retention).
- Python 3.12.16 / CPython, Linux x86_64, AMD EPYC 9V74 virtualized runner, 4 visible CPUs, 15 GiB reported memory.
- Benchmark suite: **32 benchmark cases**, all completed successfully. Registry memory suite: **4/4 passed**.

### Concurrent API and mixed-workload observations

Each concurrency benchmark ran five measured rounds. Throughput is derived from fixed requests per run divided by recorded mean elapsed time; it is aggregate in-process TestClient throughput, not network throughput.

| Workload | Concurrency | Mean elapsed | Derived aggregate throughput |
|---|---:|---:|---:|
| Yield pricing (32 requests) | 1 | 100.60 ms | 318.1 req/s |
| Yield pricing (32 requests) | 2 | 119.74 ms | 267.2 req/s |
| Yield pricing (32 requests) | 4 | 130.03 ms | 246.1 req/s |
| Yield pricing (32 requests) | 8 | 127.18 ms | 251.6 req/s |
| Curve pricing (32 requests) | 1 | 110.56 ms | 289.4 req/s |
| Curve pricing (32 requests) | 2 | 125.78 ms | 254.4 req/s |
| Curve pricing (32 requests) | 4 | 145.71 ms | 219.6 req/s |
| Curve pricing (32 requests) | 8 | 134.32 ms | 238.2 req/s |
| Mixed pricing/analytics/solver (30 requests) | 1 | 101.41 ms | 295.8 req/s |
| Mixed pricing/analytics/solver (30 requests) | 2 | 112.15 ms | 267.5 req/s |
| Mixed pricing/analytics/solver (30 requests) | 4 | 118.09 ms | 254.0 req/s |
| Mixed pricing/analytics/solver (30 requests) | 8 | 120.01 ms | 250.0 req/s |

These observations do not show throughput scaling with higher thread concurrency on this runner. The benchmark includes thread-pool creation/shutdown and exercises a shared in-process TestClient; do not extrapolate these values to Uvicorn workers, sockets, reverse proxies, or production deployments.

### Batch scaling observations

Mean elapsed time from the same run:

| Batch size | Yield batch | Curve batch |
|---:|---:|---:|
| 1 | 2.97 ms | 3.01 ms |
| 25 | 8.24 ms | 8.52 ms |
| 100 | 24.03 ms | 25.08 ms |
| 500 | 114.24 ms | 121.37 ms |
| 1,000 | 225.74 ms | 235.56 ms |

The existing 25-item baseline cases measured 8.78 ms (yield) and 9.41 ms (curve) mean in this run. The benchmark JSON also includes registry lookup/snapshot and other performance cases; the `get()` lookup measurements are below the timer's useful resolution in this environment and should not be interpreted as literal zero-cost operations.

### CurveRegistry memory observations

`tracemalloc` retained Python allocations:

| Curves | Retained bytes | Peak growth bytes | Retained bytes / curve |
|---:|---:|---:|---:|
| 10 | 22,782 | 23,526 | 2,278.20 |
| 100 | 172,882 | 174,530 | 1,728.82 |
| 1,000 | 1,547,578 | 1,556,354 | 1,547.58 |
| 5,000 | 7,600,844 | 7,641,908 | 1,520.17 |

These are Python-traced allocations for the measured fixture, not process RSS, total application memory, or a memory-capacity guarantee.

### Interpretation and limitations

- This is one CI execution on a shared virtualized runner. It is not a statistically characterized cross-run baseline.
- No p50/p95/p99 latency or production SLO is established by this run.
- Concurrency and mixed workloads use an in-process FastAPI `TestClient`; no network, socket, reverse-proxy, multi-worker or deployment capacity was measured.
- Batch measurements include the in-process request/response path. The reported means are not per-item latency.
- Registry `get()` results near timer resolution are not meaningful as exact zero-latency measurements.
- `tracemalloc` excludes native allocations and does not represent process RSS.
- Do not introduce hard timing or memory thresholds without stable repeated baselines and explicit acceptance criteria.

The raw JSON and environment/memory outputs are retained in the workflow artifact. Re-run the workflow on materially equivalent hardware before making comparative performance claims.

## 5. Merged implementation PRs

- PR #39 — batch API scaling baselines.
- PR #40 — API concurrency and throughput baselines.
- PR #41 — CurveRegistry lookup and snapshot-scaling baselines.
- PR #42 — CurveRegistry memory-growth measurements.
- PR #43 — mixed pricing, analytics, and yield-solver workloads.
