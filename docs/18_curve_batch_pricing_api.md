# Phase 7 — Curve-Based Batch Pricing API

## Endpoint

```http
POST /v1/pricing/curve/batch
Content-Type: application/json
```

## Request contract

The top-level body contains a required `requests` array with 1–10,000 entries. Each item follows the same schema and validation rules as `POST /v1/pricing/curve`:

- `bond`: bond specification.
- `settlement_date`: settlement date.
- `curve_id`: identifier of a curve already registered in the application `CurveRegistry`.
- `ex_coupon_days`: optional request-level override.

The envelope rejects unknown top-level fields, missing or empty arrays, and arrays exceeding 10,000 entries. Items are accepted as raw JSON values at the envelope boundary and validated independently as `CurvePricingRequest` instances. A malformed item therefore does not reject otherwise valid items.

Example:

```json
{
  "requests": [
    {
      "bond": {
        "bond_id": "CURVE-BATCH-001",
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
  ]
}
```

The curve must already be present in the injected registry. This endpoint does not create, update, or persist curves.

## Response contract

A valid top-level batch returns HTTP 200 even if some or all items fail. The response uses the same `BatchPricingResponse` envelope as yield-based batch pricing:

- `index`: zero-based input position.
- `status`: `SUCCESS` or `FAILED`.
- `result`: the same `PricingResponse` schema as `POST /v1/pricing/curve`, including `discount_curve_id`, or null.
- `error`: sanitized item error, or null.

Summary fields are `total`, `succeeded`, `failed`, `validation_errors`, and `calculation_errors`. The response enforces:

```text
total = succeeded + failed
failed = validation_errors + calculation_errors
```

## Per-item error classification

| Failure | Category | Code |
|---|---|---|
| Pydantic item schema failure | VALIDATION | `VALIDATION_ERROR` |
| Calendar not registered | VALIDATION | `CALENDAR_NOT_FOUND` |
| Curve not registered | VALIDATION | `CURVE_NOT_FOUND` |
| Bond/currency validation failure | VALIDATION | `VALIDATION_ERROR` |
| Curve structural/financial validation failure | VALIDATION | `CURVE_VALIDATION_ERROR` |
| Curve extrapolation | CALCULATION | `EXTRAPOLATION_ERROR` |
| Other curve calculation failure | CALCULATION | `CURVE_ERROR` |
| Core calculation failure | CALCULATION | `CALCULATION_ERROR` |
| Unexpected item exception | CALCULATION | `INTERNAL_ERROR` |

Unexpected exception details are logged server-side with the item index and are never returned to clients. A failed item does not abort later items.

## Processing and financial semantics

- Items are processed sequentially in input order; results retain their original indices.
- Each item delegates to the existing `calculate_curve_pricing()` service and core `price_bond_from_curve()` implementation. The batch layer contains no pricing formulas.
- Curve lookup, currency matching, valuation-date checks, no-extrapolation behavior, cash-flow eligibility, ex-coupon handling, accrued interest, and rounding remain identical to the single-item curve endpoint.
- The same in-memory `CurveRegistry` and `CalendarProvider` dependencies are used for every item in the request.
- Monetary values and cash-flow year fractions retain decimal-string serialization.
- The existing `POST /v1/pricing/batch` yield-based contract is unchanged.
- Parallel execution, asynchronous jobs, persistence, and curve ingestion remain out of scope.

## Validation coverage

The integration suite covers:
- Batch/single endpoint parity and stable ordering.
- Per-item schema failure and missing-curve isolation.
- Missing-calendar isolation.
- Extrapolation isolation while later items continue.
- Non-object JSON item isolation.
- Decimal-string monetary output and dirty/clean/accrued invariant.
- Empty and oversized envelope rejection.
- Unknown top-level field rejection.
