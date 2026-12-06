# BondForge — Validation Status and Evidence Register

**Specification version:** 1.2.1  
**Package version:** 0.1.0  
**Status effective:** 2026-12-06  
**Validation evidence baseline:** PR #57 merge commit `b56b9f745735f6f7622940b314e7faed37e78f19`; this is the exact main-branch commit associated with the four successful submission-audit workflows recorded in Section 8. Subsequent documentation-only PRs #58 and #59 updated submission evidence and README diagrams without changing runtime implementation.

This is the authoritative implementation and validation register. It distinguishes merged runtime functionality from tests actually executed, and separates day-count reference evidence from broader pricing/analytics validation.

## 1. Current implementation status

| Milestone | Scope | Status |
|---|---|---|
| Phase 1 | Installable package foundation, shared configuration, exceptions, enums, CI and packaging | Implemented and merged |
| Phase 2A | ISO currency precision registry and Decimal rounding | Implemented and merged (PR #17) |
| Phase 2B | Seven day-count conventions | Implemented and merged (PR #18) |
| Phase 2C | Calendars, business-day adjustment, coupon schedules, stubs, ICMA reference periods and ex-coupon eligibility | Implemented and merged (PR #19); source-attributed bounded official datasets added in PR #55 |
| Phase 2D | Fixed-rate and zero-coupon cash-flow generation, accrued interest and yield-based pricing | Implemented and merged (PR #20) |
| Phase 3 | Zero-rate/discount-factor curves, four interpolation methods, registry and curve-based pricing | Implemented and merged (PR #21) |
| Phase 4 | Yield solver, duration, convexity, DV01 and yield-shock analytics | Implemented and merged (PR #22) |
| Phase 5A | FastAPI application foundation, dependency injection, health, request IDs and error handling | Implemented and merged (PR #24) |
| Phase 5B | Yield-based fixed-rate/zero-coupon pricing endpoint `POST /v1/pricing` | Implemented and merged (PR #25) |
| Phase 5C | Curve-based pricing API | Implemented and merged (PR #27) |
| Phase 5D | Yield solver and analytics API | Implemented and merged (PR #28) |
| Phase 6 | Ordered yield-based batch pricing API | Implemented and merged (PR #29; both CI workflows passed) |
| Phase 7 | Ordered curve-based batch pricing API | Implemented and merged (PR #30; both CI workflows passed) |
| Phase 8 | Final validation and hardening | Configured final CI validation complete; production readiness remains deployment-dependent and is not claimed |
| Post-Phase 8 (PRs #51–#52) | Configurable calendar bootstrap | Weekend-only calendar codes US, UK, TARGET and CUSTOM; injected calendars take precedence | Implemented; official market-holiday data is not bundled |
| Post-Phase 8 (PR #53) | Demand elasticity analytics | Optional constant-elasticity demand/revenue calculation and generalization/anti-hardcoding tests | Implemented; empirical calibration and price optimization are out of scope |
| Post-Phase 8 (PR #55) | Official holiday datasets | Versioned US SIFMA, UK England and Wales, and TARGET closure dates with strict coverage bounds | Implemented and merged; out-of-range dates fail closed |

## 2. Latest verified CI evidence

Phase 6 merged to main in commit `3438cf1667a760b708f6e82dad9aa8cfa80c1728`. Phase 7 merged to main in commit `04b169c5aedabaddeeee293d0924012af5fed460`. The Phase 7 PR head tested by CI was `d8d197e7702917ce273da765be813e784d86aaf6`.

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

**Historical Phase 5D verification (pre-merge):**
- Original implementation head: `7f9750629a871531f5156d63bd3d8757d21633e6` (before review revisions)
- Original local result: **397 passed** (372 existing + 25 Phase 5D integration tests)
- Ruff lint/format, core/API strict Mypy, distribution build, and clean-install import were reported passed on that original head.
- Review revisions add regression coverage and change exception handling; a fresh full local run is required before treating those original results as evidence for the revised head.
- PR #28 was subsequently merged. Do not treat this historical pre-merge note as evidence for Phase 6.

Five skipped tests are not counted as passes. Run 47501284003 is evidence for the Phase 5B baseline commit `60b65ff59654e59600561dec7b0388474d23d5ef`, not the current main head or the Phase 6 feature branch.

### Phase 6 batch-processing CI
- Tests workflow run: [47524213546](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47524213546) — success on Phase 6 PR head.
- Day-count workflow run: [47524213559](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47524213559) — success on Phase 6 PR head.
- Python 3.12 tests, Ruff lint/format, core and strict API Mypy, dependency consistency, distribution build, wheel inspection, clean-install import, package tests, and QuantLib day-count validation all passed.

### Phase 7 curve-batch CI
- Tests workflow run: [47525807358](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47525807358) — success on PR #30 head `d8d197e7702917ce273da765be813e784d86aaf6`.
- Day-count workflow run: [47525807180](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47525807180) — success on the same PR head.
- Python 3.12 test suite: **367 passed, 5 skipped**.
- Ruff lint and format, core strict Mypy, strict API Mypy, dependency consistency, distribution build, wheel inspection, and clean-install import all passed.
- Dedicated day-count package tests and QuantLib validation passed.
- The non-gating 25-item curve-batch benchmark recorded a mean of approximately **8.19 ms** in this CI run; this is an informational single-run baseline, not a performance SLO or comparative claim.

### Day-count validation workflow
- Workflow run: [47501284032](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47501284032)
- Result: **success**
- Configured regression cases: 86
- Passed: 86
- Failed/reference-only/pending/not-supported: 0
- Numeric day-count cases executed: 72/72
- QuantLib-mapped numeric comparisons: 39/39

This is a dedicated day-count validation result. It must not be represented as comprehensive QuantLib validation of the pricing engine, yield solver, or analytics.

### Phase 8.1 — Batch API error-boundary hardening (PR #31)
- Merged commit: `02996a0cbdc68cb7d940ba2609d7585f20dd7b0f`.
- Tested PR head: `8842d8163cfa906867f9aed6163fb2b81e85f02b`.
- Tests workflow run: [47526386128](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47526386128) — success.
- Day-count workflow run: [47526386195](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47526386195) — success.
- Python 3.12 test suite: **368 passed, 5 skipped** (2 warnings).
- Ruff lint/format, core strict Mypy, strict API Mypy, dependency consistency, distribution build, wheel inspection, and clean-install import all passed.
- The shared batch executor now isolates Pydantic request validation from calculation/response construction. A response-construction `ValidationError` is classified as a sanitized `INTERNAL_ERROR`, not a client `VALIDATION_ERROR`.

### Phase 8.2 — Pricing and analytics property validation (PR #32)
- Merged commit: `479d8442cbae50772a7893e4298b79d9074a0a03`.
- Tests workflow run: [47526670813](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47526670813) — **failure** at Ruff format check. Pytest completed successfully with **372 passed, 5 skipped**; formatting failure prevented subsequent Mypy/build steps from running.
- Day-count/reference workflow run: [47526670820](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47526670820) — success with QuantLib 1.44 installed; full package suite **423 passed**; day-count harness **86 passed, 0 failed, 0 pending, 0 unsupported** (72/72 numeric cases executed).
- Property tests therefore executed successfully in the QuantLib-enabled suite, but the merged PR's primary Tests workflow was not fully green. The formatting issue is corrected in the Phase 8.3 follow-up branch and must pass CI there.

### Phase 8.3 — Expanded QuantLib pricing, curve and analytics matrix (PR #33, merged)
- Merge commit: `ddf64664712dc4e10f579984e405c9276c163e5e`.
- Adds fixed-rate dirty-price comparisons across annual, semiannual, quarterly and monthly coupon frequencies and annual, semiannual and continuous yield compounding.
- Adds duration/convexity reference comparisons across three yield/compounding scenarios.
- Adds curve-based zero-coupon pricing parity against an independently constructed QuantLib discount curve.
- The 16 new reference cases executed and passed under QuantLib 1.44 on PR head `8ff370a23e7d670698c9ba57e44c593052dcc7e9`.
- Tests workflow run: [47527858745](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47527858745) — success; **372 passed, 6 skipped** on Python 3.12; Ruff lint/format, core/API strict Mypy, dependency consistency, distribution build, wheel inspection and clean-install import all passed.
- QuantLib-enabled validation workflow: [47527858708](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47527858708) — success; **439 passed**, 2 warnings; QuantLib **1.44**; day-count harness **86 passed, 0 failed, 0 reference-only, 0 pending, 0 unsupported** (72/72 numeric cases executed).
- Merge-triggered main Tests workflow run: [47528700671](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47528700671) — success on merge commit; Ruff lint/format, core/API strict Mypy, packaging and clean-install checks passed.
- Merge-triggered day-count workflow run: [47528700575](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47528700575) — success.
- The expanded matrix's 12 fixed-rate price combinations, 3 duration/convexity yield scenarios and 1 curve-based zero-coupon comparison all passed. The QuantLib day-count harness remains a separate 86-case validation set.

### Phase 8.4 — Numerical stability (PR #34, validation passed)
- PR #34 head tested: `d2804a1c2d78b14034219f7c17f4a764b4b67254`.
- Tests workflow run: [47529534691](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47529534691) — success; **384 passed, 6 skipped, 2 warnings** on Python 3.12.
- Ruff lint/format, core strict Mypy, strict API Mypy, dependency consistency, distribution build, wheel inspection and clean-install import all passed.
- Day-count/reference workflow run: [47529534560](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47529534560) — success; package tests passed; QuantLib day-count harness **86 passed, 0 failed, 0 reference-only, 0 pending, 0 unsupported** (72/72 numeric cases executed).
- Added explicit numerical-boundary tests for periodic compounding domain limits, near-boundary negative yields, 100-year discount-factor overflow/underflow, long-dated analytics, yield-solver recovery near a compounding boundary, face-value scale invariance and extreme zero-rate curve quotes.
- Normalizes periodic discount-factor exponent overflow to the core `CalculationError` contract instead of leaking Python `OverflowError`.
- Adds finite-result guards to duration/convexity analytics.
- These results are scoped to the exact tested PR head. The documentation-only follow-up must also pass CI before PR #34 is considered fully validated.


### Phase 8.5–8.6 — End-to-end and independent yield-solver references

- Phase 8.5 E2E integration coverage and Phase 8.6 independent yield-solver reference cases were merged in PR #36, with Ruff follow-ups in PRs #37 and #38.
- These implementation milestones are merged. Their historical CI evidence must be interpreted against the exact tested heads; the final full validation pass remains required before this register is treated as current end-to-end evidence.

### Phase 8.7 — Performance and load-test instrumentation (PRs #39–#43)

- PR #39 adds yield and curve batch-size scaling benchmarks for sizes 1, 25, 100, 500 and 1,000.
- PR #40 adds concurrent yield/curve API request benchmarks at concurrency levels 1, 2, 4 and 8.
- PR #41 adds CurveRegistry `get()` and `list_curves()` benchmarks at registry sizes 10, 100, 1,000 and 5,000.
- PR #42 adds Python `tracemalloc` memory-growth measurements for populated CurveRegistry instances.
- PR #43 adds mixed pricing, analytics and yield-solver workload benchmarks at concurrency levels 1, 2, 4 and 8.
- All five implementation PRs are merged. Per the agreed workflow, execution of the new benchmark suite and final code-quality cleanup are deferred to the final validation pass. **No new Phase 8.7 benchmark measurements or performance SLO claims are established yet.**
- Benchmark methodology, commands, measurement limitations and pending evidence are documented in [Phase 8.7 Performance Benchmark Register](10_phase_8_7_performance_benchmarks.md).


### Final validation on main — PR #49 merge commit

All three merge-triggered workflows completed successfully on `main` commit `4f7fac943f8d3dde440f49b2ce52b5e355a441d2` (2026-12-05):

| Workflow | Run | Result | Evidence |
|---|---:|---|---|
| Tests (Python 3.12) | [47546591641](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47546591641) | Success | **426 passed, 7 skipped, 3 warnings**; dependency consistency, Ruff lint/format, core strict Mypy, strict API Mypy, sdist/wheel build, wheel inspection and clean-install import all passed |
| Day-count validation | [47546591638](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47546591638) | Success | **86 passed, 0 failed, 0 reference-only, 0 pending, 0 unsupported**; 72/72 day-count cases executed |
| Performance benchmarks | [47546591625](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47546591625) | Success | 32 pytest-benchmark cases completed; 4/4 CurveRegistry memory measurements passed; evidence artifact uploaded |

The performance artifact is `bondforge-performance-4f7fac943f8d3dde440f49b2ce52b5e355a441d2` (run 47546591625; retained through 2027-03-05). It records Python 3.12.16, Linux x86_64, an Azure-hosted AMD EPYC 9V74 virtualized runner with 4 visible CPUs, and 15 GiB reported memory. Detailed measurements and limitations are recorded in [the Phase 8.7 Performance Benchmark Register](10_phase_8_7_performance_benchmarks.md).

This closes the configured final CI validation pass for the stated commit. It does not establish production readiness, network-level capacity, or production SLOs.



### Post-validation extensions — calendar bootstrap, demand elasticity and official calendars (PRs #51–#55)

The final Phase 8 validation baseline above is followed by three merged changes. These are separate feature/maintenance changes and do not retroactively change the commit tested by the Phase 8 baseline workflows.

**Calendar bootstrap (PRs #51 and #52)**
- PR #51 merge commit: `7cd3302d302a98d15a58a1711098f033488f40d6`.
- PR #52 merge commit: `c6a86dce986e1b88eeed16bf0c4c77e44a0862f7` (formatting follow-up).
- Adds configurable weekend-only calendar bootstrap for codes US, UK, TARGET and CUSTOM through `BONDFORGE_WEEKEND_ONLY_CALENDARS`; explicitly injected calendars take precedence.
- These codes identify configured calendar slots only. The bootstrap does **not** include official US, UK or TARGET public/banking/market holidays and must not be described as an authoritative market calendar.

**Demand elasticity and generalization (PR #53)**
- Merge commit: `b79d20edc290c71866860a074bce1a6d5b2953c8` (2026-12-05).
- Adds `DemandElasticityParameters`, `ElasticityResult` and `calculate_demand_elasticity()` using Decimal arithmetic.
- Implements the caller-parameterized constant-elasticity relation (Q(P)=Q_0(P/P_0)^\epsilon) and revenue (R(P)=P Q(P)). The API exposes this as an opt-in extension of `POST /v1/analytics`; when omitted, the demand-elasticity response remains null.
- The model requires positive finite reference/current prices and quantities and strictly negative elasticity. It does not estimate elasticity from data, calibrate a demand curve, select a model, or optimize price. Constant elasticity does not imply a finite interior revenue maximum.
- Adds variable-parameter and out-of-sample bond-term tests, model-identity and monotonicity checks, and API opt-in/default/validation coverage.

All merge-triggered workflows passed on the PR #53 merge commit:
| Workflow | Run | Result |
|---|---:|---|
| Tests (Python 3.12) | [47561392111](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47561392111) | Success; **455 passed, 7 skipped, 3 warnings**; Ruff lint/format, core/API strict Mypy, distribution build, wheel inspection and clean-install import passed |
| Container build | [47561392099](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47561392099) | Success; API image build and smoke test passed |
| Day-count validation | [47561392174](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47561392174) | Success |
| Performance benchmarks | [47561392164](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47561392164) | Success |

The 455-test result is the verified package-suite count on the PR #53 merge commit; PR #55 adds a subsequent test expansion. Seven skipped tests are not counted as passes. The dedicated day-count workflow remains a separate validation scope; it does not establish comprehensive QuantLib validation of pricing, curves, yield solving or analytics.


### Official holiday calendar datasets — PR #55 (merged)

PR #55 added source-attributed, versioned JSON snapshots and a bounded loader. It was merged to main in commit `3547192df845c3b757fa486605d415ca52b5f401`. The PR-head validation evidence below is scoped to the exact tested SHA and the post-merge workflows are recorded separately.

| Code | Exact scope | Source | Coverage |
|---|---|---|---|
| US | SIFMA-recommended full-day closes for US-dollar fixed-income markets; early closes are excluded from the holiday set | SIFMA | 2024–2027 |
| UK | England and Wales bank holidays only | GOV.UK | 2024–2028 |
| TARGET | ECB dates explicitly marked as TARGET closing days; other ECB public holidays are excluded | ECB | 2024–2028 |

Implementation contract:
- Dataset files are packaged JSON resources with schema version, dataset version, source attribution, retrieval date, scope, coverage bounds and sorted ISO dates.
- `official_calendar(code)` returns an immutable `HolidayCalendar` with source/version/coverage metadata.
- A date outside the bundled range raises `CalendarDataRangeError`; no weekend-only fallback is used for a bounded official calendar.
- API bootstrap is opt-in through `BONDFORGE_OFFICIAL_CALENDARS`; existing weekend-only bootstrap remains separate. Explicit calendar injection takes precedence.
- The current coverage is intentionally finite. Every adjusted payment date in a schedule must fall inside the selected official calendar's range; dataset expansion is required before using schedules that cross a boundary.
- The SIFMA data represents recommended US-dollar fixed-income market full closes, not NYSE trading days or a statutory federal holiday list. Early closes remain business days for this boolean calendar API, consistent with SIFMA's note that early closes do not change settlement closing times.
- UK data is England and Wales only. TARGET data includes only ECB entries explicitly marked as TARGET closing days.

Independent source pages consulted: SIFMA holiday schedule and archive, GOV.UK bank holidays, and the ECB public-holiday page.
PR #55 CI evidence on tested head `bce1725d18d82d1ad42109027ebef651f1ec3d5e`:

| Workflow | Run | Result |
|---|---:|---|
| Tests (Python 3.12) | [47563796244](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47563796244) | Success; **468 passed, 7 skipped, 4 warnings**; Ruff lint/format, core/API strict Mypy, distribution build, wheel resource inspection and clean-install imports passed |
| Day-count validation | [47563796111](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47563796111) | Success; package suite **576 passed, 4 warnings**; dedicated day-count harness **86 passed, 0 failed, 0 reference-only, 0 pending, 0 unsupported** (72/72 numeric cases executed) |
| Container Build | [47563796080](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47563796080) | Success; API image build and smoke test passed |
| Performance benchmarks | [47563796132](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47563796132) | Success; **32 benchmark tests passed, 4 skipped**; 4/4 CurveRegistry memory measurements passed |

The Tests workflow's wheel inspection explicitly verifies all three JSON holiday resources are present in the built wheel; the clean-install check loads each calendar from the installed wheel. These results are scoped to the exact PR head above. Post-merge main workflows on `3547192df845c3b757fa486605d415ca52b5f401` all completed successfully: Tests run `47564518321` (**468 passed, 7 skipped, 4 warnings**), day-count validation run `47564518334`, container build run `47564518306`, and performance benchmarks run `47564518513`. Any subsequent code changes require fresh CI evidence before merge.


## 3. Functional and reference-validation coverage

| Area | Current evidence | Remaining limitation |
|---|---|---|
| Currency precision | Registry and Decimal rounding tests passed in merged CI | Broader currency-feed update governance remains operational work |
| Day-count | Seven conventions; 86-case harness passed; 39 QuantLib-mapped numeric comparisons passed | No known pending day-count harness cases |
| Calendars and schedules | Runtime tests and configurable weekend-only bootstrap are merged; PR #55 added source-attributed bounded official datasets and fail-closed range behavior | Current official data coverage is US 2024–2027, UK 2024–2028, TARGET 2024–2028; ongoing annual source review and dataset extension remain required |
| Yield-based pricing | Fixed-rate and zero-coupon pricing tests passed; two independent QuantLib dirty-price references passed in Phase 2D validation | Broader convention/instrument reference matrix remains part of Phase 8 |
| Curves | Zero-rate and direct discount-factor curves; linear-zero, linear-DF, log-linear-DF and cubic-spline interpolation; three direct QuantLib interpolation comparisons passed | Direct QuantLib cubic-spline comparison is not available through the pinned binding; broader curve reference matrix remains |
| Yield solver | Runtime and unit tests are merged and included in current main CI | Comprehensive independent QuantLib solver/reference matrix remains |
| Risk analytics | Duration, convexity, signed DV01, deterministic yield-shock scenarios and optional constant-elasticity demand/revenue analytics are implemented and covered by tests in current main CI | Full analytics reference matrix, empirical demand calibration, price optimization, key-rate analytics and curve-risk measures remain outside current scope |
| API | Health, single pricing, curve pricing, yield solving, analytics and both batch endpoints are merged; Phase 8.5 E2E integration coverage is merged | Phase 8.7 adds non-gating in-process batch, concurrency, registry, memory and mixed-workload benchmark instrumentation; execution and production-network load validation remain pending |
| Property-based validation | Hypothesis coverage exists for selected day-count algorithms | Full ALG-01–ALG-08 property suite and broad generated pricing/curve/analytics invariants remain |
| End-to-end / operations | Main CI, API/core parity, packaging and import isolation are covered; API security/container baselines and an operations runbook are merged | Final container runtime verification, full load/performance testing, and environment-specific production controls remain |

## 4. Day-count regression inventory

The day-count validator contains 86 configured cases:
- 72 numeric formula/reference cases.
- 14 invalid-input or validation/status cases.
- 39 numeric cases mapped to QuantLib 1.44.

Latest dedicated workflow result: 86 passed, 0 failed, 0 reference-only, 0 pending, 0 unsupported. This evidence is scoped to the day-count regression matrix.

### 30/360 US convention note

The project convention `THIRTY_360_US` maps to QuantLib `Thirty360.USA`. It is distinct from QuantLib `NASD` and `BondBasis`; those conventions must not be used as substitutes. The conditional February month-end handling and configured boundary cases are covered by the day-count harness. See [the financial conventions specification](02_financial_conventions.md).

## 5. API implementation scope

Merged API endpoints on the current main baseline:
- `GET /health`
- `POST /v1/pricing` for yield-based pricing.
- `POST /v1/pricing/curve` for curve-based pricing.
- `POST /v1/yield/solve` for yield solving (PR #28).
- `POST /v1/analytics` for bond risk analytics (PR #28), with optional demand-elasticity inputs and output (PR #53).

Phase 5D delegates financial calculations to the core analytics package. Numeric outputs are serialized as strings. Phase 6 adds `POST /v1/pricing/batch`; Phase 7 adds `POST /v1/pricing/curve/batch`; both are merged. See [the curve batch API contract](18_curve_batch_pricing_api.md). See [API foundation](13_api_foundation.md) and the Phase 5B–5D endpoint contracts.

## 6. Deferred work and production-readiness boundary

The configured final Phase 8 validation pass is complete on the commit recorded above. The following remain planned or explicitly deferred:
1. Target-environment production readiness: external identity, TLS/ingress, rate limiting, durable curve state, monitoring, backup/recovery, operational ownership and environment-specific security review. The merged container baseline and runbook are not substitutes for these controls.
2. Extend official holiday datasets beyond their initial coverage and review source changes annually; US/UK/TARGET weekend-only bootstrap remains available separately for development.
3. Forward/par curve construction, FLAT_FORWARD interpolation, curve persistence and vendor ingestion.
4. Advanced instruments such as floating-rate, inflation-linked, callable and puttable bonds; key-rate duration and curve-based DV01.

**Production readiness is not established.** Green CI validates the implemented code paths and configured checks; it does not replace market-data governance, operational controls, security review, load testing or the remaining acceptance matrix.

## 7. Validation status rules

- A specified case is not an executed test.
- A configured fixture is not a pass.
- A skipped test is not a pass.
- A CI success is scoped to the checks and commit that actually ran.
- QuantLib day-count validation does not imply QuantLib validation of pricing, curves, yield solving or analytics.
- New validation claims must include the exact commit, workflow/run, environment, command, and executed/passed/failed/skipped counts.
- Failures and incomplete states must remain visible; do not relabel them as pending or passed.



## 8. Latest main-branch verification — PR #57 submission-audit baseline

The latest verified submission baseline is main commit `b56b9f745735f6f7622940b314e7faed37e78f19`, the PR #57 merge commit. All four merge-triggered workflows completed successfully on this exact commit (2026-12-06):

| Workflow | Run | Result |
|---|---:|---|
| Tests (Python 3.12) | [47607765390](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47607765390) | Success; **468 passed, 7 skipped, 4 warnings**. Dependency consistency, non-mutating Ruff lint, Ruff format check (83 files), core/API strict Mypy, distribution build, wheel inspection and clean-install imports passed |
| Day-count validation | [47607765343](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47607765343) | Success; package suite **576 passed, 4 warnings**; dedicated day-count harness **86 passed, 0 failed, 0 reference-only, 0 pending, 0 unsupported** (72/72 numeric cases executed; 39 QuantLib-mapped numeric comparisons) |
| Container Build | [47607765394](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47607765394) | Success; image build, `make run`, hardened-container smoke test and HTTP security-header checks passed. The sample pricing flow completed in **3 seconds** against the 180-second limit; clean price 1013.43 and dirty price 1013.57 were returned, and the dirty-price identity was verified |
| Performance benchmarks | [47607765355](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47607765355) | Success; **32 benchmark tests passed, 4 skipped**; 4/4 CurveRegistry memory measurements passed; evidence artifact uploaded |

The Tests workflow on this baseline runs `ruff check` without `--fix`, so lint verification is non-mutating. Ruff formatting also passed with 83 files already formatted. The four pytest warnings are deprecation warnings; they did not fail the workflows.

The performance workflow confirms execution of the benchmark suite and registry memory measurements. The numerical latency figures in `SUBMISSION.md` remain explicitly attributed to their original measurement run and environment; the latest run is fresh suite-execution evidence, not a replacement measurement table.

These results are scoped to the exact commit and checks listed. Seven skipped tests are not counted as passes. The day-count harness validates day-count conventions only; it does not imply full QuantLib validation of pricing, curves, yield solving or analytics. Production readiness and network-level capacity are not established.
