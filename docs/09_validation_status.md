# BondForge – Validation Status and Evidence Register

**Specification version:** 1.2.1  
**Package version:** 0.1.0  
**Status effective:** 2026-12-04  
**Overall status:** Specification baseline delivered; package foundation code implemented; foundation execution evidence pending

This document is the authoritative status register for the repository. It separates specification work, static review, configured test cases, executed runtime tests, and independent reference results. A case being specified or configured is not evidence that it passed.

---

## 1. Repository Evidence Boundary

At the status date, the repository contains the README, eight normative specification documents (docs/01 through docs/08), quantlib_validation_fixed.py, and a `bondforge` package project (v0.1.0; packaging configuration present) with the following structure:

- `src/bondforge/__init__.py` – package version exposure
- `src/bondforge/exceptions.py` – shared exception hierarchy
- `src/bondforge/enums.py` – all API specification enumerations with correct COMPOUNDING_PERIODS mapping
- `src/bondforge/config.py` – minimal immutable runtime configuration (BONDFORGE_ENV, BONDFORGE_LOG_LEVEL)
- `src/bondforge/py.typed` – PEP 561 type information marker
- `tests/unit/` – unit tests for package, config, exceptions, enums
- `.github/workflows/tests.yml` – GitHub Actions CI (pytest, Ruff, Mypy, build)
- `pyproject.toml` – PEP 621 package metadata with core, api, validation, dev dependency groups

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
| Day-count validation harness | **CONFIGURED_NOT_EXECUTED** | The harness contains 66 numeric formula/reference cases and rejection/status regressions. The script has not yet been run for acceptance. |
| Stable regression inventory | **CONFIGURED_NOT_EXECUTED** | 80 stable regression IDs are present. Identifier presence and static grouping checks do not mean the cases have executed. |
| QuantLib day-count references | **CONFIGURED_NOT_EXECUTED** | 33 numeric QuantLib-mapped day-count fixtures are configured. Acceptance requires execution with QuantLib 1.44 and numeric PASS results. |
| Package foundation (v0.1.0) | **EXECUTION_UNVERIFIED** | Package source, metadata and `py.typed` marker are present. Editable installation/import must be evidenced by a recorded run. |
| Unit test suite (foundation) | **EXECUTION_UNVERIFIED** | Four test modules are present (package, config, exceptions, enums); no independently inspectable test-run output is recorded yet. |
| Ruff linting | **EXECUTION_UNVERIFIED** | CI command is configured; a completed lint result is not yet recorded. |
| Ruff formatting | **EXECUTION_UNVERIFIED** | CI command is configured; a completed format-check result is not yet recorded. |
| Mypy strict type checking | **EXECUTION_UNVERIFIED** | CI command is configured; a completed type-check result is not yet recorded. |
| Distribution build | **EXECUTION_UNVERIFIED** | Build command is configured; no independently inspectable wheel-build result is recorded yet. |
| GitHub Actions foundation workflow | **CONFIGURED_NOT_EXECUTED** | Workflow is present and configured for pull requests to `main` and pushes to `main`; execution result is pending. |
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

The current validator contains 66 numeric formula/reference rows. Stable identifiers bring the total regression inventory to 80:

| Group | Configured cases | Composition |
|---|---:|---|
| BF-01 | 14 | 13 numeric formula cases + 1 invalid-input case |
| BF-02 | 12 | 12 numeric formula cases |
| BF-03 | 15 | 8 numeric formula cases + 7 invalid-input cases |
| BF-08 | 6 | Aggregate validation-exit contract cases |
| BF-10 | 26 | QuantLib numerical cases for ACT/ACT ISDA, ACT/ACT ICMA, and 30E/360 ISDA |
| General day-count | 7 | ACT/360, ACT/365 Fixed, 30/360 US, and 30E/360 European |
| **Total** | **80** | **66 numeric rows + 14 invalid-input/status cases** |

The 33 QuantLib-mapped numeric cases comprise the 26 BF-10 cases plus the seven general day-count reference cases. All 33 remain CONFIGURED_NOT_EXECUTED until the harness is run using QuantLib 1.44 and produces actual numeric comparisons. The 80 IDs must not be reported as 80 passing tests.

---

## 5. Phase and Delivery Status

The v1.2.1 specification baseline and the BF-01–BF-13 remediation sequence are recorded in the repository. The Phase 1 package-foundation source, tests and CI workflow have been added. Their execution results remain unverified until an inspectable run is available. This does not establish completion of the full Financial Specification Hardening and Validation phase: the validation-execution portion remains incomplete.

Accordingly:
- Do not label Phase 1 Complete while required runtime/reference execution remains pending.
- Do not use a QuantLib Validated badge until the applicable reference runs have actually executed and passed.
- Do not describe the repository as a functioning or production-ready bond pricing engine before runtime modules, tests, and operational controls exist.
- Do not describe a documented acceptance criterion, static assertion, or configured fixture as a passed runtime test.

---

## 6. Criteria for Upgrading Validation Status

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

## 7. Current Conclusion

**Specification baseline:** delivered.  
**Targeted static checks:** recorded per remediation PR.  
**Package foundation (v0.1.0):** implemented; install, import, tests, lint, format, type-check and build execution evidence pending.  
**Day-count/QuantLib execution:** pending.  
**Runtime engine and implementation-level suites:** not implemented.  
**Production readiness:** not established.

The BF-01–BF-13 remediation sequence is recorded as merged. The package foundation source is present; execution evidence is pending. The next stage, after Phase 1 review, is Phase 2 — Currency Precision Registry and Day-Count Engine; the project must not claim full validation until the required runtime and independent-reference evidence has been produced.
