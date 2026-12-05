# Phase 5D — Bond Analytics API Implementation

## 1. Endpoint

```http
POST /v1/analytics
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
  "yield_rate": "string",
  "compounding": "ANNUAL | SEMIANNUAL | QUARTERLY | MONTHLY | CONTINUOUS",
  "ex_coupon_days": 0,
  "demand_elasticity": {
    "reference_price": "100",
    "reference_quantity": "1",
    "elasticity": "-1"
  }
}
```

All `BondInput` fields follow the same rules as `/v1/pricing`.

### Request Validation

- `yield_rate` must be a finite decimal string (can be negative for continuous compounding).
- `settlement_date` must be on or after the bond's issue date and **strictly before** maturity date.
- `compounding` must be a valid `CompoundingFrequency` enum value.
- **Yield domain**: For periodic compounding with frequency `m`, the yield must satisfy `yield > -m`:
  - ANNUAL: yield > -1
  - SEMIANNUAL: yield > -2
  - QUARTERLY: yield > -4
  - MONTHLY: yield > -12
  - CONTINUOUS: any finite real yield
- `ex_coupon_days` (optional): Override bond-level ex-coupon days (0–30)
- `demand_elasticity` (optional): Enables the theoretical constant-elasticity model. Its optional decimal-string fields default to reference price `100`, reference quantity `1`, and elasticity `-1`. Reference price and quantity must be positive; elasticity must be strictly negative. The calculated clean bond price is used as current price.

## 3. Response

```json
{
  "yield_to_maturity": "0.0475",
  "macaulay_duration": "4.123456789",
  "modified_duration": "3.987654321",
  "convexity": "18.7654321",
  "dv01": "0.0405",
  "price_sensitivity": {
    "base_price": "101.87",
    "shocked_prices": {
      "PARALLEL_UP_100BP": "99.82",
      "PARALLEL_DOWN_100BP": "103.98",
      "STEEPENING": "101.15",
      "FLATTENING": "102.58"
    },
    "price_changes": {
      "PARALLEL_UP_100BP": "-2.05",
      "PARALLEL_DOWN_100BP": "2.11",
      "STEEPENING": "-0.72",
      "FLATTENING": "0.71"
    },
    "dv01": "0.0405",
    "convexity_adjustment": "0.00123"
  }
}
```

All numeric values are serialized as **strings** to preserve precision. When demand analytics are requested, the response also contains `demand_elasticity` with reference parameters, current clean price, implied quantity, and revenue. Otherwise this field is `null`.

### Sensitivity Scenarios

The `price_sensitivity` object contains four standard yield-shock scenarios:

| Scenario | Short End Shift | Long End Shift |
|----------|-----------------|----------------|
| `PARALLEL_UP_100BP` | +100bp | +100bp |
| `PARALLEL_DOWN_100BP` | -100bp | -100bp |
| `STEEPENING` | -50bp | +50bp |
| `FLATTENING` | +50bp | -50bp |

The shift is linearly interpolated by time-to-maturity weight for each cash flow.

## 4. Dependency Injection

The endpoint uses the existing `CalendarProvider` dependency:

| Dependency | Provider | Resolution |
|------------|----------|------------|
| `CalendarProvider` | `get_calendar_provider` | App state populated by `create_app()` |

## 5. Analytics Behavior

The endpoint delegates to `bondforge.analytics.calculate_analytics()` which computes:

1. **Cash flows**: Eligible future cash flows with day-count fractions (reuses pricing engine logic)
2. **Price and derivatives**: Base price, modified duration, convexity, DV01
3. **Macaulay duration**: Weighted average time to cash flows
4. **Modified duration**: `Macaulay / (1 + y/m)` for periodic, `Macaulay` for continuous
5. **Convexity**: Second-order price sensitivity
6. **DV01**: `modified_duration * base_price * 0.0001`
7. **Price sensitivity**: Four scenarios with linear time-weighted shifts
8. **Optional demand elasticity**: `Q(P) = Q0 * (P / P0)^epsilon`; revenue is `P * Q(P)`. Inputs are request parameters, and no optimal price is inferred.

### Ex-Coupon Behavior

`ex_coupon_days` is an **override**, not additive. When omitted (`null`), the core uses the bond-level `ex_coupon_days`. When provided, the request value is passed directly to the core.

## 6. Error Mapping

| Condition | HTTP | Error Code | Message |
|-----------|------|------------|---------|
| Malformed JSON / Pydantic validation | 400 | `VALIDATION_ERROR` | `Request validation failed` (details in `field_errors`) |
| Unknown calendar code | 404 | `CALENDAR_NOT_FOUND` | `Requested calendar was not found` |
| Settlement before issue date | 400 | `VALIDATION_ERROR` | `Settlement date cannot be before issue date` |
| Settlement on/after maturity | 400 | `VALIDATION_ERROR` | `Settlement date must be before maturity date` |
| Non-finite yield | 400 | `VALIDATION_ERROR` | `Decimal value must be finite` |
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
  "yield_rate": "0.0475",
  "compounding": "SEMIANNUAL"
}
```

### Response (HTTP 200)

```json
{
  "yield_to_maturity": "0.0475",
  "macaulay_duration": "4.123456789012345",
  "modified_duration": "3.987654321098765",
  "convexity": "18.765432109876543",
  "dv01": "0.0405123456789",
  "price_sensitivity": {
    "base_price": "101.87654321",
    "shocked_prices": {
      "PARALLEL_UP_100BP": "99.82123456",
      "PARALLEL_DOWN_100BP": "103.98765432",
      "STEEPENING": "101.15234567",
      "FLATTENING": "102.58987654"
    },
    "price_changes": {
      "PARALLEL_UP_100BP": "-2.05530865",
      "PARALLEL_DOWN_100BP": "2.11111111",
      "STEEPENING": "-0.72419754",
      "FLATTENING": "0.71333333"
    },
    "dv01": "0.0405123456789",
    "convexity_adjustment": "0.00123456789"
  }
}
```

## 8. Financial Correctness Guarantees

- **Core delegation**: All financial math in `bondforge.analytics.calculate_analytics()`
- **No duplication**: No analytics formulas in API layer
- **Core parity**: API result exactly matches direct core call (verified by parity tests)
- **Decimal serialization**: All numeric values serialized as strings
- **Complete sensitivity**: All four standard scenarios with proper interpolation

## 9. Scope Exclusions

- Empirical elasticity calibration and optimal-price optimization (the theoretical demand/revenue calculation is implemented)
- Key rate durations (KRD) beyond the four scenarios
- Credit risk analytics
- Option-adjusted analytics
- Batch analytics

## 10. Testing

- Dedicated analytics integration tests, including out-of-sample bond terms and configurable demand elasticity
- Core/API parity test for all measures
- Sensitivity scenario completeness test
- Decimal-string serialization verification
- Error-case coverage: invalid yield, domain violation, settlement bounds, missing calendar, and invalid elasticity inputs
- Negative yield (continuous compounding) test
- Fixed-rate and zero-coupon bond tests
- Ex-coupon override test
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