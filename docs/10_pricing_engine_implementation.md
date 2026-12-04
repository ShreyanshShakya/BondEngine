# BondForge – Phase 2D Cash-Flow and Pricing Runtime

**Scope:** Fixed-rate and zero-coupon instrument models, yield-based cash-flow valuation, accrued interest, and monetary finalization.

## Implemented runtime

- Immutable Bond model with strict instrument-specific validation, date validation, enum normalization, ISO currency registry lookup, and Decimal monetary/rate inputs.
- Fixed-rate schedule construction through the Phase 2C schedule engine.
- Zero-coupon maturity principal cash flow with business-day adjustment.
- Yield-based present-value calculation for annual, semiannual, quarterly, monthly, and continuous compounding.
- Buyer cash-flow entitlement through existing ex-coupon schedule logic. Coupon entitlement is removed in the ex-coupon period while final principal remains payable.
- Standard positive accrued interest and negative ex-coupon accrued interest.
- Independent currency rounding of dirty price and accrued interest using the canonical registry and ROUND_HALF_UP; clean price is derived as dirty minus accrued interest to preserve the reported accounting identity.
- An auditable result containing eligible cash flows and unrounded dirty-price/accrued-interest values.

## Public API

The package exports Bond, PricingResult, and price_bond. A caller constructs a validated Bond and supplies a HolidayCalendar to price_bond. Pricing requires a settlement date, annual yield, and compounding convention. Currency precision is resolved from the shared ISO registry.

## Scope boundaries

- This milestone implements yield-based pricing only.
- Curve-based discounting, curve construction/interpolation, yield-to-maturity solving, duration/convexity/DV01, sensitivity analytics, batch processing, and API endpoints remain separate milestones.
- Official US/UK/TARGET holiday datasets are not bundled. Supply an authoritative HolidayCalendar; weekend-only calendars are not sufficient for production settlement.
- MARKET_SPECIFIC ex-coupon date generation remains unsupported until a market-specific provider is supplied.
- Floating-rate, inflation-linked, callable, and puttable instruments remain out of scope.
- The engine retains Decimal at financial input/output boundaries and uses float64 for present-value discounting as specified.

## Validation requirements

Validation completed in PR #20 CI: 216 base tests passed (3 optional QuantLib reference modules skipped); 263 tests passed with QuantLib 1.44. Two direct QuantLib dirty-price comparisons passed for a regular fixed-rate ACT/ACT ICMA bond and a zero-coupon ACT/365 Fixed bond. The 86-case day-count harness also passed. Ruff lint/format, strict Mypy (12 source files), dependency consistency, distribution build, wheel inspection, and clean-install import passed. Broader pricing-parity across all conventions, stubs, ex-coupon markets, and payment calendars remains pending.
