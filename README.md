# BondForge – High-Precision Bond Pricing Engine

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Phase](https://img.shields.io/badge/Phase-3%20Market%20Data%20Curves-brightgreen.svg)]()
[![QuantLib](https://img.shields.io/badge/QuantLib-86%2F86%20Passed-brightgreen.svg)]()

> **Status:** Phase 2A currency registry and Phase 2B production day-count engine are merged. Phase 2C coupon schedule/calendar runtime is merged. Phase 2D fixed-rate and zero-coupon yield-based pricing is merged. Phase 3 zero-rate/discount-factor curves, four interpolation methods, an in-memory registry, and curve-based pricing are implemented; CI passed (235 base tests, 285 QuantLib-enabled tests, 86/86 day-count harness). Official holiday dates remain caller-supplied.  
> **Next:** Phase 4 — Yield solver and analytics.  
> **Evidence register:** [Validation status and evidence](docs/09_validation_status.md)

---

## Project Overview

BondForge is a specification-first fixed-income project defining a high-precision bond pricing engine. The repository contains eight normative specification documents (v1.2.1), a day-count validation harness, and now an installable Python package foundation (`bondforge` v0.1.0) with shared infrastructure, CI, and test scaffolding. The production day-count calculation layer, currency precision registry, coupon schedule generation, configurable business-day calendar primitives, yield-based pricing, and zero-rate/discount-factor curve runtime are implemented. Yield solving, analytics, and API service modules remain to be built. The specifications define support for multiple day-count conventions, business-day calendars, stub periods, ex-coupon handling, analytics, and yield-curve-based pricing.

**Core Philosophy:** *Precision through specification.* Financial conventions and acceptance requirements are specified before implementation. The 86-case day-count regression matrix, 42 direct QuantLib day-count comparisons, and two independent QuantLib dirty-price references (fixed-rate and zero-coupon) have passed. Three curve interpolation methods passed direct QuantLib 1.44 comparisons; cubic spline has deterministic unit coverage. Broader curve, solver, analytics, and end-to-end acceptance suites remain pending. See the [validation status register](docs/09_validation_status.md).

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
4. **Property-based invariants** – Reproducible property-test contracts are defined; the runtime suites remain to be implemented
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
| **Calendars (4)** | US, UK, TARGET, CUSTOM (JSON) |
| **Compounding (5)** | Annual, Semi-annual, Quarterly, Monthly, Continuous |
| **Ex-Coupon (3)** | Calendar Days, Business Days, Market-Specific |

### Analytics
- Yield to Maturity (specified safeguarded Newton + Brent-Dekker + bisection contract; runtime not implemented)
- Macaulay Duration, Modified Duration
- Convexity, DV01
- Price sensitivity (parallel/steepening/flattening shocks)
- Constant-elasticity demand model (theoretical, **no interior maximum**)

### Market Data
- Zero-rate and discount-factor curves implemented in Phase 3
- Linear-zero, linear-DF, log-linear-DF, and cubic-spline interpolation
- Curve validation, in-memory registry, and settlement-normalized curve-based pricing
- Forward/par curves, flat-forward interpolation, persistence and vendor ingestion deferred

---

## Target Architecture (Partially Implemented)

```
┌─────────────────────────────────────────────────────────────┐
│                      BondForge Core                          │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │  Instruments │  │  Schedules   │  │   Pricing Math   │   │
│  │  (Bond, ZCB) │──▶│  (Contract/  │──▶│  (PV, AI, YTM,   │   │
│  │  Validation) │   │   Adjusted)  │   │   Duration, Conv)│   │
│  └──────────────┘  └──────────────┘  └──────────────────┘   │
│         │                │                    │              │
│         ▼                ▼                    ▼              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              Conventions Engine                       │   │
│  │  Day-Count │ Business-Day │ Calendars │ Compounding  │   │
│  └──────────────────────────────────────────────────────┘   │
│         │                    │                              │
│         ▼                    ▼                              │
│  ┌──────────────────┐ ┌──────────────────┐                 │
│  │  Market Data     │ │   API Layer      │                 │
│  │  (Yield Curves,  │ │  (FastAPI)       │                 │
│  │   Discount Curves)│  Pricing │ Analytics │ Yield Solver │
│  │   Interpolation) │  │ Batch │ Health   │                 │
│  └──────────────────┘ └──────────────────┘                 │
└─────────────────────────────────────────────────────────────┘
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
| **2C** | Calendars and Coupon Schedule Engine | Forward/backward schedules, stubs, EOM, ICMA reference periods, payment adjustment and ex-coupon eligibility | Implemented and merged in PR #19; official holiday datasets remain caller-supplied. |
| **2D** | Cash-Flow and Pricing Engine | Coupon/principal cash flows, accrued interest, yield-based clean/dirty pricing, zero-coupon pricing and specified rounding sequence | Implemented and merged in PR #20; CI passed (216 base tests, 263 QuantLib-enabled tests, 2 direct pricing references) |
| **3** | Market Data and Curves | Zero-rate/discount-factor curves, validation, interpolation, registry and curve-based pricing | Implemented in PR #21; CI passed (235 base tests, 285 QuantLib-enabled tests, 3 direct curve interpolation references) |
| **4** | Yield Solver and Analytics | Contract-compliant yield solver, duration, convexity, DV01 and sensitivities | Planned |
| **5** | API Integration | Pydantic v2 request/response models, FastAPI application, error mapping and endpoints | Planned |
| **6** | Batch Processing | Batch pricing, vectorized execution and batch/parallel parity tests | Planned |
| **7** | Final Validation | Regression and property suites, QuantLib reference comparisons, end-to-end tests and performance verification | Planned |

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
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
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

> **Important:** The package foundation, day-count engine, and coupon schedule/calendar runtime are implemented. The complete bond pricing engine is not yet implemented: instrument models, accrued interest, pricing, curves, analytics, and API integration remain pending.

---

## Planned Implementation Workflow (Phase 2+)

> The commands below describe the intended future implementation workflow. They are not runnable against the current repository: the pricing engine, schedules, market data, analytics, API, and dashboard modules have not yet been created.

```bash
# Run property tests (when implemented)
pytest tests/property/ -v

# Run QuantLib reference validation (when implemented)
pytest tests/reference/ -v

# Start API server (when implemented)
uvicorn bondforge.api:app --reload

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
The following invariants must be verified across bounded, reproducible generated inputs. The corresponding runtime test suite has not yet been implemented or executed:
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

*BondForge – Built on specification. Yield-based pricing and zero-rate/discount-factor curve runtime implemented; yield solving, analytics, API, and broader end-to-end validation remain pending.*
