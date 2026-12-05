# Phase 6 — Batch Yield-Based Pricing API

## Endpoint

```http
POST /v1/pricing/batch
Content-Type: application/json
```

## Request contract

The top-level body contains one required `requests` array with 1–10,000 entries. Each entry uses the same schema and validation rules as `POST /v1/pricing`.

```json
{
  "requests": [
    {
      "bond": {
        "bond_id": "BATCH-001",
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
      "yield_rate": "0.04",
      "compounding": "SEMIANNUAL"
    }
  ]
}
```

The top-level object rejects unknown fields, a missing `requests` property, an empty array, and arrays larger than 10,000 entries. Individual entries are deliberately accepted as raw JSON values at the envelope boundary and validated independently as `PricingRequest` instances. This prevents one malformed item from rejecting the entire batch.

## Response contract

The endpoint returns HTTP 200 when the top-level batch is valid, including when some or all items fail. Each item contains:

- `index`: zero-based position in the input array.
- `status`: `SUCCESS` or `FAILED`.
- `result`: the same typed `PricingResponse` returned by the single-pricing endpoint, or null.
- `error`: sanitized item error details, or null.

The summary contains `total`, `succeeded`, `failed`, `validation_errors`, and `calculation_errors`. The following invariants hold:

```text
total = succeeded + failed
failed = validation_errors + calculation_errors
```

Validation errors include per-item Pydantic schema failures, missing calendars, bond validation failures, and currency validation failures. Calculation errors include known calculation failures and unexpected item-level exceptions. Unexpected exception text is never returned to clients.

## Processing semantics

- Items are processed sequentially in input order.
- A failure is isolated to its item; later items continue.
- Response ordering is stable and each response carries the original zero-based index.
- Pricing calculations delegate to the existing `calculate_pricing()` service and core `price_bond()` implementation. No financial formulas are duplicated in the batch layer.
- Monetary values and cash-flow year fractions retain the single-pricing endpoint's string serialization.
- The endpoint is yield-based only. Curve-based batch pricing, asynchronous execution, persistence, and parallel/vectorized pricing are outside this milestone.

## Example response

```json
{
  "results": [
    {
      "index": 0,
      "status": "SUCCESS",
      "result": {
        "bond_id": "BATCH-001",
        "currency": "USD",
        "settlement_date": "2026-12-05",
        "pricing_method": "YIELD_BASED",
        "clean_price": "1000.00",
        "dirty_price": "1000.00",
        "accrued_interest": "0.00",
        "discount_curve_id": null,
        "cash_flows": []
      },
      "error": null
    },
    {
      "index": 1,
      "status": "FAILED",
      "result": null,
      "error": {
        "category": "VALIDATION",
        "code": "VALIDATION_ERROR",
        "message": "Batch item validation failed",
        "field_errors": [
          {"field": "bond.face_value", "message": "Value must be positive"}
        ]
      }
    }
  ],
  "summary": {
    "total": 2,
    "succeeded": 1,
    "failed": 1,
    "validation_errors": 1,
    "calculation_errors": 0
  }
}
```

The example prices are illustrative; the actual result is produced by the core engine.

## Validation coverage

The batch integration tests cover:
- Single-endpoint parity for identical input.
- Stable result ordering and original indices.
- Mixed valid/invalid items with continued processing.
- Runtime calendar lookup failure isolation.
- Non-object JSON item isolation.
- Empty top-level batch rejection.
- Decimal-string monetary output and dirty/clean/accrued invariant.
