# Phase 5D — Yield Solver API Implementation

## 1. Endpoint

```http
POST /v1/yield/solve
Content-Type: application/json
```

## 2. Request

```json
{
  "bond": {
    "bond_id": "string",
    "instrument_type": "FIXED_RATE | ZERO_COUPON",
    "face_value": "string",
    "coupon_rate": "string",
    "issue_date": "YYYY-MM-DD",
    "maturity_date": "YYYY-MM-DD",
    "coupon_frequency": 1 | 2 | 4 | 12,
    "day_count": "ACT_ACT_ISDA | ACT_ACT_ICMA | ACT_360 | ACT_365_FIXED | THIRTY_360_US | THIRTY_E_360 | THIRTY_E_360_ISDA",
    "business_day_convention": "FOLLOWING | MODIFIED_FOLLOWING | PRECEDING",
    "calendar": "CUSTOM | US | GB | DE | FR | ...",
    "currency": "USD | EUR | JPY | ...",
    "first_coupon_date": "YYYY-MM-DD | null",
    "last_coupon_date": "YYYY-MM-DD | null",
    "end_of_month_rule": false,
    "stub_convention": "SHORT_FIRST | LONG_FIRST",
    "ex_coupon_days": 0,
    "ex_coupon_convention": "CALENDAR_DAYS | BUSINESS_DAYS",
    "generation_mode": "BACKWARD"
  },
  "settlement_date": "YYYY-MM-DD",
  "market_dirty_price": "string",
  "compounding": "ANNUAL | SEMIANNUAL | QUARTERLY | MONTHLY | CONTINUOUS",
  "initial_guess": 0.05,
  "abs_tolerance": 1e-10,
  "rel_tolerance": 1e-12,
  "max_iterations": 100,
  "ex_coupon_days": 0
}
```

All `BondInput` fields follow the same rules as `/v1/pricing`.

### Request Validation

- `market_dirty_price` must be a finite, strictly positive decimal string.
- `settlement_date` must be on or after the bond's issue date and **strictly before** maturity date.
- `compounding` must be a valid `CompoundingFrequency` enum value.
- `initial_guess` (optional): If provided, must be finite and within the operational search bounds:
  - ANNUAL: [-0.9999999999, 10.0]
  - SEMIANNUAL: [-1.9999999999, 10.0]
  - QUARTERLY: [-3.9999999999, 10.0]
  - MONTHLY: [-11.9999999999, 10.0]
  - CONTINUOUS: [-10.0, 10.0]
- `abs_tolerance`: Finite, > 0, ≤ 1e-6 (default: 1e-10)
- `rel_tolerance`: Finite, > 0, ≤ 1e-8 (default: 1e-12)
- `max_iterations`: Integer from 10 through 1000 (default: 100)
- `ex_coupon_days` (optional): Override bond-level ex-coupon days (0–30)
- **Yield domain**: For periodic compounding with frequency `m`, the solved yield must satisfy `yield > -m`. The API validates the initial guess and solver bounds enforce this domain.

## 3. Response

```json
{
  "yield_rate": "0.0475",
  "compounding": "SEMIANNUAL",
  "iterations": 12,
  "converged": true,
  "final_residual": "1.23e-11",
  "status": "CONVERGED"
}
```

All numeric values are serialized as **strings** to preserve precision.

The `status` field is one of:
- `CONVERGED`: Solver converged within tolerances
- `MAX_ITER`: Maximum iterations reached without convergence
- `DOMAIN_ERROR`: Evaluation error during solving (e.g., non-finite price)
- `BRACKET_FAILED`: No sign-changing bracket found within operational bounds

**Important**: A failed or non-converged solve (`converged: false`) still returns the solver's best estimate and residual. Do not interpret a 200 response as implying a valid solved yield — always check `converged` and `status`.

## 4. Dependency Injection

The endpoint uses the existing `CalendarProvider` dependency:

| Dependency | Provider | Resolution |
|------------|----------|------------|
| `CalendarProvider` | `get_calendar_provider` | App state populated by `create_app()` |

The calendar is resolved from the bond's `calendar` code.

## 5. Solver Behavior

The endpoint delegates to `bondforge.analytics.solve_yield()` which implements:

1. **Bounded safeguarded Newton-Raphson** with Brent-Dekker fallback
2. **Operational search bounds** (not mathematical domain limits):
   - Periodic (frequency `m`): `[-m + 1e-10, 10.0]`
   - Continuous: `[-10.0, 10.0]`
3. **Initial guess**: If not provided, uses approximate yield formula:
   - Fixed-rate: `(C + (F - P) / T) / ((F + P) / 2)`
   - Zero-coupon: `(F/P)^(1/T) - 1`
4. **Deterministic bracket search**: Expands radius up to 20 times (`MAX_BRACKET_EXPANSIONS`)
5. **Newton phase**: Up to `max_iter // 2` iterations
6. **Brent fallback**: Remaining iterations with `brentq`

## 6. Error Mapping

| Condition | HTTP | Error Code | Message |
|-----------|------|------------|---------|
| Malformed JSON / Pydantic validation | 400 | `VALIDATION_ERROR` | `Request validation failed` (details in `field_errors`) |
| Unknown calendar code | 404 | `CALENDAR_NOT_FOUND` | `Requested calendar was not found` |
| Settlement before issue date | 400 | `VALIDATION_ERROR` | `Settlement date cannot be before issue date` |
| Settlement on/after maturity | 400 | `VALIDATION_ERROR` | `Settlement date must be before maturity date` |
| Invalid market price (non-finite, ≤ 0) | 400 | `VALIDATION_ERROR` | `Value must be positive` |
| Invalid initial guess (out of bounds) | 400 | `VALIDATION_ERROR` | `initial_guess must be finite and within operational bounds [...]` |
| Invalid tolerance/iteration values | 400 | `VALIDATION_ERROR` | Pydantic constraint violation |
| Yield domain violation (periodic) | 400 | `VALIDATION_ERROR` | `Yield must be greater than {-m} for {compounding} compounding` |
| Calculation failure | 500 | `CALCULATION_ERROR` | `A financial calculation failed` |
| Unexpected failure | 500 | `INTERNAL_ERROR` | `An unexpected error occurred` |

All error responses follow the standardized envelope with `X-Request-ID` header.

## 7. Request/Response Example

### Request

```json
{
  "bond": {
    "bond_id": "API-FIXED-001",
    "instrument_type": "FIXED_RATE",
    "face_value": "1000.00",
    "coupon_rate": "0.05",
    "issue_date": "2024-01-01",
    "maturity_date": "2029-01-01",
    "coupon_frequency": 2,
    "day_count": "ACT_365_FIXED",
    "business_day_convention": "FOLLOWING",
    "calendar": "CUSTOM",
    "currency": "USD"
  },
  "settlement_date": "2026-12-05",
  "market_dirty_price": "101.87",
  "compounding": "SEMIANNUAL"
}
```

### Response (HTTP 200)

```json
{
  "yield_rate": "0.04750223361335873",
  "compounding": "SEMIANNUAL",
  "iterations": 8,
  "converged": true,
  "final_residual": "2.34e-12",
  "status": "CONVERGED"
}
```

## 8. Financial Correctness Guarantees

- **Core delegation**: All financial math in `bondforge.analytics.solve_yield()`
- **No duplication**: No pricing math in API layer
- **Core parity**: API result exactly matches direct core call (verified by parity tests)
- **Decimal serialization**: All numeric values serialized as strings
- **Solver status transparency**: All four terminal statuses exposed; `converged` flag distinguishes success

## 9. Scope Exclusions

- Batch yield solving
- Yield curve construction
- Option-adjusted spread (OAS)
- Credit spreads / z-spreads

## 10. Testing

- 13 dedicated yield solver integration tests
- Core/API parity test
- Decimal-string serialization verification
- Error-case coverage: invalid price, invalid guess, invalid tolerances, settlement bounds, missing calendar
- Negative yield (continuous compounding) test
- Fixed-rate and zero-coupon bond tests
- All existing Phase 5A/5B/5C tests pass unchanged
- 397 total tests pass

## 11. Quality Gates

- `pytest tests/api/ -v` → 99 passed (including 25 new)
- `pytest -q` → 397 passed
- `ruff check src/bondforge tests` → clean
- `ruff format --check src/bondforge tests` → clean
- `mypy --config-file mypy-api.ini src/bondforge/api tests/api` → success
- `mypy --strict src/bondforge` → success
- `python -m build` → sdist + wheel built successfully