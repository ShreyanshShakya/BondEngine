# Phase 5C — Curve-Based Pricing API Implementation

## 1. Endpoint

```http
POST /v1/pricing/curve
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
  "curve_id": "string",
  "ex_coupon_days": 0
}
```

All fields from the yield-based `PricingRequest` except `yield_rate` and `compounding` are reused. The `curve_id` replaces them.

### Request validation

- All `BondInput` fields follow the same rules as `/v1/pricing`.
- `curve_id` must be a non-empty string (max 64 characters, no whitespace-only).
- `settlement_date` must be on or after the bond's issue date and on or before maturity.
- `ex_coupon_days` is optional (0–30); when omitted the bond-level value is used.

## 3. Response

```json
{
  "bond_id": "string",
  "currency": "USD",
  "settlement_date": "YYYY-MM-DD",
  "pricing_method": "CURVE_BASED",
  "clean_price": "101.25",
  "dirty_price": "101.87",
  "accrued_interest": "0.62",
  "discount_curve_id": "USD-2026-12-05",
  "cash_flows": [
    {
      "period": 1,
      "payment_date": "2026-07-01",
      "coupon_amount": "2.50",
      "principal_amount": "0.00",
      "total_amount": "2.50",
      "year_fraction": "0.5"
    }
  ]
}
```

All monetary values and year fractions are serialized as **strings** to preserve precision.

The `pricing_method` is always `CURVE_BASED`. The `discount_curve_id` echoes the resolved curve identifier.

## 4. Dependency injection

The endpoint relies on two injected dependencies:

| Dependency | Provider | Resolution |
|------------|----------|------------|
| `CalendarProvider` | `get_calendar_provider` | App state populated by `create_app()` |
| `CurveRegistry` | `get_curve_registry` | App state populated by `create_app()` |

Both are injected into the service function. The application factory accepts an optional pre-populated `CurveRegistry` for testing or custom configurations.

## 5. Curve resolution and validation

1. **Calendar lookup** — The `CalendarProvider` resolves the bond's `calendar` code. Unknown codes raise `CalendarNotFoundError` → `404 CALENDAR_NOT_FOUND`.

2. **Curve lookup** — The `CurveRegistry` resolves the `curve_id`. Unknown IDs raise `CurveNotFoundError` → `404 CURVE_NOT_FOUND`.

3. **Calendar match** — The core function validates that the resolved calendar code matches the bond's calendar code. Mismatch raises `BondValidationError` → `400 VALIDATION_ERROR`.

4. **Currency compatibility** — The core function compares the bond's currency (normalized by the precision registry) with the curve's currency. Mismatch raises `BondValidationError` → `400 VALIDATION_ERROR`.

5. **Settlement date** — The core function validates `settlement_date >= curve.valuation_date`. If earlier, it raises `CurveSettlementDateError` (a `BondValidationError` and backward-compatible `ValueError`) → `400 VALIDATION_ERROR`. The public response uses the standard sanitized message `Bond input validation failed`; internal exception details are not exposed.

6. **Extrapolation** — If any cash flow date falls beyond the curve's last pillar, the core function raises `ExtrapolationError` → `422 EXTRAPOLATION_ERROR`.

## 6. Response contract

| Field | Type | Description |
|-------|------|-------------|
| `bond_id` | string | Echoed from request |
| `currency` | string | ISO 4217 code |
| `settlement_date` | string (YYYY-MM-DD) | Settlement date used |
| `pricing_method` | string | Always `CURVE_BASED` |
| `clean_price` | string | Decimal string, currency-precision rounded |
| `dirty_price` | string | Decimal string, currency-precision rounded |
| `accrued_interest` | string | Decimal string, currency-precision rounded |
| `discount_curve_id` | string | The resolved curve identifier |
| `cash_flows` | array of objects | See below |

Each cash flow object:

| Field | Type | Description |
|-------|------|-------------|
| `period` | integer | Coupon period number |
| `payment_date` | string (YYYY-MM-DD) | Payment date |
| `coupon_amount` | string | Coupon amount as decimal string |
| `principal_amount` | string | Principal amount as decimal string |
| `total_amount` | string | Sum of coupon + principal |
| `year_fraction` | string | Year fraction as decimal string |

All monetary values and year fractions are serialized as strings. `dirty_price = clean_price + accrued_interest` holds exactly at the currency precision.

## 7. Error mapping

| Condition | HTTP | Error code | Message |
|-----------|------|------------|---------|
| Malformed JSON / Pydantic validation | 400 | `VALIDATION_ERROR` | `Request validation failed` |
| Unknown calendar code | 404 | `CALENDAR_NOT_FOUND` | `Requested calendar was not found` |
| Unknown curve ID | 404 | `CURVE_NOT_FOUND` | `Requested curve was not found` |
| Calendar code mismatch | 400 | `VALIDATION_ERROR` | `Bond input validation failed` |
| Currency mismatch | 400 | `VALIDATION_ERROR` | `Bond input validation failed` |
| Settlement before curve valuation date | 400 | `VALIDATION_ERROR` | `Bond input validation failed` |
| Settlement date outside bond life | 400 | `VALIDATION_ERROR` | `Bond input validation failed` |
| Extrapolation beyond curve range | 422 | `EXTRAPOLATION_ERROR` | `Curve extrapolation is not permitted` |
| Calculation failure (other) | 500 | `CALCULATION_ERROR` | `A financial calculation failed` |
| Unexpected failure | 500 | `INTERNAL_ERROR` | `An unexpected error occurred` |

All error responses follow the standardized envelope:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Bond input validation failed",
    "details": { "field_errors": [...] },
    "request_id": "req_abc123"
  }
}
```

The `X-Request-ID` header is always present and matches the `request_id` in the body.

## 8. Request/Response example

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
  "curve_id": "USD-2026-12-05"
}
```

### Response (HTTP 200)

```json
{
  "bond_id": "API-FIXED-001",
  "currency": "USD",
  "settlement_date": "2026-12-05",
  "pricing_method": "CURVE_BASED",
  "clean_price": "101.25",
  "dirty_price": "101.87",
  "accrued_interest": "0.62",
  "discount_curve_id": "USD-2026-12-05",
  "cash_flows": [
    {
      "period": 1,
      "payment_date": "2026-07-01",
      "coupon_amount": "25.00",
      "principal_amount": "0.00",
      "total_amount": "25.00",
      "year_fraction": "0.5"
    },
    {
      "period": 2,
      "payment_date": "2027-01-01",
      "coupon_amount": "25.00",
      "principal_amount": "0.00",
      "total_amount": "25.00",
      "year_fraction": "0.5"
    }
  ]
}
```

## 9. Financial correctness guarantees

- **Core delegation**: The endpoint delegates all financial math to `bondforge.pricing.price_bond_from_curve()`.
- **No duplication**: No pricing math is duplicated in the API layer.
- **Core parity**: For identical bond/settlement/curve inputs, the API result exactly matches a direct core call (verified by parity tests).
- **Decimal serialization**: All monetary values and year fractions are serialized as strings; no `float` conversion occurs.
- **Currency rounding**: The core engine applies the currency's minor-unit rounding; the API preserves the rounded values.
- **Invariant**: `dirty_price = clean_price + accrued_interest` holds exactly at the currency precision.

## 10. Scope exclusions

The following are **not** implemented in Phase 5C:

- Yield solver API
- Duration, convexity, DV01, KRD, sensitivity endpoints
- Batch pricing
- Curve construction/management endpoints
- Curve persistence / database
- Authentication / authorization
- Database persistence
- External market-data ingestion

## 11. Testing

- 8 dedicated curve-pricing integration tests
- Core/API parity test comparing API result with direct `price_bond_from_curve()` call
- Flat-curve equivalence test (curve-based vs yield-based pricing)
- Error-case coverage: missing curve, currency mismatch, settlement before valuation, extrapolation
- All existing Phase 5A/5B tests pass unchanged
- 372 tests are collected in the current CI suite; use the latest GitHub Actions result as the authoritative pass count.

## 12. Quality gates

- `pytest tests/api/ -v` → 74 passed
- `pytest -q` → all tests pass (see current GitHub Actions run for the verified count)
- `ruff check src/bondforge tests` → clean
- `ruff format --check src/bondforge tests` → clean
- `mypy --config-file mypy-api.ini src/bondforge/api tests/api` → success
- `mypy --strict src/bondforge` → success (core mypy)
- `python -m build` → sdist + wheel built successfully
- `python -c "import bondforge; print(bondforge.__version__)"` → works without FastAPI