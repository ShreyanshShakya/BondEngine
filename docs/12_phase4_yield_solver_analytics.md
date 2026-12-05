# Phase 4 — Yield Solver and Risk Analytics

**Implementation branch:** `feat/phase-4-yield-solver-analytics`  
**Status:** Implemented and merged in PR #22. Current main CI passes the solver and analytics test suite; the latest main package workflow reports 312 passed and 5 skipped. The dedicated QuantLib day-count workflow is separate and does not constitute a full QuantLib analytics reference matrix.  
**Scope:** YTM solving, Macaulay/modified duration, convexity, DV01, and deterministic yield-shock repricing.

## Runtime API

The package exports:

- `solve_yield(...)` → `YieldResult`
- `calculate_analytics(...)` → `AnalyticsResult`
- `YieldResult`, `AnalyticsResult`, and `SensitivityResult`

Both public functions require the same explicit `HolidayCalendar` used by yield-based pricing. They use the pricing engine's buyer-eligible cash flows, including coupon exclusion during ex-coupon periods, and reuse the existing day-count and discount-factor functions.

## Yield solver

The solver accepts a market **dirty** price. It validates positive finite price, finite yield tolerances, iteration bounds, and any caller-supplied initial guess. Operational search intervals are:

- Periodic compounding: `[-m + 1e-10, 10]`, where `m` is 1, 2, 4, or 12.
- Continuous compounding: `[-10, 10]`.

The internal seed follows the specification's approximate coupon-bond or zero-coupon formula. Deterministic symmetric bracket expansion is capped at 20 attempts. Safeguarded Newton steps use the analytic derivative and are restricted to at most `min(20, floor(max_iter / 2))` candidate steps. Remaining iterations use SciPy's Brent-Dekker implementation on the maintained sign-changing bracket.

Terminal statuses are `CONVERGED`, `MAX_ITER`, `DOMAIN_ERROR`, and `BRACKET_FAILED`. Non-converged results retain the best finite yield estimate and residual; they are never marked converged. The solver does not claim global uniqueness for signed cash flows.

## Analytics

For the current yield and compounding convention, analytics calculate:

- Macaulay duration from PV-weighted cash-flow times.
- Modified duration using `MacD / (1 + y/m)` for periodic compounding and `MacD` for continuous compounding.
- Convexity using the specified periodic or continuous formula.
- Signed DV01 as `-ModifiedDuration × DirtyPrice × 0.0001`.
- Repriced parallel ±100 bp, steepening, and flattening scenarios.

The sensitivity scenarios apply a linearly increasing yield shift from the short end to the final cash-flow horizon. They are deterministic illustrative shocks, not key-rate or market-curve risk measures.

## Validation added

- Unit coverage for price-to-yield recovery across all supported compounding conventions.
- Negative-yield recovery, external guess validation, and bracket-failure status.
- Zero-coupon duration identity, modified duration, convexity, DV01, scenario repricing, and ex-coupon cash-flow behavior.
- Optional QuantLib 1.44 fixed-rate duration/convexity reference test.

**Validation status:** The Phase 4 runtime and unit tests are merged and included in the current main CI suite. The optional QuantLib duration/convexity reference test is among the broader reference-validation scope; do not infer that a comprehensive analytics QuantLib matrix has passed from the day-count workflow. Current main CI evidence is recorded in [the validation register](09_validation_status.md).

## Scope boundaries

- The theoretical constant-elasticity demand and revenue calculation is now implemented as an opt-in analytics extension. Runtime parameters are caller-supplied; empirical market calibration and optimal-price optimization remain deferred.
- Curve/key-rate DV01, non-parallel market-curve shocks, and full key-rate duration are not included.
- No API endpoints or batch processing are introduced in this phase. Phase 5B currently exposes yield-based pricing only; the yield and analytics API endpoints are scheduled for Phase 5D.
