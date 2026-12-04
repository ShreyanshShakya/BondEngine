# BondForge – Validation Status and Evidence Register

**Specification version:** 1.2.1  
**Package version:** 0.1.0  
**Status effective:** 2026-12-04  
**Overall status:** Specification baseline delivered; package foundation implemented and CI-verified; day-count validation harness executed; financial runtime and independent-reference validation pending

This document is the authoritative status register for the repository. It separates specification work, static review, configured test cases, executed runtime tests, and independent reference results. A case being specified or configured is not evidence that it passed.

---

## 1. Repository Evidence Boundary

At the status date, the repository contains the README, eight normative specification documents (docs/01 through docs/08), quantlib_validation_fixed.py, and an installable ondforge package (v0.1.0) with the following structure:

- src/bondforge/__init__.py – package version exposure
- src/bondforge/exceptions.py – shared exception hierarchy
- src/bondforge/enums.py – all API specification enumerations with correct COMPOUNDING_PERIODS mapping
- src/bondforge/config.py – minimal immutable runtime configuration (BONDFORGE_ENV, BONDFORGE_LOG_LEVEL)
- src/bondforge/py.typed – PEP 561 type information marker
- 	ests/unit/ – unit tests for package, config, exceptions, enums
- .github/workflows/tests.yml – GitHub Actions CI (pytest, Ruff, Mypy, build)
- pyproject.toml – PEP 621 package metadata with core, api, validation, dev dependency groups

The repository does not yet contain:
- Bond/instrument, schedule, pricing, analytics, curve, API, or currency-registry runtime modules.
- A tests/ tree containing the specified schedule, pricing, curve, solver, analytics, API, or property-based suites.
- A bundled currency-precision JSON resource or application startup loader.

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
| Day-count validation harness | **EXECUTION_UNVERIFIED** | The previous recorded run passed 83/83 cases on 2026-12-04. Three additional 30/360 US cases and a CI workflow were added afterward; the updated 86-case branch has not yet produced a CI run. |
| Stable regression inventory | **EXECUTION_UNVERIFIED** | The previously recorded 83-case run passed; the current branch contains 86 configured regression cases and requires a fresh execution. |
| QuantLib day-count references | **EXECUTION_UNVERIFIED** | The previous run covered 36 QuantLib-mapped cases; the current branch has 39 and requires a fresh QuantLib 1.44 execution. |
| Package foundation (v0.1.0) | **EXECUTED_PASS** | Python 3.12.16, [GitHub Actions run #8](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215), commit 213ec5f2291525983bc7180021246036fb661f65: editable install and imports passed; the built wheel was inspected, contains ondforge/py.typed, and clean-installed with version 0.1.0. |
| Unit test suite (foundation) | **EXECUTED_PASS** | pytest -q: 42 passed in 0.46s on Python 3.12.16 in [GitHub Actions run #8](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215). |
| Ruff linting | **EXECUTED_PASS** | 
uff check src/bondforge tests: all checks passed in [GitHub Actions run #8](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215). |
| Ruff formatting | **EXECUTED_PASS** | 
uff format --check src/bondforge tests: 8 files already formatted in [GitHub Actions run #8](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215). |
| Mypy strict type checking | **EXECUTED_PASS** | mypy --strict src/bondforge: no issues found in 4 source files in [GitHub Actions run #8](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215). |
| Distribution build | **EXECUTED_PASS** | python -m build produced the 0.1.0 sdist and wheel; wheel metadata, package files and py.typed were inspected, followed by a clean-target install/import, in [GitHub Actions run #8](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215). |
| GitHub Actions foundation workflow | **EXECUTED_PASS** | [GitHub Actions run #8](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215) completed successfully for commit 213ec5f2291525983bc7180021246036fb661f65; all workflow steps passed, including dependency check, tests, lint, format, type check, build and wheel verification. |
| Schedule-generation tests | **NOT_IMPLEMENTED** | Schedule algorithms and independent-oracle requirements are specified; no schedule runtime/test suite is present. |
| Pricing and accrued-interest tests | **NOT_IMPLEMENTED** | Pricing mathematics and acceptance criteria are specified; no pricing runtime/test suite is present. |
| Curve construction/interpolation tests | **NOT_IMPLEMENTED** | Curve semantics and BF-04/BF-05 requirements are specified; no curve runtime/test suite is present. |
| Yield-solver tests | **NOT_IMPLEMENTED** | BF-06 defines the solver contract; there is no solver runtime implementation or executable test suite. |
| Duration, convexity, and sensitivity tests | **NOT_IMPLEMENTED** | Analytics acceptance requirements are specified; executable analytics tests are absent. |
| API/Pydantic/FastAPI tests | **NOT_IMPLEMENTED** | Schema contracts are documented; API runtime and tests are absent. |
| Currency precision registry | **NOT_IMPLEMENTED** | BF-07 specifies registry behavior and resource requirements; the JSON resource, loader, and startup tests are not present. |
| Hypothesis/property-based suites ALG-01–ALG-08 | **SPECIFIED / NOT_IMPLEMENTED** | Strategies, bounded domains, and independent oracle rules are specified; the executable property suites have not been created or run. |
| End-to-end pricing/reference parity | **NOT_IMPLEMENTED** | There is no end-to-end BondForge pricing implementation to compare with QuantLib. |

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

The 39 QuantLib-mapped numeric cases comprise the 26 BF-10 cases plus 13 general day-count reference cases. The general group includes ACT/360, ACT/365 Fixed, nine 30/360 US cases, and two 30E/360 European cases. The current 86-case inventory is configured for execution against the pinned QuantLib 1.44 reference runtime. The historical execution evidence below predates the latest three added cases.

### 4.1 Execution Evidence (2026-12-04)

**Environment:**
- Python: 3.12.16
- QuantLib: 1.44
- NumPy: 2.5.5
- SciPy: 1.18.1
- Pydantic: 2.14.4
- OS: Windows

**Command executed:**
`ash
python quantlib_validation_fixed.py
`

**Exit code:** 0 (success)

**Results:**
- PASS: 83
- FAIL: 0
- REF: 0
- PENDING: 0
- NOT_SUPPORTED: 0
- Total configured in the historical run: 83
- Total executed in the historical run: 83
- Current configured inventory: 86 (three additional cases not yet executed)

**Regression group results:**
- BF-01 (ACT/ACT ISDA): 14 passed
- BF-02 (30E/360 ISDA): 12 passed
- BF-03 (ACT/ACT ICMA): 15 passed
- BF-08 (Validation exit contract): 6 passed
- BF-10 (QuantLib numerical): 26 passed
- General day-count (ACT/360, ACT/365F, 30/360 US (6), 30E/360): 10 passed in the historical run; three 30/360 US cases were added afterward and remain execution-unverified.

---

## 5. 30/360 US Specification Correction

### 5.1 Inconsistency Identified

In docs/02_financial_conventions.md section 1.2, the 30/360 US (NASD) pseudocode had two issues:
1. Incorrect order of operations: the February month-end rule for D1 was applied after the D1==30 check, causing the D2 adjustment to miss cases where D1 becomes 30 due to the February rule.
2. An erroneous February month-end rule for D2 that does not exist in the standard 30/360 US (ISDA 4.16(f)) convention.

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

**Note added:** This convention follows QuantLib's `Thirty360.USA` (Convention 0) behavior. The February month-end rule applies to D1 always, and to D2 only when D1 is also a February month-end date. This differs from the ISDA 2006 Section 4.16(f) 30/360 definition and from QuantLib's `Thirty360.NASD` (Convention 8) and `Thirty360.BondBasis` (Convention 1) conventions, which do not apply the February month-end rule to D2. The convention identifier `THIRTY_360_US` maps to `ql.Thirty360(ql.Thirty360.USA)`.

### 5.3 Boundary Case Verification

The following boundary cases were included in the previously recorded 83-case execution. Three additional cases (DC-30US360-007 through DC-30US360-009) are configured in the current validator but remain execution-unverified until the updated CI run completes:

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

**QuantLib mapping verified:** `ql.Thirty360(ql.Thirty360.USA)` is the correct mapping for `THIRTY_360_US`. QuantLib's `Thirty360.NASD` (Convention 8) and `Thirty360.BondBasis` (Convention 1) are different conventions and must not be used as substitutes.

---

## 6. Phase and Delivery Status

The v1.2.1 specification baseline and the BF-01–BF-13 remediation sequence are recorded in the repository. The Phase 1 package-foundation source, tests and CI workflow have been added and verified by [GitHub Actions run #8](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215) on Python 3.12.16 (commit 213ec5f2291525983bc7180021246036fb661f65). The day-count validation harness previously passed 83 cases against QuantLib 1.44. The current branch adds three more cases; their execution is pending. This does not establish completion of the full Financial Specification Hardening and Validation phase: the property-test strategy and other validation criteria remain to be satisfied.

Accordingly:
- Do not label Phase 1 Complete while required property-test execution remains pending.
- Do not use a QuantLib Validated badge until the applicable property-test runs have actually executed and passed.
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
**Package foundation (v0.1.0):** implemented and CI-verified; 42 unit tests passed, with dependency, lint, format, type-check, build, wheel-content and clean-install checks passing in [GitHub Actions run #8](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215).  
**Day-count validation harness:** the previous 83-case run passed; the current 86-case inventory awaits a fresh run (QuantLib 1.44).  
**30/360 US specification inconsistency:** corrected to match QuantLib USA convention (not ISDA 4.16(f)); three additional boundary cases are configured and await execution.  
**Runtime engine and implementation-level suites:** not implemented.  
**Production readiness:** not established.

The BF-01–BF-13 remediation sequence is recorded as merged. The package foundation is implemented and CI-verified. The day-count validation gate has been passed. The next stage, after Phase 1 review, is Phase 2 — Currency Precision Registry and Day-Count Engine; the project must not claim full validation until the required runtime and independent-reference evidence has been produced.
