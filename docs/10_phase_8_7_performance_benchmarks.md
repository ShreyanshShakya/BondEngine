# Phase 8.7 — Performance Benchmark Register

**Status:** Benchmark coverage implemented and merged; execution and result analysis pending final validation.
**Measurement policy:** Non-gating, environment-specific baselines. No production SLO or capacity claim is implied.

This document inventories the Phase 8.7 benchmark coverage, defines reproducible commands, and records the limits of each measurement. Benchmark implementation being merged is not evidence that a benchmark has been executed or passed.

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

## 4. Execution and result status

As of this document's creation, the benchmark modules are merged, but the newly added Phase 8.7 benchmark suite has not yet undergone the deferred final execution and quality pass. Therefore:

- No new Phase 8.7 benchmark result is claimed here.
- No p50/p95/p99, RPS, memory-capacity, or production-throughput result is claimed.
- The existing historical 25-item curve-batch CI measurement in the validation register remains a separate, commit-scoped observation.
- Final validation must execute the full test suite, all performance benchmarks, Ruff lint and format checks, strict Mypy checks, packaging/build checks, and the configured QuantLib reference workflows. Any failures must be fixed and rerun on the final candidate commit before the evidence register is updated with results.

## 5. Merged implementation PRs

- PR #39 — batch API scaling baselines.
- PR #40 — API concurrency and throughput baselines.
- PR #41 — CurveRegistry lookup and snapshot-scaling baselines.
- PR #42 — CurveRegistry memory-growth measurements.
- PR #43 — mixed pricing, analytics, and yield-solver workloads.
