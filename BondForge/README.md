# BondForge – High-Precision Bond Pricing Engine

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Phase](https://img.shields.io/badge/Phase-1%20Specification%20v1.2.1-orange.svg)]()
[![QuantLib](https://img.shields.io/badge/QuantLib-Validated-blue.svg)]()

> **Status:** Phase 1 Complete – Financial Specification Hardening & Validation (v1.2.1)  
> **Next:** Phase 2 – Repository Setup & Core Infrastructure

---

## Project Overview

BondForge is a high-precision bond pricing engine designed for financial institutions requiring accurate, auditable, and performant fixed-income analytics. The engine implements industry-standard pricing mathematics with explicit support for multiple day-count conventions, business-day calendars, stub periods, ex-coupon handling, and yield-curve-based pricing.

**Core Philosophy:** *Precision through specification.* Every financial convention is documented, tested against QuantLib references, and verified with property-based invariants before implementation.

---

## Problem Statement

Existing bond pricing libraries suffer from:
- **Ambiguous convention implementations** leading to pricing discrepancies
- **Monolithic designs** that couple pricing logic with specific frameworks
- **Insufficient testing** against independent references (QuantLib)
- **Poor auditability** – results don't trace which conventions were used
- **Performance vs. precision tradeoffs** without clear documentation

BondForge addresses these by:
1. **Specification-first development** – No code before financial math is defined
2. **Convention traceability** – Every result identifies exact conventions used
3. **QuantLib cross-validation** – Empirical evidence of correctness
4. **Property-based invariants** – Mathematical properties verified automatically
5. **Hybrid precision model** – Decimal at boundaries, float64 for computation

---

## Scope (Phase 1 Deliverables)

### Supported Instruments
| Type | Status |
|------|--------|
| Fixed-rate coupon bond | ✅ Specified & Validated |
| Zero-coupon bond | ✅ Specified & Validated |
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
- Yield to Maturity (Newton-Raphson + bisection fallback, **correct derivative**)
- Macaulay Duration, Modified Duration
- Convexity, DV01
- Price sensitivity (parallel/steepening/flattening shocks)
- Constant-elasticity demand model (theoretical, **no interior maximum**)

### Market Data
- Zero-rate curves, discount factor curves
- Multiple interpolation methods
- Curve validation and registry
- Curve-based pricing mode

---

## High-Level Architecture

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

### Key Architectural Decisions

1. **Contractual vs. Adjusted Schedules Separated** – Accrual dates preserved; payment dates adjusted
2. **Convention Independence** – Day-count, business-day, calendar, compounding all orthogonal
3. **Decimal at Boundaries** – Input/output monetary values use `Decimal`; computation uses `float64`
4. **QuantLib as Reference** – Not a dependency; used only for validation
5. **Pydantic v2 Schemas** – Strict validation with convention traceability in responses
6. **Market Data Engine** – Separate yield curve / discount curve construction with interpolation
7. **Rounding Sequence** – Round dirty price + AI independently, derive clean price
8. **Ex-Coupon Entitlement** – Coupon excluded, principal preserved in eligible cash flows

---

## Development Roadmap (Revised Priority)

| Phase | Duration | Focus | Deliverables | Priority |
|-------|----------|-------|--------------|----------|
| **1. Specification** | 2 hrs | Financial math & requirements | ✅ 8 spec docs + README | Critical |
| **2. Infrastructure** | 4 hrs | Repo setup, data models, conventions | Project structure, Pydantic models, convention engine | Critical |
| **3. Schedule Engine** | 4 hrs | Coupon schedule generation | Contractual/adjusted schedules, stubs, ex-coupon | Critical |
| **4. Pricing Engine** | 6 hrs | Core PV, AI, clean/dirty price | Vectorized pricing, zero-coupon, all conventions | Critical |
| **5. Analytics** | 4 hrs | YTM solver, duration, convexity | Newton-Raphson, sensitivities, elasticity | Critical |
| **6. Market Data** | 3 hrs | Yield curves, discount curves, interpolation | Curve building, DF generation, validation | High |
| **7. API & Validation** | 4 hrs | FastAPI, QuantLib tests, property tests | Endpoints, CI/CD, benchmark suite | High |
| **8. Batch/Parallel** | 2 hrs | High-throughput processing | Vectorized batch, thread pool, parity tests | Critical |
| **9. Dashboard** | 2 hrs | Streamlit visualization | Price/yield curves, scenario analysis | Low |

**Total Estimated:** ~31 hours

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
| 07 | [`invariants.md`](docs/07_invariants.md) | 21 core invariants, tolerances, property tests, QuantLib validation | 1.2.1 |
| 08 | [`market_data_specification.md`](docs/08_market_data_specification.md) | Curve models, interpolation, validation, registry, pricing integration | 1.2.1 |

---

## Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Language | Python | 3.12+ |
| Validation | Pydantic | v2 |
| Numerics | NumPy | ≥1.26 |
| Optimization | SciPy | ≥1.11 |
| Dates | `datetime` + `dateutil` | stdlib + 2.8+ |
| Reference | QuantLib | ≥1.34 (validation only) |
| API | FastAPI | ≥0.109 |
| Dashboard | Streamlit | ≥1.31 |
| Testing | pytest + Hypothesis | ≥7.4 / ≥6.99 |
| Benchmarking | pytest-benchmark | ≥4.0 |
| Container | Docker | ≥24.0 |

---

## Getting Started (Phase 2+)

```bash
# Clone and setup
git clone <repo>
cd BondForge
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run property tests
pytest tests/property/ -v

# Run QuantLib reference validation
pytest tests/reference/ -v

# Start API server
uvicorn bondforge.api:app --reload

# Start dashboard
streamlit run dashboard/app.py
```

---

## Conventions & Standards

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

## Validation Strategy

### 1. QuantLib Cross-Validation
Every pricing calculation tested against QuantLib reference:
```python
our_price = bondforge.price(bond, settlement, yield)
ql_price = quantlib_price(bond, settlement, yield)
assert abs(our_price - ql_price) < TOLERANCE[convention]
```

### 2. Property-Based Testing (Hypothesis)
Mathematical invariants verified across random inputs:
- Price monotonicity in yield
- Dirty = Clean + Accrued Interest (after rounding sequence)
- Zero-coupon has no intermediate coupons
- Schedule dates strictly ascending
- Batch ≈ Sequential ≈ Parallel (within parity tolerances)
- Ex-coupon produces negative AI and excludes coupon from eligible CFs
- Newton-Raphson derivative correctness: `f'(y) = -ModD × P` (periodic)

### 3. Reference Test Cases
Curated test cases for each convention with known expected values (see `02_financial_conventions.md` §1.3).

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

*BondForge – Built on specification. Validated by reference. Designed for production.*