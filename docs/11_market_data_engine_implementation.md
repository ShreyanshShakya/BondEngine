# BondForge – Phase 3 Market Data and Curves Runtime

**Scope:** Caller-supplied zero-rate and discount-factor curves, curve validation, interpolation, in-memory registry, and curve-based bond pricing.

## Implemented public API

The package exports:

- `build_curve(...)` and `validate_curve(...)`
- `CurveIdentity`, `CurveNodeInput`, `CurveNode`, `DiscountCurve`
- `CurveValidationResult`, `CurveValidationError`
- `CurveRegistry`
- `price_bond_from_curve(...)`

## Curve inputs and conventions

- Tenors support positive integer day/week/month/year forms: `1D`, `2W`, `3M`, `1Y`.
- Pillar dates are calculated from the curve valuation date; pillar times use the curve's selected day-count convention.
- Curve currency is normalized and checked through the shared currency precision registry.
- Curves retain ID, currency, valuation date, type, source, timezone-aware timestamp, day-count, compounding, and interpolation metadata.
- Rate quotes and direct discount factors are accepted as Decimal-compatible values. Rates and evaluated DFs must be finite; DFs must be strictly positive.
- Negative zero rates and increasing discount factors are allowed when the compounding domain and positivity checks pass. No monotonicity assumption is imposed.
- The valuation-date origin is implicit: `DF(0)=1`.

## Implemented curve types and interpolation

Phase 3 implements `ZERO_RATES` and `DISCOUNT_FACTORS`. Forward-rate and par-rate curve construction remain deferred.

Supported interpolation methods:

- `LINEAR_ZERO`: linear interpolation on zero rates, with the first zero rate held flat between valuation date and first market pillar.
- `LINEAR_DF`: linear interpolation on discount factors, including linear interpolation from the origin anchor to the first market node.
- `LOG_LINEAR_DF`: log-linear discount-factor interpolation, including log-linear interpolation from the origin anchor.
- `CUBIC_SPLINE`: natural cubic spline interpolation on zero rates, with a first-rate origin anchor and explicit short-end flat-zero behavior.

The `FLAT_FORWARD` method is deferred until forward-rate curve support. Queries after the last market pillar raise `ExtrapolationError`; no extrapolation or clamping is performed. Invalid evaluated DFs raise `InterpolationError`.

## Curve registry

`CurveRegistry` provides in-memory add/get/remove/list operations. Duplicate IDs are rejected and missing IDs raise `CurveNotFoundError`. Persistence, versioned storage, vendor ingestion, and audit history are not included in this milestone.

## Curve-based pricing

`price_bond_from_curve` resolves a curve ID from the registry and:

1. Rejects settlement before the curve valuation date.
2. Requires bond and curve currencies to match after normalization.
3. Reuses the yield-based pricing schedule and buyer-eligible cash flows.
4. Calculates curve times from valuation date using the curve day-count convention.
5. Discounts each cash flow using `DF_V(T) / DF_V(S)`.
6. Calculates accrued interest using the bond's day-count convention.
7. Applies the same currency rounding policy and clean/dirty accounting identity as yield-based pricing.

The returned `PricingResult` records `pricing_method="CURVE_BASED"` and the `discount_curve_id`.

## Validation

The runtime tests cover tenor parsing, input validation and error codes, zero-rate and DF curve construction, origin/short-end behavior, all implemented interpolation methods, negative-rate/increasing-DF support, no-extrapolation, registry CRUD, currency checks, settlement normalization, and flat-curve equivalence.

Validation completed in PR #21 CI: 235 base tests passed (4 optional QuantLib reference modules skipped); 285 tests passed with QuantLib 1.44. The day-count harness passed 86/86 cases (72/72 numeric cases executed). Ruff lint and formatting passed (32 files formatted), Mypy strict passed (16 source files), dependency consistency passed, and the sdist/wheel build, wheel-content verification, and clean-install import passed.

Three direct QuantLib 1.44 interpolation comparisons passed for linear-zero, linear-DF, and log-linear-DF at representative off-pillar times. Cubic-spline behavior has deterministic unit coverage; QuantLib 1.44's Python binding exposes no constructible CubicInterpolation instance or cubic ZeroCurve constructor for a direct runtime comparison. The configured day-count convention and curve compounding are passed explicitly to the available reference curves.

- Package CI: https://github.com/ShreyanshShakya/BondEngine/actions/runs/47477059108
- QuantLib/day-count validation: https://github.com/ShreyanshShakya/BondEngine/actions/runs/47477059064

## Explicit limitations

- No market-data vendor ingestion, quote bootstrapping, forward-rate curves, or par-rate curves.
- No `FLAT_FORWARD` interpolation until forward-rate curve semantics are implemented.
- No persistence, curve versioning, audit trail, or distributed registry.
- No silent extrapolation.
- Flat-curve equivalence depends on using a curve day-count convention consistent with the bond's yield-time convention; ACT/ACT ICMA remains frequency-sensitive and should be treated carefully for generic curve time axes.
- Full market-data and pricing acceptance coverage remains broader than this milestone's representative QuantLib comparisons.
