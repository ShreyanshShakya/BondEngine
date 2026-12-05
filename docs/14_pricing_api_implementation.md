# Phase 5B — Yield-Based Pricing API

## Scope

Phase 5B exposes the existing core yield-based pricing engine through a synchronous HTTP endpoint:

- `POST /v1/pricing`
- Fixed-rate and zero-coupon instruments
- All supported core coupon, day-count, business-day, calendar, stub, and ex-coupon conventions
- Caller-registered calendars only; no implicit holiday-calendar fallback
- Yield-based pricing only

Curve-based pricing, yield solving, analytics, batch processing, persistence, authentication, and market-data ingestion are outside this milestone.

## Architecture

The endpoint uses the API request models, resolves the requested calendar through the injected `CalendarProvider`, converts the validated payload to the core `Bond` model, and delegates the calculation to `bondforge.pricing.price_bond()`.

The API service contains no pricing formulas and does not duplicate cash-flow discounting or accrued-interest logic.

## Request and validation contract

The request contains:

- A bond specification with instrument type, face value, coupon rate, issue/maturity dates, coupon frequency, day-count convention, business-day convention, calendar, and currency
- Optional first/last coupon dates, end-of-month rule, stub convention, ex-coupon settings, and schedule generation mode
- Settlement date, yield rate, and compounding frequency
- An optional request-level ex-coupon-day override

Monetary values and rates are supplied as decimal strings. Decimal inputs must be finite. Face value must be strictly positive. Fixed-rate instruments require a strictly positive coupon rate; zero-coupon instruments require a zero coupon rate. Periodic-compounding yields must satisfy the core domain `yield > -m`, where `m` is the compounding frequency. Continuous compounding has no corresponding finite lower-domain bound in the request schema.

Ex-coupon days are restricted to the core engine's inclusive range of 0–30, both on the bond and on the request override. Unknown or unregistered calendars return `CALENDAR_NOT_FOUND`.

Unknown request fields are rejected.

## Response contract

The success response includes bond ID, normalized currency, settlement date, pricing method, clean price, dirty price, accrued interest, and typed cash-flow records.

All monetary amounts and year fractions are serialized as strings. Cash-flow records are represented by `CashFlowResponse`, and the endpoint declares `PricingResponse` as its response model.

The core rounding sequence is preserved:

1. Round dirty price using the canonical currency precision registry.
2. Round accrued interest independently using the same registry.
3. Derive clean price as rounded dirty price minus rounded accrued interest.

Therefore, the response preserves the exact invariant:

`dirty_price = clean_price + accrued_interest`

## Error handling

Request/schema validation failures use the standardized `VALIDATION_ERROR` envelope. Missing registered calendars return HTTP 404 with `CALENDAR_NOT_FOUND`. Domain currency and calculation exceptions continue through the centralized Phase 5A exception handlers. Unexpected exceptions are sanitized by the existing catch-all handler.

## Validation coverage

The API test suite covers fixed-rate and zero-coupon requests, finite Decimal validation, compounding-domain boundaries, ex-coupon limits, missing calendars, instrument/coupon consistency, string serialization, and the dirty/clean/accrued invariant.

**Merge and validation status:** Phase 5B was merged in PR #25. The current main CI workflow reports 312 passed and 5 skipped, with Ruff lint/format, core strict Mypy, API strict Mypy, distribution build, wheel inspection, and clean-install import passing. The separate day-count validation workflow reports 86/86 cases passed. See [the validation status register](09_validation_status.md) for the evidence boundary and run references.
