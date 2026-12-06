# BondForge – High-Precision Bond Pricing Engine

[![Python](https://img.shields.io/badge/Python-3.12-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Phase](https://img.shields.io/badge/Status-Post--Phase%208%20Validation-blue.svg)]()
[![QuantLib](https://img.shields.io/badge/QuantLib-86%2F86%20Passed-brightgreen.svg)]()

> **Status:** Phases 1–8 and post-Phase 8 extensions are merged, including configurable calendar bootstrap, optional constant-elasticity demand/revenue analytics, and source-attributed official holiday datasets (PR #55). The latest submission-audit baseline is PR #57 merge commit `b56b9f745735f6f7622940b314e7faed37e78f19`; its Tests, Day-count validation, Container Build, and Performance benchmark workflows all completed successfully. The current CI uses non-mutating Ruff lint checks. Exact run evidence and limitations are recorded in the validation register.  
> **Official calendar scope:** Official datasets are date-bounded (US 2024–2027; UK and TARGET 2024–2028). Out-of-range dates fail closed. US means SIFMA-recommended US-dollar fixed-income full closes; UK means England and Wales bank holidays; TARGET includes only ECB dates marked as TARGET closing days. These are not interchangeable with NYSE, Scotland/Northern Ireland, or all ECB public holidays.
> **Important:** This does not establish production readiness; market calendars require ongoing source review and annual updates.  
> **Evidence register:** [Validation status and evidence](docs/09_validation_status.md)

---

## Project Overview

BondForge is a specification-first fixed-income project defining a high-precision bond pricing engine. The repository contains eight normative specification documents (v1.2.1), a day-count validation harness, assignment-specific SUBMISSION.md, and an installable Python package (`bondforge` v0.1.0) with shared infrastructure, CI, and test scaffolding. The production day-count calculation layer, currency precision registry, coupon schedule generation, configurable business-day calendar primitives, yield-based pricing, zero-rate/discount-factor curves, yield solver, risk analytics, FastAPI foundation, single yield/curve pricing APIs, yield-solving and analytics APIs, ordered yield-based and curve-based batch pricing APIs, and optional caller-parameterized constant-elasticity demand/revenue analytics are implemented. The configured Phase 8 validation pass is complete; the official calendar datasets introduced here are bounded and require ongoing maintenance. The specifications define support for multiple day-count conventions, business-day calendars, stub periods, ex-coupon handling, analytics, and yield-curve-based pricing.

**Core Philosophy:** *Precision through specification.* Financial conventions and acceptance requirements are specified before implementation. The 86-case day-count regression matrix (including 39 QuantLib-mapped numeric comparisons), two independent QuantLib dirty-price references, and three direct QuantLib curve-interpolation comparisons have passed. Phases 6 and 7 also passed their PR CI checks for tests, lint/format, strict typing, packaging, and day-count validation. Broader instrument/convention reference matrices, full property-based suites, and production operational validation remain. See the [validation status register](docs/09_validation_status.md).

---

## Problem Statement

Existing bond pricing libraries suffer from:
- **Ambiguous convention implementations** leading to pricing discrepancies
- **Monolithic designs** that couple pricing logic with specific frameworks
- **Insufficient testing** against independent references (QuantLib)
- **Poor auditability** – results don't trace which conventions were used
- **Performance vs. precision tradeoffs** without clear documentation

BondForge is designed to address these through:
1. **Specification-first development** – Financial definitions and acceptance requirements precede runtime implementation
2. **Convention traceability** – Normative contracts require results to identify the conventions used
3. **Independent reference validation** – all 39 configured QuantLib-mapped day-count numeric comparisons passed against QuantLib 1.44; broader pricing, curve, and yield comparisons remain pending
4. **Property-based invariants** – Selected runtime property tests are implemented; the full specification-wide generated invariant matrix remains deferred
5. **Hybrid precision model** – Decimal at boundaries, float64 for computation is the specified numerical policy

---

## Specification Scope (v1.2.1)

### Supported Instruments
| Type | Status |
|------|--------|
| Fixed-rate coupon bond | Instrument validation and yield-based pricing implemented; QuantLib dirty-price reference passed |
| Zero-coupon bond | Instrument validation and yield-based pricing implemented; QuantLib dirty-price reference passed |
| Floating-rate / Inflation-linked / Callable | ❌ Future phases |

### Financial Conventions
| Category | Conventions |
|----------|-------------|
| **Day-Count (7)** | ACT/ACT ISDA, ACT/ACT ICMA, ACT/360, ACT/365 Fixed, 30/360 US, 30E/360, 30E/360 ISDA |
| **Coupon Frequency (4)** | Annual, Semi-annual, Quarterly, Monthly |
| **Business-Day (3)** | Following, Modified Following, Preceding |
| **Calendar codes (4)** | US (SIFMA fixed-income full closes), UK (England & Wales bank holidays), TARGET (ECB TARGET closing days), CUSTOM (caller-supplied); official datasets are bounded and versioned |
| **Compounding (5)** | Annual, Semi-annual, Quarterly, Monthly, Continuous |
| **Ex-Coupon (3)** | Calendar Days, Business Days, Market-Specific |

### Analytics
- Yield to Maturity (safeguarded Newton with Brent-Dekker fallback; implemented in the core engine and exposed through the Phase 5D API)
- Macaulay Duration, Modified Duration
- Convexity, DV01
- Price sensitivity (parallel/steepening/flattening shocks)
- Optional constant-elasticity demand and revenue calculation using caller-supplied reference price, reference quantity, and elasticity (theoretical; **no empirical calibration or interior maximum**)

### Market Data
- Zero-rate and discount-factor curves implemented in Phase 3
- Linear-zero, linear-DF, log-linear-DF, and cubic-spline interpolation
- Curve validation, in-memory registry, and settlement-normalized curve-based pricing
- Forward/par curves, flat-forward interpolation, persistence and vendor ingestion deferred

---

## Implemented Runtime Architecture

The diagram below shows the implemented request path and the boundaries between the HTTP API, application services, financial domain engine, and market-data components. QuantLib is used only by the independent validation suite; it is not a runtime pricing dependency.

```mermaid
flowchart TB
    Client["API Client"]

    subgraph API["API Layer — FastAPI"]
        Router["REST Routers"]
        Middleware["Middleware & Error Handling"]
        Schema["Pydantic Request / Response Schemas"]
        DI["Dependency Injection"]
    end

    subgraph Services["Application Services"]
        PricingService["Pricing Service"]
        CurveService["Curve Pricing Service"]
        YieldService["Yield Solver Service"]
        AnalyticsService["Analytics Service"]
        BatchService["Batch Processing"]
    end

    subgraph Core["BondForge Financial Domain Engine"]
        Instruments["Instruments<br/>Fixed-rate Bond / Zero-coupon"]
        Schedule["Schedule Engine<br/>Stubs / EOM / Ex-coupon"]
        Conventions["Conventions Engine<br/>Day-count / Calendars / Business-day"]
        Cashflows["Cash-flow Generation"]
        Pricing["Pricing Engine<br/>PV / Clean Price / Dirty Price / AI"]
        Risk["Risk Analytics<br/>Duration / Convexity / DV01 / Sensitivities"]
        Demand["Optional Demand Analytics<br/>Constant Elasticity"]
    end

    subgraph MarketData["Market Data Layer"]
        Curves["Zero-rate & Discount-factor Curves"]
        Interpolation["Interpolation<br/>Linear-zero / Linear-DF / Log-linear-DF / Cubic Spline"]
        Registry["CurveRegistry<br/>In-memory"]
    end

    subgraph Validation["Independent Validation — Not Runtime"]
        Tests["Pytest / Hypothesis"]
        QuantLib["QuantLib 1.44<br/>Reference Calculations"]
    end

    Client --> Router
    Router --> Middleware
    Middleware --> Schema
    Schema --> PricingService
    Schema --> CurveService
    Schema --> YieldService
    Schema --> AnalyticsService
    Schema --> BatchService

    DI --> Registry
    PricingService --> Instruments
    PricingService --> Schedule
    PricingService --> Pricing
    CurveService --> Registry
    CurveService --> Pricing
    YieldService --> Pricing
    AnalyticsService --> Risk
    AnalyticsService --> Demand
    BatchService --> PricingService
    BatchService --> CurveService

    Instruments --> Cashflows
    Schedule --> Conventions
    Schedule --> Cashflows
    Cashflows --> Pricing

    Registry --> Curves
    Curves --> Interpolation
    Interpolation --> Pricing

    Tests -.-> Core
    Tests -.-> Services
    QuantLib -.-> Tests
```

### Pricing Request Lifecycle

This sequence illustrates the yield-based `POST /v1/pricing` path. Curve-based pricing uses the registered curve and curve interpolation path instead of a supplied yield.

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as FastAPI Router
    participant Schema as Pydantic Schema
    participant Service as Pricing Service
    participant Domain as BondForge Core
    participant Schedule as Schedule & Cash-flow Engine
    participant Pricing as Pricing Engine

    Client->>API: POST /v1/pricing
    API->>Schema: Validate request payload
    Schema-->>API: Validated pricing request
    API->>Service: Dispatch pricing request
    Service->>Domain: Construct / validate bond terms
    Domain->>Schedule: Generate contractual schedule
    Schedule->>Schedule: Apply conventions and cash-flow eligibility
    Schedule-->>Domain: Eligible dated cash flows
    Domain->>Pricing: Price cash flows using yield
    Pricing-->>Service: Dirty price, accrued interest, clean price
    Service-->>API: Pricing result
    API-->>Client: Structured JSON response
```

### Normative Architectural Decisions

1. **Contractual vs. Adjusted Schedules Separated** – Accrual dates preserved; payment dates adjusted
2. **Convention Independence** – Day-count, business-day, calendar, compounding all orthogonal
3. **Decimal at Boundaries** – Input/output monetary values use `Decimal`; computation uses `float64`
4. **QuantLib as Reference** – Not a dependency; used only for validation
5. **Pydantic v2 Schemas** – Strict validation with convention traceability in responses
6. **Market Data Engine** – Separate yield curve / discount curve construction with interpolation
7. **Rounding Sequence** – Round dirty price + AI independently, derive clean price
8. **Ex-Coupon Entitlement** – Coupon excluded, principal preserved in eligible cash flows

---

## Implementation Roadmap

The implementation sequence is split into focused milestones. Each milestone should be reviewed independently before the next begins.

| Phase | Milestone | Main deliverables | Status |
|-------|-----------|------------------|--------|
| **1** | Core package foundation | Installable `src/` package, shared configuration, exceptions, enums, unit-test scaffolding and CI | Implemented; [CI run #8 passed](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47373139215) |
| **2A** | Currency Precision Registry | ISO currency precision registry, JSON override and Decimal rounding | Implemented and merged in PR #17 |
| **2B** | Production Day-Count Engine | Seven day-count conventions with Decimal results and QuantLib reference validation | Implemented and merged in PR #18 |
| **2C** | Calendars and Coupon Schedule Engine | Forward/backward schedules, stubs, EOM, ICMA reference periods, payment adjustment and ex-coupon eligibility | Implemented and merged in PR #19; bounded official market-holiday datasets were added in PR #55. |
| **2D** | Cash-Flow and Pricing Engine | Coupon/principal cash flows, accrued interest, yield-based clean/dirty pricing, zero-coupon pricing and specified rounding sequence | Implemented and merged in PR #20; CI passed (216 base tests, 263 QuantLib-enabled tests, 2 direct pricing references) |
| **3** | Market Data and Curves | Zero-rate/discount-factor curves, validation, interpolation, registry and curve-based pricing | Implemented in PR #21; CI passed (235 base tests, 285 QuantLib-enabled tests, 3 direct curve interpolation references) |
| **4** | Yield Solver and Analytics | Contract-compliant yield solver, duration, convexity, DV01 and sensitivities | Implemented and merged (PR #22) |
| **5A–5B** | API Foundation and Yield-Based Pricing | FastAPI app, dependency injection, health/errors, and `POST /v1/pricing` | Implemented and merged (PR #24 / PR #25) |
| **5C** | Curve-Based Pricing API | `POST /v1/pricing/curve` with CurveRegistry injection | Implemented and merged (PR #27) |
| **5D** | Yield Solver and Analytics API | `POST /v1/yield/solve` and `POST /v1/analytics` | Implemented and merged (PR #28) |
| **6** | Batch Processing | Ordered yield-based batch pricing, per-item outcomes, parity and performance tests | Implemented and merged (PR #29; CI passed) |
| **7** | Curve-Based Batch Pricing | Ordered curve-based batch pricing, per-item isolation, curve error classification, parity and regression tests | Implemented and merged (PR #30; CI passed) |
| **8** | Final Validation and Hardening | Property/reference matrices, end-to-end, numerical stability, security and deployment checks | Configured validation pass complete; production readiness remains deployment-dependent |
| **Post-Phase 8** | Calendar bootstrap | Configurable weekend-only calendar codes US, UK, TARGET and CUSTOM; explicit injected calendars take precedence | Implemented (PRs #51–#52) |
| **Post-Phase 8** | Official holiday datasets | Versioned US SIFMA fixed-income, UK England & Wales, and TARGET closure data; strict coverage bounds | Implemented and merged in PR #55; source-attributed datasets have bounded coverage and fail-closed range handling |
| **Post-Phase 8** | Demand elasticity analytics | Optional constant-elasticity demand and revenue calculation with caller-supplied parameters and generalization tests | Implemented (PR #53); empirical calibration and optimization deferred |

---

## Specification Documents

| # | Document | Description | Version |
|---|----------|-------------|---------|
| 01 | [`bond_specification.md`](docs/01_bond_specification.md) | Instrument types, parameters, validation rules | 1.2.1 |
| 02 | [`financial_conventions.md`](docs/02_financial_conventions.md) | 7 day-count, 3 business-day, 4 calendars, compounding, **market data** | 1.2.1 |
| 03 | [`schedule_specification.md`](docs/03_schedule_specification.md) | Contractual/adjusted schedules, stubs, ex-coupon, **cash flow eligibility** | 1.2.1 |
| 04 | [`pricing_mathematics.md`](docs/04_pricing_mathematics.md) | PV formulas, discount factors, precision policy, **rounding sequence** | 1.2.1 |
| 05 | [`analytics_specification.md`](docs/05_analytics_specification.md) | YTM solver (**corrected derivative**), duration, convexity, sensitivity, elasticity | 1.2.1 |
| 06 | [`api_schema.md`](docs/06_api_schema.md) | Pydantic v2 request/response models, error handling, **market data schemas** | 1.2.1 |
| 07 | [`invariants.md`](docs/07_invariants.md) | 31 core invariants, algorithm-verification contracts, regression controls, QuantLib acceptance requirements | 1.2.1 |
| 08 | [`market_data_specification.md`](docs/08_market_data_specification.md) | Curve models, interpolation, validation, registry, pricing integration | 1.2.1 |

---

## Planned Implementation Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Language | Python | 3.12+ |
| Validation | Pydantic | v2 |
| Numerics | NumPy | ≥1.26 |
| Optimization | SciPy | ≥1.11 |
| Dates | `datetime` + `dateutil` | stdlib + 2.8+ |
| Reference | QuantLib | 1.44 pinned for day-count, schedule, yield-based pricing, and Phase 3 curve interpolation references |
| API | FastAPI | ≥0.109 |
| Dashboard | Streamlit | ≥1.31 |
| Testing | pytest + Hypothesis | ≥7.4 / ≥6.99 |
| Benchmarking | pytest-benchmark | ≥4.0 |
| Container | Docker | ≥24.0 |

---

## Yubi Assignment Quick Start

Build the Docker image, start the API with the hardened container settings, submit a sample fixed-rate bond request, and verify the dirty-price identity with one command:

```bash
make run
```

The script builds the image, waits for the health endpoint, calls POST /v1/pricing using examples/sample_pricing_request.json, checks the response and verifies dirty price = clean price + accrued interest. Docker, Make, Bash, curl and host Python 3 are required. The CI container workflow runs this same command.

The script removes its demo container on exit. The exact runtime and development dependency versions are recorded in requirements-runtime.lock and requirements-dev.lock; the Docker base image is pinned by digest. To inspect the API interactively, run the image separately and open its /docs endpoint.

**Assignment report:** [SUBMISSION.md](SUBMISSION.md) (complete the roll number and frozen commit SHA before submission).

---

## Installation & Development

```bash
# Clone and setup
git clone https://github.com/ShreyanshShakya/BondEngine.git
cd BondEngine

# Create and activate virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Unix/macOS:
source .venv/bin/activate

# Upgrade pip and install development dependencies
python -m pip install --upgrade "pip==26.3"
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps -e ".[api,dev]"
```

### Optional Extras

- **API dependencies:** `python -m pip install -e ".[api]"` (FastAPI, Uvicorn)
- **QuantLib validation:** `python -m pip install -e ".[validation]"` (QuantLib 1.44)

> **Note:** QuantLib 1.44 installation may require system-level dependencies on some platforms.

### Verify Installation

```bash
# Import test
python -c "import bondforge; print(bondforge.__version__)"
# Expected: 0.1.0
```

### Development Commands

```bash
# Run tests
pytest -q

# Lint
ruff check src/bondforge tests

# Format check
ruff format --check src/bondforge tests

# Type check
mypy --strict src/bondforge

# Build distribution
python -m build
```

> **Important:** The package foundation, conventions, schedules, fixed-rate/zero-coupon pricing, curves, yield solver, risk analytics, and HTTP APIs for single pricing, curve pricing, yield solving, analytics, and both yield-based and curve-based batch pricing are implemented. Broader validation and production hardening remain.

---

## Planned Implementation Workflow (Phase 2+)

> Core pricing, schedules, market data, analytics, and current API endpoints are implemented. Use make run for the evaluator-facing end-to-end sample. The configured Phase 8 validation pass is complete; production deployment controls remain outstanding.

```bash
# Run selected property tests
pytest tests/property/ -v

# Run QuantLib reference validation
pytest tests/reference/ -v

# Start API server after installing the API extra
uvicorn bondforge.api.app:app --reload

# Start dashboard (when implemented)
streamlit run dashboard/app.py
```

---

## Target Code Conventions & Numerical Standards

### Code Style
- **Formatter:** `ruff format`
- **Linter:** `ruff check`
- **Type Checking:** `mypy --strict`

### Financial Precision
- **Monetary I/O:** `Decimal` (28 digits, `ROUND_HALF_UP`, currency-defined decimals)
- **Computation:** `float64` (NumPy vectorized)
- **Solver Tolerance:** `1e-10` absolute yield
- **Price Tolerance:** `1e-8` absolute, `1e-10` relative
- **Batch/Parallel Parity:** `1e-10` absolute, `1e-12` relative
- **Rounding Sequence:** Round dirty + AI, derive clean

### Git Workflow
- **Main branch:** `main` (protected)
- **Feature branches:** `feat/<spec-id>-<description>`
- **Commits:** Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`)
- **Reviews:** Required for all PRs

---

## Required Validation After Runtime Implementation

### 1. QuantLib Cross-Validation
After the pricing engine is implemented, every supported pricing calculation must be compared with an independently constructed QuantLib reference case:
```python
our_price = bondforge.price(bond, settlement, yield)
ql_price = quantlib_price(bond, settlement, yield)
assert abs(our_price - ql_price) < TOLERANCE[convention]
```

### 2. Property-Based Testing (Hypothesis)
Selected bounded, reproducible property tests are implemented. The complete specification-wide property matrix remains a deferred extension:
- Price monotonicity in yield
- Dirty = Clean + Accrued Interest (after rounding sequence)
- Zero-coupon has no intermediate coupons
- Schedule dates strictly ascending
- Batch ≈ Sequential ≈ Parallel (within parity tolerances)
- Ex-coupon produces negative AI and excludes coupon from eligible CFs
- Newton-Raphson derivative correctness: `f'(y) = -ModD × P` (periodic)

### 3. Reference Test Cases
Curated formula and QuantLib reference fixtures are configured for day-count validation (see `02_financial_conventions.md` §1.3). Their existence does not imply execution; current status and case counts are recorded in `docs/09_validation_status.md`.

---

## Critical Corrections from v1.1 → v1.2.1

| Issue | Document | Correction |
|-------|----------|------------|
| ACT/ACT ISDA year-fraction | 02_financial_conventions.md | Year-boundary decomposition at every Jan 1 |
| 30E/360 ISDA termination | 02_financial_conventions.md | Feb month-end handling + maturity day-31 exception |
| ACT/ACT ICMA stubs | 02_financial_conventions.md | Reference-period decomposition for long/short stubs |
| Ex-coupon cash flow exclusion | 03_schedule_specification.md, 04_pricing_mathematics.md | Coupon excluded, principal preserved |
| Negative accrued interest | 03, 04 | Uses settlement date (not ex-coupon date) for numerator |
| Schedule generation | 03 | Corrected backward/forward algorithms, duplicate prevention |
| Yield solver derivative | 05_analytics_specification.md | `f'(y) = -ModD × P` (periodic), `-MacD × P` (continuous) |
| Elasticity optimal price | 05_analytics_specification.md | Removed (no interior maximum for constant ε) |
| Rounding sequence | 04_pricing_mathematics.md | Round dirty + AI, derive clean |
| Batch/Parallel parity | 04, 07 | Tolerances, not exact equality |
| Market data engine | 08_market_data_specification.md | New standalone specification |
| API compounding validation | 06_api_schema.md | COMPOUNDING_PERIODS mapping used |
| API mutable defaults | 06_api_schema.md | `Field(default_factory=list)` |

---

## Contributing

1. Read the specification documents in `docs/`
2. All financial logic changes require spec updates first
3. Add QuantLib reference test for new conventions
4. Property tests for new invariants
5. Benchmark performance impact

---

## License

MIT License – see [LICENSE](LICENSE) for details.

---

## Acknowledgments

- **QuantLib** – Independent reference implementation
- **OpenSource Financial Libraries** – Prior art in convention handling
- **Financial Mathematics Literature** – Standard formulas and conventions

---

*BondForge – Built on specification. Core pricing, curves, yield solving, risk analytics, batch APIs, calendar bootstrap, official bounded holiday datasets, and optional demand-elasticity analytics are merged. Configured validation is complete; production readiness is not claimed.*
