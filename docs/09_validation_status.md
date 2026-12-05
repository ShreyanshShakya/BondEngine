# BondForge – Validation Status and Evidence Register

**Specification version:** 1.2.1  
**Package version:** 0.1.0  
**Status effective:** 2026-12-05  
**Overall status:** Phase 2A–2D are merged and CI-verified. Phase 3 zero-rate/discount-factor curves, four interpolation methods, in-memory registry, and curve-based pricing are implemented in open PR #21; both latest CI workflows passed.

This document is the authoritative status register for the repository. It separates specification work, static review, configured test cases, executed runtime tests, and independent reference results. A case being specified or configured is not evidence that it passed.

---

## 1. Repository Evidence Boundary

At the status date, the repository contains the README, eight normative specification documents (docs/01 through docs/08), quantlib_validation_fixed.py, and an installable BondForge package (v0.1.0) with the following structure:

- src/bondforge/__init__.py – package version exposure and public Bond/pricing API exports
- src/bondforge/exceptions.py – shared exception hierarchy
- src/bondforge/enums.py – all API specification enumerations with correct COMPOUNDING_PERIODS mapping
- src/bondforge/config.py – minimal immutable runtime configuration (BONDFORGE_ENV, BONDFORGE_LOG_LEVEL)
- src/bondforge/currencies/registry.py and __init__.py – immutable ISO 4217 currency precision registry and public API
- src/bondforge/resources/currency_precision.json – pinned SIX List One snapshot with 155 supported currency codes
- src/bondforge/day_count.py – seven production day-count conventions with Decimal year-fraction results
- src/bondforge/calendars.py – immutable holiday calendar primitives and business-day adjustment
- src/bondforge/schedule.py – contractual/adjusted coupon schedules, stub handling, ICMA reference periods, ex-coupon dates and cash-flow eligibility
- src/bondforge/instruments.py – immutable validated fixed-rate and zero-coupon Bond model
- src/bondforge/pricing.py – yield- and curve-based cash-flow PV, accrued interest, ex-coupon pricing, and currency-aware price finalization
- src/bondforge/market_data/ – immutable curve models, tenor parsing, zero-rate/DF construction, interpolation, validation, and in-memory registry
- src/bondforge/py.typed – PEP 561 type information marker
- tests/unit/ – package, configuration, exceptions, enums, currency-registry, and day-count tests
- tests/reference/test_day_count_quantlib.py – direct QuantLib reference comparisons for all seven day-count conventions
- tests/reference/test_schedule_quantlib.py – optional QuantLib regular schedule date comparisons
- tests/reference/test_pricing_quantlib.py – fixed-rate and zero-coupon dirty-price comparisons against QuantLib 1.44
- tests/unit/test_market_data.py – curve construction, validation, interpolation, registry, and curve-pricing tests
- tests/reference/test_market_data_quantlib.py – QuantLib interpolation comparisons
- tests/unit/test_calendars.py and tests/unit/test_schedule.py – calendar and schedule runtime tests
- tests/unit/test_instruments.py and tests/unit/test_pricing.py – bond validation and yield-based pricing tests
- .github/workflows/tests.yml – GitHub Actions CI (pytest, Ruff, Mypy, build and wheel-content verification)
- pyproject.toml – PEP 621 package metadata and bundled currency-resource inclusion

The repository does not yet contain:
- Curve construction/interpolation, yield solver, analytics, and API runtime modules.
- Bundled official US/UK/TARGET holiday data. Calendar instances require caller-supplied authoritative holiday dates.
- The full pricing-reference, curve, solver, analytics, API, and algorithm-family property-based test suites.

The validation script is a standalone day-count harness, not a production pricing engine or a complete project test suite. The repository inventory above is the evidence boundary for the status statements below.

---

## 2. Status Vocabulary

| Status | Meaning | What it does not mean |
|---|---|---|
| **SPECIFIED** | Normative behavior, fixtures, or acceptance criteria are written in the documents. | The behavior has not thereby been implemented or tested. |
| **STATIC_CHECKED** | A targeted source/document assertion or consistency check was performed and its result is recorded in a PR or validation note. | No Python runtime, integration, numerical, or QuantLib execution is implied. |
| **CONFIGURED_NOT_EXECUTED** | A case, regression ID, or reference expectation exists in the validator/specification. | It is not a PASS and is not execution evidence. |
| **EXECUTION_UNVERIFIED** | Implementation or a test/workflow command is present, but independently inspectable execution output has not been recorded. | It is not a PASS, FAIL, or proof that the command executed. |
| **EXECUTED_PASS** | The test was actually run in the stated environment and all required assertions passed; retain the run output and environment details. | Does not imply other unrun suites passed. |
| **EXECUTED_FAIL** | The test was actually run and at least one required assertion failed. | Must not be re-labelled pending or omitted from totals. |
| **NOT_IMPLEMENTED** | The runtime component or corresponding executable suite is absent from the repository. | It cannot be counted as a pass or as an executed test. |
| **PENDING** | Required execution or evidence has not yet been produced. | It is not a provisional PASS. |

A PASS status is reserved for an actually executed numeric/assertion comparison. Static assertions, code review, fixture definitions, case IDs, and acceptance-table entries must not be counted as runtime passes.

---

## 3. Current Validation State

| Area | Current state | Evidence and limitation |
|---|---|---|
| Eight v1.2.1 specification documents | **SPECIFIED** | Documents define instrument, convention, schedule, pricing, analytics, API, invariant, and market-data contracts. |
| BF-01–BF-13 remediation PRs | **SPECIFIED** | The specification changes and their targeted checks are recorded in the corresponding pull requests. |
| Targeted PR-level static assertions | **STATIC_CHECKED** | Individual remediation PRs report scoped static assertions. These are not a single end-to-end test run and do not establish runtime correctness. |
| Day-count validation harness | **EXECUTED_PASS** | 86/86 cases passed against QuantLib 1.44; 72/72 numeric day-count cases executed, with no failures or incomplete statuses. [PR #18 CI run](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47395654228). |
| Stable regression inventory | **EXECUTED_PASS** | All 86 stable regression cases passed in [PR #17 day-count CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47393604762). |
| QuantLib day-count references | **EXECUTED_PASS** | All 39 configured QuantLib-mapped numeric cases passed with QuantLib 1.44 in [PR #17 day-count CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47393604762). |
| Package foundation (v0.1.0) | **EXECUTED_PASS** | Python 3.12.16, [GitHub Actions run #8](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215), commit 213ec5f2291525983bc7180021246036fb661f65: editable install and imports passed; the built wheel was inspected, contains `bondforge/py.typed`, and clean-installed with version 0.1.0. |
| Unit test suite | **EXECUTED_PASS** | Phase 3 latest base CI: 235 passed, 4 optional QuantLib reference modules skipped; validation CI: 285 passed with QuantLib 1.44, including three direct curve interpolation comparisons, two pricing references, and three schedule date comparisons. [PR #21 package CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47477059108) and [PR #21 validation CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47477059064). |
| Ruff linting | **EXECUTED_PASS** | `ruff check src/bondforge tests` passed in [PR #21 package CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47477059108). |
| Ruff formatting | **EXECUTED_PASS** | `ruff format --check src/bondforge tests`: 32 files already formatted in [PR #21 package CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47477059108). |
| Mypy strict type checking | **EXECUTED_PASS** | `mypy --strict src/bondforge`: no issues found in 16 source files in [PR #21 package CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47477059108). |
| Distribution build | **EXECUTED_PASS** | `python -m build` produced the 0.1.0 sdist and wheel; wheel verification confirmed `bondforge/resources/currency_precision.json` and `bondforge/py.typed`, followed by a clean-target install/import, in [PR #17 CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47393604906). |
| GitHub Actions implementation workflow | **EXECUTED_PASS** | Both latest [PR #21 package CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47477059108) and [PR #21 validation CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47477059064) completed successfully. |
| Schedule/calendar runtime | **IMPLEMENTED / EXECUTED_PASS** | PR #19 CI: 199 base tests passed (2 optional QuantLib modules skipped); 244 tests passed with QuantLib 1.44, including three direct QuantLib schedule date comparisons. Ruff lint/format, Mypy strict, build, wheel inspection and clean-install import passed. Official holiday data remains caller-supplied. |
| Yield-based cash-flow pricing and accrued interest | **IMPLEMENTED / EXECUTED_PASS** | PR #20 adds Bond validation, fixed/zero-coupon yield PV, accrued interest, ex-coupon entitlement, and currency rounding. Latest CI: 216 base tests passed (3 optional QuantLib modules skipped); 263 tests passed with QuantLib 1.44. Two independent dirty-price comparisons (fixed-rate ACT/ACT ICMA and zero-coupon ACT/365 Fixed) passed. |
| Zero-rate/discount-factor curve construction and interpolation | **IMPLEMENTED / EXECUTED_PASS** | Phase 3 PR #21 implements zero-rate and direct-DF curves, four interpolation methods, origin/short-end behavior, no-extrapolation, currency validation, and the in-memory registry. Latest CI: 235 base tests passed; 285 passed with QuantLib 1.44. Three direct QuantLib comparisons passed for linear-zero, linear-DF, and log-linear-DF. Cubic spline has deterministic unit coverage; direct QuantLib cubic comparison is unavailable in the QuantLib 1.44 Python binding. |
| Yield-solver tests | **NOT_IMPLEMENTED** | BF-06 defines the solver contract; there is no solver runtime implementation or executable test suite. |
| Duration, convexity, and sensitivity tests | **NOT_IMPLEMENTED** | Analytics acceptance requirements are specified; executable analytics tests are absent. |
| API/Pydantic/FastAPI tests | **NOT_IMPLEMENTED** | Schema contracts are documented; API runtime and tests are absent. |
| Currency precision registry | **IMPLEMENTED / EXECUTED_PASS** | Immutable registry, 155-code pinned ISO baseline, strict JSON overlay, fail-closed loading, diagnostics, and Decimal `ROUND_HALF_UP` rounding merged in PR #17; tests passed in [PR #17 CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47393604906). |
| Production day-count engine | **IMPLEMENTED / EXECUTED_PASS** | Seven conventions implemented in `bondforge.day_count`, returning Decimal year fractions. 207 tests passed with QuantLib 1.44; 42 direct QuantLib comparisons cover all seven conventions in [PR #18 CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47395654228). | 
| Hypothesis/property-based suites ALG-01–ALG-08 | **PARTIAL / EXECUTED_PASS** | Independent Hypothesis oracles are implemented and executed for ACT/ACT ISDA and ACT/ACT ICMA; the full ALG-01–ALG-08 algorithm-family property suites remain pending. |
| End-to-end pricing/reference parity | **PARTIAL / EXECUTED_PASS** | Two representative yield-based dirty-price cases passed direct QuantLib 1.44 comparison. Phase 3 adds settlement-normalized curve pricing and three direct interpolation references; flat-curve equivalence and settlement normalization tests passed. Broad instrument/convention matrices, solver, and analytics parity remain pending. |

---

## 4. Configured Day-Count Regression Inventory

The current validator contains 72 numeric formula/reference rows. Stable identifiers bring the total regression inventory to 86:

| Group | Configured cases | Composition |
|---|---:|---|
| BF-01 | 14 | 13 numeric formula cases + 1 invalid-input case |
| BF-02 | 12 | 12 numeric formula cases |
| BF-03 | 15 | 8 numeric formula cases + 7 invalid-input cases |
| BF-08 | 6 | Aggregate validation-exit contract cases |
| BF-10 | 26 | QuantLib numerical cases for ACT/ACT ISDA, ACT/ACT ICMA, and 30E/360 ISDA |
| General day-count | 13 | ACT/360, ACT/365 Fixed, 30/360 US (9), and 30E/360 European (2) |
| **Total** | **86** | **72 numeric rows + 14 invalid-input/status cases** |

The 39 QuantLib-mapped numeric cases comprise the 26 BF-10 cases plus 13 general day-count reference cases. The general group includes ACT/360, ACT/365 Fixed, nine 30/360 US cases, and two 30E/360 European cases. All 86 configured regression cases have now executed successfully against the pinned QuantLib 1.44 reference runtime where applicable.

### 4.1 Current Execution Evidence (2026-12-04)

**Environment:** Python 3.12.16, QuantLib 1.44, GitHub Actions `ubuntu-latest`.

**Command executed:**
```bash
python quantlib_validation_fixed.py
```

**Exit code:** 0 (success). [PR #17 day-count CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47393604762)

**Current results:**
- PASS: 86
- FAIL: 0
- REF: 0
- PENDING: 0
- NOT_SUPPORTED: 0
- Total configured: 86
- Total executed: 86
- Numeric day-count cases executed: 72/72
- QuantLib-mapped numeric comparisons passed: 39/39

**Regression group results:**
- BF-01 (ACT/ACT ISDA): 14 passed
- BF-02 (30E/360 ISDA): 12 passed
- BF-03 (ACT/ACT ICMA): 15 passed
- BF-08 (Validation exit contract): 6 passed
- BF-10 (QuantLib numerical): 26 passed
- General day-count: 13 passed, including all nine 30/360 US cases.

---

## 5. 30/360 US Specification Correction

### 5.1 Inconsistency Identified

The previous documentation labeled `THIRTY_360_US` as “30/360 US (NASD)” and described it as equivalent to ISDA 2006 Section 4.16(f). That mapping was imprecise: the implementation and reference harness use QuantLib's `Thirty360.USA` convention (Convention 0), which is distinct from QuantLib's `NASD` (Convention 8) and `BondBasis` (Convention 1). The specification also omitted the conditional end-date February rule used by QuantLib USA.

### 5.2 Correction Applied

**File:** docs/02_financial_conventions.md (section 1.2)

**Corrected pseudocode (QuantLib USA convention):**
```python
D1 = min(D1, 30)
If M1 == 2 and is_last_day_of_feb(d1):
    D1 = 30
If D2 == 31 and D1 == 30:
    D2 = 30
If M2 == 2 and is_last_day_of_feb(d2) and M1 == 2 and is_last_day_of_feb(d1):
    D2 = 30
year_fraction = ((Y2 - Y1) * 360 + (M2 - M1) * 30 + (D2 - D1)) / 360.0
```

**Convention mapping:** `THIRTY_360_US` maps to `ql.Thirty360(ql.Thirty360.USA)`. D1 is adjusted for February month-end; D2 is adjusted for February month-end only when D1 is also February month-end. This behavior must not be described as equivalent to ISDA 2006 Section 4.16(f), QuantLib NASD, or QuantLib BondBasis.

### 5.3 Boundary Case Verification

All nine configured 30/360 US boundary cases were executed and passed in the 86-case QuantLib 1.44 run. The following table records the core cases, including the three additions from PR #16:

| Start | End | Numerator | Year Fraction | Convention |
|---|---|---:|---:|---|
| 2025-01-31 | 2025-02-28 | 28 | 28/360 | D1=31→30; D2=28 (no Feb rule for D2) |
| 2024-01-31 | 2024-02-29 | 29 | 29/360 | D1=31→30; D2=29 (no Feb rule for D2) |
| 2025-02-28 | 2025-03-31 | 30 | 30/360 | D1=Feb 28→30; D2=31→30 (D1=30) |
| 2024-02-29 | 2024-03-31 | 30 | 30/360 | D1=Feb 29→30; D2=31→30 (D1=30) |
| 2025-01-30 | 2025-02-28 | 28 | 28/360 | D1=30; D2=28 |
| 2025-02-01 | 2025-02-28 | 27 | 27/360 | No adjustments |
| 2025-09-30 | 2025-10-31 | 30 | 30/360 | D1=30; D2=31→30 |
| 2025-01-31 | 2025-01-31 | 0 | 0 | Empty interval |
| 2025-01-31 | 2025-03-01 | 31 | 31/360 | D1=31→30; D2=1 |
| 2025-01-31 | 2025-02-27 | 27 | 27/360 | D1=31→30; D2=27 |
| 2025-02-28 | 2026-02-28 | 360 | 360/360 | Both Feb 28 non-leap→30 |
| 2024-02-29 | 2025-02-28 | 360 | 360/360 | Leap Feb 29→30, non-leap Feb 28→30 |
| 2025-02-28 | 2025-02-28 | 0 | 0 | Same date (zero interval) |
| 2025-02-01 | 2025-02-28 | 27 | 27/360 | D1=1; D2=28; no adjustments |
| 2025-01-30 | 2025-02-28 | 28 | 28/360 | D1=30; D2=28 |
| 2024-01-30 | 2024-02-29 | 29 | 29/360 | D1=30; D2=29 (leap-year February) |

**QuantLib mapping verified:** `ql.Thirty360(ql.Thirty360.USA)` is the correct mapping for `THIRTY_360_US`. QuantLib's `Thirty360.NASD` (Convention 8) and `Thirty360.BondBasis` (Convention 1) are different conventions and must not be used as substitutes.

---

## 6. Phase and Delivery Status

The v1.2.1 specification baseline and BF-01–BF-13 remediation sequence are recorded in the repository. The package foundation and Phase 2A–2D runtimes are merged and CI-verified. Phase 3 zero-rate/discount-factor curves, four interpolation methods, registry, and curve-based pricing are implemented in PR #21; latest CI passed with 235 base tests, 285 QuantLib-enabled tests, and 86/86 day-count regression cases. Three direct QuantLib curve interpolation comparisons passed. Official holiday data remains caller-supplied. Forward/par curves, persistence/vendor ingestion, solver, analytics, API, broader property-test, and full end-to-end acceptance requirements remain pending.

Accordingly:
- Do not label Phase 1 Complete while required property-test execution remains pending.
- The 86/86 day-count harness badge applies only to the configured day-count regression matrix; it is not a claim that all BondForge algorithms or the full pricing engine are QuantLib validated.
- Do not describe the repository as a functioning or production-ready bond pricing engine before runtime modules, tests, and operational controls exist.
- Do not describe a documented acceptance criterion, static assertion, or configured fixture as a passed runtime test.

---

## 7. Criteria for Upgrading Validation Status

The status register may be upgraded only when evidence is committed or linked and includes:

1. The exact command, dependency environment, Python version, and QuantLib version used.
2. Actual configured, executed, passed, failed, pending, and unsupported counts by regression group.
3. The validator exit code. Exit code 0 is allowed only when every configured case has executed and passed, with no REF, PENDING, or NOT_SUPPORTED result.
4. Executable deterministic tests with independent oracles for schedule, day-count, pricing, curve, solver, analytics, API, and end-to-end behavior.
5. QuantLib comparison output for every applicable mapped case; no convention mapping may be inferred from a different QuantLib convention.
6. Reproducible property-based test profiles and retained deterministic regressions for minimized failures.
7. An updated status register and matching README/document status text.

A validation report must preserve failures and incomplete states. A test suite that has not been implemented or run remains NOT_IMPLEMENTED or PENDING, never PASS.

---

## 8. Current Conclusion

**Specification baseline:** delivered.  
**Targeted static checks:** recorded per remediation PR.  
**Package foundation (v0.1.0):** implemented and CI-verified.  
**Unit tests:** 235 passed and 4 optional QuantLib reference modules skipped in base CI; 285 passed with QuantLib 1.44 in validation CI. Ruff lint/format, Mypy strict (16 source files), dependency check, sdist/wheel build, bundled-resource wheel inspection, and clean-install import all passed in [PR #21 package CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47477059108).  
**Day-count validation harness:** 86/86 passed against QuantLib 1.44, including 72/72 numeric cases and 39/39 QuantLib-mapped numeric comparisons in [PR #18 day-count CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47395654228).  
**Currency precision registry:** implemented, CI-verified, and merged in PR #17.  
**Production day-count engine:** seven conventions implemented and CI-verified in PR #18; 42 direct QuantLib comparisons and Hypothesis properties for ACT/ACT ISDA and ACT/ACT ICMA passed.  
**Coupon schedules and configurable calendar primitives:** implemented and merged in PR #19; 199 base tests and 244 QuantLib-enabled tests passed. Official holiday datasets are not bundled.  
**Yield-based cash-flow pricing:** implemented in PR #20; 216 base tests and 263 QuantLib-enabled tests passed. Two direct QuantLib dirty-price references (fixed-rate and zero-coupon) passed in [PR #20 validation CI](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47404177059).
**Yield-based pricing and accrued interest:** implemented and CI-verified in PR #20. **Zero-rate/discount-factor curves and curve-based pricing:** implemented and CI-verified in PR #21; 285 QuantLib-enabled tests and three direct curve interpolation references passed. **Forward/par curves, yield solver, analytics, and API:** not implemented.  
**Production readiness:** not established.

The BF-01–BF-13 remediation sequence is recorded as merged, and PR #16's 30/360 US correction is included in the passing 86-case baseline. Phase 2A currency precision registry (PR #17) is merged. Phase 2B production day-count engine is implemented in PR #18 and its package and QuantLib validation workflows pass. Phase 2C coupon schedule generation and configurable calendar primitives are implemented and CI-verified in PR #19. After review and merge, the next milestone is the yield solver and analytics. The project must not claim full validation until all required pricing, curve, analytics, API, full property-based, and end-to-end evidence has been produced.
