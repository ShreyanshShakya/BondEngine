# BondForge — Validation Status and Evidence Register

**Specification version:** 1.2.1  
**Package version:** 0.1.0  
**Status effective:** 2026-12-05  
**Repository baseline:** `main` at `60b65ff59654e59600561dec7b0388474d23d5ef` (merge of Phase 5B PR #25).

This is the authoritative implementation and validation register. It distinguishes merged runtime functionality from tests actually executed, and separates day-count reference evidence from broader pricing/analytics validation.

## 1. Current implementation status

| Milestone | Scope | Status |
|---|---|---|
| Phase 1 | Installable package foundation, shared configuration, exceptions, enums, CI and packaging | Implemented and merged |
| Phase 2A | ISO currency precision registry and Decimal rounding | Implemented and merged (PR #17) |
| Phase 2B | Seven day-count conventions | Implemented and merged (PR #18) |
| Phase 2C | Calendars, business-day adjustment, coupon schedules, stubs, ICMA reference periods and ex-coupon eligibility | Implemented and merged (PR #19); authoritative holiday dates are caller-supplied |
| Phase 2D | Fixed-rate and zero-coupon cash-flow generation, accrued interest and yield-based pricing | Implemented and merged (PR #20) |
| Phase 3 | Zero-rate/discount-factor curves, four interpolation methods, registry and curve-based pricing | Implemented and merged (PR #21) |
| Phase 4 | Yield solver, duration, convexity, DV01 and yield-shock analytics | Implemented and merged (PR #22) |
| Phase 5A | FastAPI application foundation, dependency injection, health, request IDs and error handling | Implemented and merged (PR #24) |
| Phase 5B | Yield-based fixed-rate/zero-coupon pricing endpoint `POST /v1/pricing` | Implemented and merged (PR #25) |
| Phase 5C | Curve-based pricing API | Implemented and merged (PR #27) |
| Phase 5D | Yield solver and analytics API | Implemented and merged (PR #28) |
| Phase 6 | Batch processing | Planned |
| Phase 7 | Final validation and production hardening | Planned |

## 2. Latest verified CI evidence

The latest main commit is `60b65ff59654e59600561dec7b0388474d23d5ef`.

### Main package/test workflow
- Workflow run: [47501284003](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47501284003) (Phase 5B baseline)
- Result: **success**
- Pytest: **312 passed, 5 skipped** (Phase 5B baseline)
- Ruff lint: passed
- Ruff format: passed
- Core strict Mypy: passed
- API strict Mypy: passed
- Distribution build: passed
- Wheel-content inspection: passed
- Clean-install import check: passed

**Phase 5D post-merge CI (local verification):**
- Pytest: **397 passed** (includes 25 new Phase 5D tests + 372 existing)
- Ruff lint: passed
- Ruff format: passed
- Core strict Mypy: passed
- API strict Mypy (mypy-api.ini): passed
- Distribution build: passed

Five skipped tests are not counted as passes. The workflow result is evidence for the current main commit, not a claim that every optional reference or future acceptance suite has run.

### Day-count validation workflow
- Workflow run: [47501284032](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47501284032)
- Result: **success**
- Configured regression cases: 86
- Passed: 86
- Failed/reference-only/pending/not-supported: 0
- Numeric day-count cases executed: 72/72
- QuantLib-mapped numeric comparisons: 39/39

This is a dedicated day-count validation result. It must not be represented as comprehensive QuantLib validation of the pricing engine, yield solver, or analytics.

## 3. Functional and reference-validation coverage

| Area | Current evidence | Remaining limitation |
|---|---|---|
| Currency precision | Registry and Decimal rounding tests passed in merged CI | Broader currency-feed update governance remains operational work |
| Day-count | Seven conventions; 86-case harness passed; 39 QuantLib-mapped numeric comparisons passed | No known pending day-count harness cases |
| Calendars and schedules | Runtime tests passed; schedule reference cases were included in the Phase 2C QuantLib-enabled run | Official holiday datasets are not bundled; callers provide authoritative holidays |
| Yield-based pricing | Fixed-rate and zero-coupon pricing tests passed; two independent QuantLib dirty-price references passed in Phase 2D validation | Broader convention/instrument reference matrix remains part of Phase 7 |
| Curves | Zero-rate and direct discount-factor curves; linear-zero, linear-DF, log-linear-DF and cubic-spline interpolation; three direct QuantLib interpolation comparisons passed | Direct QuantLib cubic-spline comparison is not available through the pinned binding; broader curve reference matrix remains |
| Yield solver | Runtime and unit tests are merged and included in current main CI | Comprehensive independent QuantLib solver/reference matrix remains |
| Risk analytics | Duration, convexity, signed DV01 and deterministic yield-shock scenarios are implemented and covered by unit tests in current main CI | Full analytics reference matrix, key-rate analytics and curve-risk measures remain outside current scope |
| API | Health, yield-based pricing (`/v1/pricing`), curve-based pricing (`/v1/pricing/curve`), yield solver (`/v1/yield/solve`), and analytics (`/v1/analytics`) are implemented; API tests and strict API typing are included in CI | Batch endpoints not implemented yet |
| Property-based validation | Hypothesis coverage exists for selected day-count algorithms | Full ALG-01–ALG-08 property suite and broad generated pricing/curve/analytics invariants remain |
| End-to-end / operations | Main CI, API/core parity, packaging and import isolation are covered | Production deployment, security controls, load/performance testing and operational runbooks remain |

## 4. Day-count regression inventory

The day-count validator contains 86 configured cases:
- 72 numeric formula/reference cases.
- 14 invalid-input or validation/status cases.
- 39 numeric cases mapped to QuantLib 1.44.

Latest dedicated workflow result: 86 passed, 0 failed, 0 reference-only, 0 pending, 0 unsupported. This evidence is scoped to the day-count regression matrix.

### 30/360 US convention note

The project convention `THIRTY_360_US` maps to QuantLib `Thirty360.USA`. It is distinct from QuantLib `NASD` and `BondBasis`; those conventions must not be used as substitutes. The conditional February month-end handling and configured boundary cases are covered by the day-count harness. See [the financial conventions specification](02_financial_conventions.md).

## 5. API scope currently implemented

The API currently provides:
- `GET /health`
- `POST /v1/pricing` for fixed-rate and zero-coupon yield-based pricing.

The API delegates financial calculations to the core package and serializes monetary values and year fractions as strings. Curve-based pricing, yield solving, analytics and batch endpoints are future milestones. See [API foundation](13_api_foundation.md) and [Phase 5B pricing API](14_pricing_api_implementation.md).

## 6. Deferred work and production-readiness boundary

The following remain planned or explicitly deferred:
1. Phase 5C curve-based pricing API.
2. Phase 5D yield solver and analytics API.
3. Phase 6 batch request semantics, per-item outcomes, stable ordering, parity and performance.
4. Phase 7 broader property-based suites, QuantLib reference matrices, numerical-stability tests, end-to-end tests, performance/load testing, security review and deployment hardening.
5. Official holiday datasets for supported markets; current calendar primitives rely on caller-supplied holiday dates.
6. Forward/par curve construction, FLAT_FORWARD interpolation, curve persistence and vendor ingestion.
7. Advanced instruments such as floating-rate, inflation-linked, callable and puttable bonds; key-rate duration and curve-based DV01.

**Production readiness is not established.** Green CI validates the implemented code paths and configured checks; it does not replace market-data governance, operational controls, security review, load testing or the remaining acceptance matrix.

## 7. Validation status rules

- A specified case is not an executed test.
- A configured fixture is not a pass.
- A skipped test is not a pass.
- A CI success is scoped to the checks and commit that actually ran.
- QuantLib day-count validation does not imply QuantLib validation of pricing, curves, yield solving or analytics.
- New validation claims must include the exact commit, workflow/run, environment, command, and executed/passed/failed/skipped counts.
- Failures and incomplete states must remain visible; do not relabel them as pending or passed.

