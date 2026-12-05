# Phase 4 — Yield Solver and Risk Analytics

**Implementation branch:** `feat/phase-4-yield-solver-analytics`  
**Status:** Initial runtime implementation and tests committed; CI and independent QuantLib execution pending.  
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

**Validation evidence is pending.** These tests must not be counted as passed until the feature branch CI actually executes them. The QuantLib reference case may need binding-specific adjustment if the installed QuantLib Python signature differs from the expected overload.

## Scope boundaries

- Demand elasticity and revenue model remain deferred.
- Curve/key-rate DV01, non-parallel market-curve shocks, and full key-rate duration are not included.
- No API endpoints or batch processing are introduced in this phase.
