# BondForge – System Invariants & Acceptance Criteria

**Version:** 1.2.1  
**Status:** BF-01/BF-03 QuantLib Reference Execution Pending; BF-02–BF-06 Specification Remediation Applied; BF-07 Currency Precision Registry Specified (Runtime Validation Pending); BF-08 Fail-Closed Validation Acceptance Applied (Script Execution Pending); BF-09 Algorithm Verification Contracts Specified (Test Execution Pending); BF-10 QuantLib 1.44 Reference Mapping Corrected (Execution Pending); BF-11 Regression Coverage Specified (Execution Pending)  
**Phase:** 1 – Financial Specification Hardening and Validation

---

## 1. Core Invariants

These invariants **must hold** for all valid inputs. Violation indicates a bug.

| ID | Invariant | Mathematical Statement | Tolerance |
|----|-----------|------------------------|-----------|
| INV-01 | **Determinism** | `f(x) = f(x)` for identical inputs & environment | Exact (bitwise) |
| INV-02 | **Price Consistency** | `P_dirty = P_clean + AI` | Exact after rounding sequence |
| INV-03 | **Cash-Flow Integrity** | `Σ(principal) = Face_Value` exactly once at maturity | Exact |
| INV-04 | **Schedule Integrity** | `t_1 < t_2 < ... < t_N` for all payment dates | Strict |
| INV-05 | **Zero-Coupon Correctness** | `CF_i = 0` for `i < N`; `CF_N = Face_Value` | Exact |
| INV-06 | **Yield Convergence** | A `CONVERGED` result satisfies the price-residual tolerance and the bracket-derived yield-error bound within the operational search interval | Price and bracket-width criteria in §1.2.6 of the analytics specification |
| INV-07 | **Monotonicity** | `y₁ > y₂ ⇒ P(y₁) < P(y₂)` for positive cash flows | Strict |
| INV-08 | **Batch Parity** | `batch_price(x_i) ≈ sequential_price(x_i) ∀i` | Within parity tolerances |
| INV-09 | **Parallel Parity** | `parallel_price(x) ≈ sequential_price(x)` | Within parity tolerances |
| INV-10 | **Input Isolation** | Invalid bond `x_k` doesn't affect `x_j (j≠k)` | No cross-contamination |
| INV-11 | **Ex-Coupon Exclusion** | Settlement in ex-period → next coupon excluded from eligible CFs | Exact logic |
| INV-12 | **Principal Preservation** | Principal remains eligible when final coupon is excluded | Exact |
| INV-13 | **No Pre-Settlement CFs** | No cash flow before settlement is included | Exact |
| INV-14 | **Contractual Dates Immutable** | Contractual accrual dates unchanged by business-day adjustment | Exact |
| INV-15 | **ACT/ACT ISDA Decomposition** | Year fraction equals sum of annual segments | Exact |
| INV-16 | **ACT/ACT ICMA Reference** | Every day in the half-open accrual interval is covered exactly once by a complete nominal reference period; each segment uses its own reference-period day count and coupon frequency | Exact |
| INV-17 | **Schedule Non-Overlap** | Schedule periods do not overlap | Strict |
| INV-18 | **Maturity Once** | Schedule maturity occurs exactly once | Exact |
| INV-19 | **Curve Nodes Valid** | Curve nodes are valid and ordered | Exact |
| INV-20 | **Pricing Mode Consistency** | Yield-based and curve-based pricing use consistent eligible CFs | Within parity tolerances |
| INV-21 | **Analytical Derivative** | Analytical derivative agrees with numerical differentiation | `|diff| < 1e-8` |
| INV-22 | **30E/360 ISDA Termination Exception** | D2 is adjusted for February month-end only when it is not the Termination Date; D1 and D2 day-31 rules always apply | Exact |
| INV-23 | **ACT/ACT ICMA Quasi-Period Decomposition** | Year fraction equals the sum of each half-open accrual segment divided by its full nominal reference-period days and coupon frequency | Exact |
| INV-24 | **Curve Discount-Factor Origin Normalization** | Every curve-based cash flow is discounted by `DF_V(T) / DF_V(S)`, with `V ≤ S ≤ T` and finite positive `DF_V(S)` | Exact |
| INV-25 | **Negative-Rate Curve Admissibility** | Basic validation accepts finite admissible negative rates and finite positive DFs including `DF > 1`; rate-compounding domains and evaluated-DF positivity remain mandatory; DF monotonicity is opt-in | Exact |
| INV-26 | **Yield Solver Domain and Status Integrity** | Evaluated yields remain within the supported operational interval; external guesses outside it are rejected; bracket failure, domain failure, and iteration exhaustion are never reported as convergence | Exact status and bound checks |
| INV-27 | **Currency Precision Registry Consistency** | Every monetary output is rounded using the same immutable registry snapshot; normalized currency codes resolve to an explicit minor-unit exponent; unknown codes never receive an implicit precision | Exact registry resolution and rounding checks |
| INV-28 | **Validation Result Completeness** | A validation run reports success only when every configured case is executed and passes; REF, PENDING, and NOT_SUPPORTED outcomes never count as PASS | Exact status accounting and exit-code checks |
| INV-29 | **Algorithm Verification Independence and Coverage** | Every specified algorithm has deterministic boundary fixtures, an independent test oracle, and bounded property-based coverage; an oracle never calls the algorithm under test | Exact fixture, oracle-independence, and generated-case checks |
| INV-30 | **Independent Reference Validation Integrity** | QuantLib comparisons use the pinned reference version and the exact convention mapping, including contractual reference periods and Termination Date parameters; each required reference result is numerically asserted | Exact runtime-version, mapping, fixture and expected-value checks |
| INV-31 | **Regression Coverage Persistence** | Every accepted financial defect fix has stable, unique regression cases that preserve its original failing boundary and expected outcome; regression cases execute in the applicable suite and are never silently skipped or weakened | Exact case-ID uniqueness, fixture retention, execution and expected-result checks |

---

## 2. Numerical Tolerances

### 2.1 Price Comparison

```python
PRICE_ABSOLUTE_TOLERANCE = 1e-8      # $0.00000001
PRICE_RELATIVE_TOLERANCE = 1e-10     # 0.00000001%

def prices_equal(p1: Decimal, p2: Decimal) -> bool:
    diff = abs(p1 - p2)
    return diff < PRICE_ABSOLUTE_TOLERANCE or \
           diff / max(abs(p1), abs(p2)) < PRICE_RELATIVE_TOLERANCE
```

### 2.2 Yield Solver

```python
YIELD_ABSOLUTE_TOLERANCE = 1e-10     # Yield-space absolute tolerance
YIELD_RELATIVE_TOLERANCE = 1e-12     # Yield-space relative tolerance
MAX_SOLVER_ITERATIONS = 100          # Default shared Newton + Brent + bisection budget
MAX_NEWTON_STEPS = 20
MAX_BRACKET_EXPANSIONS = 20
PERIODIC_YIELD_LOWER_EPSILON = 1e-10
MAX_YIELD_SEARCH = 10.0
CONTINUOUS_YIELD_SEARCH_LOWER = -10.0
CONTINUOUS_YIELD_SEARCH_UPPER = 10.0
```

Price residual convergence is checked separately using `PRICE_ABSOLUTE_TOLERANCE` and `PRICE_RELATIVE_TOLERANCE`; the price-residual criterion and bracket-derived yield-error bound must both pass.

### 2.3 Duration/Convexity

```python
DURATION_ABSOLUTE_TOLERANCE = 1e-8
CONVEXITY_ABSOLUTE_TOLERANCE = 1e-6
```

### 2.4 Batch/Parallel Parity Tolerances (Wider than Sequential)

```python
BATCH_PARITY_ABS_TOL = 1e-10
BATCH_PARITY_REL_TOL = 1e-12

def batch_parity_equal(p1: Decimal, p2: Decimal) -> bool:
    diff = abs(p1 - p2)
    return diff < BATCH_PARITY_ABS_TOL or \
           diff / max(abs(p1), abs(p2)) < BATCH_PARITY_REL_TOL
```

### 2.4 Determinism

- **Identical inputs + identical environment** → **bitwise identical outputs**
- Environment includes: Python version, NumPy version, OS, hardware (for float64)
- **No non-deterministic operations**: no random seeds, no thread-dependent ordering, no hash randomization effects
- Set `PYTHONHASHSEED=0` for multiprocessing reproducibility

### 2.5 Rounding Sequence for Price Consistency (INV-02)

**To maintain `P_dirty = P_clean + AI` exactly in reported values:**

```python
def finalize_prices(dirty: Decimal, clean: Decimal, ai: Decimal, currency: str) -> Tuple[Decimal, Decimal, Decimal]:
    """
    Rounding sequence that preserves accounting identity.
    
    Strategy: Round dirty_price and accrued_interest independently,
    then compute clean_price = dirty_price - accrued_interest.
    This ensures the identity holds exactly in reported values.
    """
    dirty_rounded = round_monetary(dirty, currency)      # Currency-defined decimals, HALF_UP
    ai_rounded = round_monetary(ai, currency)            # Currency-defined decimals, HALF_UP
    clean_rounded = dirty_rounded - ai_rounded           # Exact, no additional rounding
    
    return clean_rounded, dirty_rounded, ai_rounded
```

**Why this order:** Dirty price is the fundamental present value. Accrued interest is a separate calculation. Clean price is derived. Rounding the two independent quantities and deriving the third guarantees the accounting identity holds in reported values.

### 2.6 Currency Precision Registry Properties (INV-27)

```python
def test_currency_codes_are_trimmed_and_normalized():
    registry = load_default_currency_registry()
    assert registry.normalize_code(" usd ") == "USD"
    assert registry.get("usd") == registry.get("USD")


def test_registry_rounds_using_minor_units_and_half_up():
    registry = load_default_currency_registry()
    assert round_monetary(Decimal("123.456"), "USD", registry) == Decimal("123.46")
    assert round_monetary(Decimal("123.456"), "JPY", registry) == Decimal("123")
    assert round_monetary(Decimal("123.4567"), "KWD", registry) == Decimal("123.457")
    assert round_monetary(Decimal("-1.235"), "USD", registry) == Decimal("-1.24")


def test_zero_minor_units_is_not_treated_as_missing():
    registry = load_default_currency_registry()
    assert registry.get("JPY") == 0
    assert round_monetary(Decimal("123.99"), "JPY", registry) == Decimal("124")


def test_invalid_currency_code_format_is_rejected():
    registry = load_default_currency_registry()
    with pytest.raises(InvalidCurrencyError):
        registry.get("US")


def test_unknown_currency_is_rejected_without_two_decimal_fallback():
    registry = load_default_currency_registry()
    with pytest.raises(UnsupportedCurrencyError):
        registry.get("ZZZ")


def test_external_json_overlay_extends_and_overrides_iso_baseline(tmp_path):
    overlay = write_json(tmp_path / "currency-precision.json", {
        "schema_version": 1,
        "source": "test override",
        "currencies": {
            "USD": {"minor_units": 3},
            "XTS": {"minor_units": 2},
        },
    })
    registry = load_default_currency_registry(override_path=overlay)
    assert registry.get("USD") == 3       # Overlay overrides bundled value.
    assert registry.get("XTS") == 2       # Explicit custom code is registered.
    assert registry.get("JPY") == 0       # Omitted baseline entry is retained.


@pytest.mark.parametrize("invalid_entry", [
    {"minor_units": -1},
    {"minor_units": 5},
    {"minor_units": 2.0},
    {"minor_units": "2"},
    {"minor_units": True},
])
def test_invalid_currency_precision_override_fails_registry_load(tmp_path, invalid_entry):
    overlay = write_currency_override(tmp_path, {"XTS": invalid_entry})
    with pytest.raises(CurrencyPrecisionConfigError):
        load_default_currency_registry(override_path=overlay)


def test_invalid_or_unreadable_config_does_not_fall_back_to_defaults(monkeypatch):
    monkeypatch.setenv("BONDFORGE_CURRENCY_PRECISION_CONFIG", "/missing/currency.json")
    with pytest.raises(CurrencyPrecisionConfigError):
        load_default_currency_registry()


def test_registry_snapshot_is_immutable_after_startup():
    registry = load_default_currency_registry()
    with pytest.raises(TypeError):
        registry.entries["USD"] = {"minor_units": 3}
```

The default test fixture assumes the pinned bundled ISO snapshot includes USD (2), JPY (0), and KWD (3). Configuration is loaded once at startup; request processing never silently changes registry precedence or precision.

---

## 3. Edge Cases & Required Behaviors

### 3.1 Date Edge Cases

| Case | Expected Behavior |
|------|-------------------|
| Settlement = Issue Date | Full first coupon period accrues |
| Settlement = Maturity Date | Price = Face Value (clean), AI = 0 |
| Settlement = Coupon Date (non-ex) | AI = 0, buyer gets coupon |
| Settlement in Ex-Coupon Period | AI negative, seller keeps coupon |
| Leap Day (Feb 29) | ACT counts 29; 30/360 treats as 30 |
| Month-End Roll | `end_of_month_rule` respected |

### 3.2 Financial Edge Cases

| Case | Expected Behavior |
|------|-------------------|
| Zero Coupon Rate (Fixed-Rate) | Validation error |
| Negative Yield | Supported if `y > -m` |
| Yield = 0 | Price = sum of undiscounted cash flows |
| Very High Yield (e.g., 100%) | Price → 0, no overflow |
| Very Long Maturity (100y) | No precision loss in schedule |
| Short Maturity (< 1 period) | Stub handling applies |

### 3.3 Convention Edge Cases

| Case | Expected Behavior |
|------|-------------------|
| ACT/ACT ICMA non-zero accrual without reference periods | Validation error |
| ACT/ACT ICMA equal accrual dates | Year fraction = 0 |
| ACT/ACT ICMA regular coupon period | Year fraction = 1 / coupon frequency |
| ACT/ACT ICMA short/long first or final stub | Split across complete nominal periods; each period uses its own day-count denominator |
| ACT/ACT ICMA reference periods overlap, are out of order, or leave a gap | Validation error |
| ACT/ACT ICMA endpoint counting | Use half-open intervals and date differences; never add 1 to either day count |
| 30/360 US Feb 28 → Feb 28 (non-leap) | 30 days |
| 30/360 US Feb 29 (leap) | Treated as 30 |
| Modified Following crosses month-end | Rolls to preceding business day |
| Calendar with no holidays | Weekends only |
| Unknown convention code | Validation error |
| 30E/360 ISDA: D1 is February month-end or day 31 | D1 adjusted to 30; no termination exception |
| 30E/360 ISDA: D2 is day 31 | D2 adjusted to 30, including on the Termination Date |
| 30E/360 ISDA: D2 is February month-end, not Termination Date | D2 adjusted to 30 |
| 30E/360 ISDA: D2 is February month-end and is Termination Date | D2 remains 28 or 29; this exception applies only to D2 |

### 3.4 Solver Edge Cases

| Case | Expected Behavior |
|------|-------------------|
| Derivative ≈ 0 (`|f'(y)| < 1e-14`) or unsafe Newton candidate | Switch to Brent-Dekker using the current bracket |
| Brent interpolation proposal is non-finite or outside the open bracket | Use bisection midpoint for that iteration |
| No sign-changing bracket inside operational bounds after 20 expansions | BRACKET_FAILED; converged = false |
| Caller-supplied initial guess outside operational bounds | Reject with INVALID_YIELD; do not clamp |
| Internally generated initial guess outside operational bounds | Bound to nearest operational endpoint; non-finite estimate falls back to 0.0 |
| Market dirty price is non-positive or non-finite | Request validation error |
| Settlement date is on or after maturity | Request validation error; YTM is undefined with no remaining time |
| Non-finite pricing-function evaluation at any evaluated in-domain yield | DOMAIN_ERROR; a non-finite Newton derivative alone activates Brent-Dekker |
| Max solver iterations reached | Return best finite estimate and residual with MAX_ITER; converged = false |
| Convergence | Price residual and bracket half-width criteria must both pass |

---

## 4. Property-Based Testing Invariants

These should be verified with **Hypothesis** property tests.

### 4.1 Price Properties

```python
@given(bond_strategy, yield_strategy, settlement_strategy)
def test_price_monotonicity(bond, y1, y2, settlement):
    assume(y1 > y2)
    p1 = price(bond, settlement, y1)
    p2 = price(bond, settlement, y2)
    assert p1 < p2  # For positive cash flows

@given(bond_strategy, yield_strategy, settlement_strategy)
def test_dirty_clean_ai_identity(bond, yield_rate, settlement):
    result = price(bond, settlement, yield_rate)
    # After rounding sequence, identity holds exactly
    assert result.dirty_price == result.clean_price + result.accrued_interest

@given(bond_strategy, yield_strategy, settlement_strategy)
def test_zero_coupon_no_intermediate_cfs(bond, yield_rate, settlement):
    assume(bond.instrument_type == ZERO_COUPON)
    result = price(bond, settlement, yield_rate)
    for cf in result.cash_flows[:-1]:
        assert cf.coupon_amount == "0.00"
        assert cf.principal_amount == "0.00"
```

### 4.2 Schedule Properties

```python
@given(bond_strategy)
def test_schedule_strictly_ascending(bond):
    schedule = generate_schedule(bond)
    dates = [p.adjusted_payment_date for p in schedule.adjusted_periods]
    assert all(dates[i] < dates[i+1] for i in range(len(dates)-1))

@given(bond_strategy)
def test_maturity_is_final_payment(bond):
    schedule = generate_schedule(bond)
    final_adjusted = schedule.adjusted_periods[-1].adjusted_payment_date
    expected = adjust(bond.maturity_date, bond.business_day_convention, bond.calendar)
    assert final_adjusted == expected

@given(bond_strategy)
def test_no_duplicate_payment_dates(bond):
    schedule = generate_schedule(bond)
    payment_dates = [p.unadjusted_payment_date for p in schedule.contractual_periods]
    assert len(payment_dates) == len(set(payment_dates))

@given(bond_strategy)
def test_contractual_dates_immutable(bond):
    """Contractual accrual dates must not be modified by business-day adjustment."""
    schedule = generate_schedule(bond)
    for cp, ap in zip(schedule.contractual_periods, schedule.adjusted_periods):
        assert cp.accrual_start_date == ap.contractual_period.accrual_start_date
        assert cp.accrual_end_date == ap.contractual_period.accrual_end_date
        assert cp.unadjusted_payment_date == ap.contractual_period.unadjusted_payment_date
```

### 4.3 Ex-Coupon Properties

```python
@given(bond_strategy, settlement_strategy)
def test_ex_coupon_negative_ai(bond, settlement):
    assume(bond.ex_coupon_days > 0)
    schedule = generate_schedule(bond)
    for period in schedule.adjusted_periods:
        if period.ex_coupon_date and settlement >= period.ex_coupon_date:
            ai = calculate_ai(bond, settlement, period)
            assert ai < 0  # Negative AI during ex-coupon period

@given(bond_strategy, settlement_strategy)
def test_ex_coupon_excludes_coupon_not_principal(bond, settlement):
    assume(bond.ex_coupon_days > 0)
    eligible_cfs = bond.get_cashflows_for_settlement(settlement)
    schedule = generate_schedule(bond)
    for period in schedule.adjusted_periods:
        if period.ex_coupon_date and settlement >= period.ex_coupon_date:
            # This period's coupon should NOT be in eligible cash flows
            cf = next(cf for cf in eligible_cfs if cf.period == period.period_index)
            assert cf.coupon_amount == "0.00"
            # But principal at maturity should still be present
            if period.is_final:
                assert cf.principal_amount > 0
```

### 4.4 ACT/ACT ISDA Decomposition Property

The oracle below enumerates each calendar day in the half-open interval `[d1, d2)` and groups those days by calendar year. It deliberately does not reproduce the production algorithm's year-boundary segmentation, so an endpoint error in that algorithm is less likely to be duplicated by the test.

```python
@given(date_pair_strategy)
def test_act_act_isda_against_day_enumeration_oracle(d1, d2):
    assume(d1 <= d2)
    assume((d2 - d1).days <= 3660)  # Bound enumeration to ten years.

    yf = year_fraction_act_act_isda(d1, d2)

    days_by_year = {}
    for ordinal in range(d1.toordinal(), d2.toordinal()):
        calendar_day = date.fromordinal(ordinal)
        days_by_year[calendar_day.year] = days_by_year.get(calendar_day.year, 0) + 1

    oracle_yf = 0.0
    for year, actual_days in days_by_year.items():
        denominator = 366 if is_leap_year(year) else 365
        oracle_yf += actual_days / denominator

    assert abs(yf - oracle_yf) < 1e-12
```

### 4.5 ACT/ACT ICMA Quasi-Period Property

The test oracle enumerates each calendar date in `[accrual_start, accrual_end)`, maps it to exactly one nominal reference period, and counts dates by reference period. It does not use the production segment-intersection calculation.

```python
@given(icma_accrual_strategy)
def test_act_act_icma_against_daywise_reference_oracle(
    accrual_start, accrual_end, reference_periods, frequency
):
    assume(accrual_start <= accrual_end)
    assume(frequency in {1, 2, 4, 12})

    actual = year_fraction_act_act_icma(
        accrual_start, accrual_end, reference_periods, frequency
    )

    day_counts = {idx: 0 for idx in range(len(reference_periods))}
    for ordinal in range(accrual_start.toordinal(), accrual_end.toordinal()):
        day = date.fromordinal(ordinal)
        matches = [
            idx for idx, (ref_start, ref_end) in enumerate(reference_periods)
            if ref_start <= day < ref_end
        ]
        assert len(matches) == 1
        day_counts[matches[0]] += 1

    oracle = sum(
        count / ((ref_end - ref_start).days * frequency)
        for idx, (ref_start, ref_end) in enumerate(reference_periods)
        for count in [day_counts[idx]]
    )
    assert abs(actual - oracle) < 1e-12

```

`icma_accrual_strategy` must generate regular periods and short/long first and final stubs, including leap-year February and end-of-month schedules. Separate negative tests must reject reversed dates, unsupported frequencies, empty reference lists for non-zero accrual, overlapping periods, and incomplete coverage.

### 4.5 Solver Properties

```python
@given(bond_strategy, yield_strategy, settlement_strategy)
def test_solver_recovery(bond, true_yield, settlement):
    assume(bond_has_positive_cashflows(bond))
    price = calculate_price(bond, settlement, true_yield)
    result = solve_yield(bond, settlement, price.dirty_price)
    assert result.converged
    yield_tol = YIELD_ABSOLUTE_TOLERANCE + YIELD_RELATIVE_TOLERANCE * abs(true_yield)
    price_tol = max(
        PRICE_ABSOLUTE_TOLERANCE,
        PRICE_RELATIVE_TOLERANCE * abs(price.dirty_price),
    )
    assert abs(result.yield_rate - true_yield) <= yield_tol
    assert result.final_residual <= price_tol
    assert result.iterations <= MAX_SOLVER_ITERATIONS

@given(bond_strategy, yield_strategy, settlement_strategy)
def test_newton_raphson_derivative_correct(bond, yield_rate, settlement):
    """Verify f'(y) = -ModD * P for periodic, -MacD * P for continuous"""
    p, macd, modd = price_and_duration(bond, settlement, yield_rate)
    f_prime_numerical = numerical_derivative(lambda y: price(bond, settlement, y), yield_rate)
    
    if compounding == CONTINUOUS:
        f_prime_analytical = -macd * p
    else:
        f_prime_analytical = -modd * p
    
    assert abs(f_prime_numerical - f_prime_analytical) < 1e-8
```

#### Yield Solver Contract Properties

```python
def test_bracket_search_is_deterministic_for_positive_zero_and_negative_seeds():
    for seed in (-0.25, 0.0, 0.08):
        first = find_bracket(seed, lower_bound, upper_bound, objective)
        second = find_bracket(seed, lower_bound, upper_bound, objective)
        assert first == second
        if not isinstance(first, ExactRoot):
            assert lower_bound <= first[0] < first[1] <= upper_bound
            assert has_opposite_signs(objective(first[0]), objective(first[1]))


def test_external_initial_guess_outside_search_bounds_is_rejected():
    with pytest.raises(ValidationError):
        YieldSolverRequest(..., initial_guess=str(upper_bound + 0.01))


def test_internal_estimate_is_bounded_but_external_guess_is_not_clamped():
    seed = generated_approximate_yield(...)
    bounded = bound_internal_seed(seed, lower_bound, upper_bound)
    assert lower_bound <= bounded <= upper_bound


def test_bracket_expansion_limit_and_failure_status():
    result = solve_yield(..., max_iter=100)
    assert result.status in {CONVERGED, BRACKET_FAILED, DOMAIN_ERROR, MAX_ITER}
    assert result.iterations <= 100
    if result.status != CONVERGED:
        assert not result.converged


def test_solver_iteration_budget_is_shared_across_methods():
    result = solve_yield(..., max_iter=100)
    assert result.iterations <= 100  # Newton + Brent-Dekker + bisection combined


def test_max_iteration_returns_best_estimate_without_claiming_convergence():
    result = solve_yield(..., max_iter=10)
    if result.status == MAX_ITER:
        assert result.converged is False
        assert math.isfinite(result.yield_rate)
        assert math.isfinite(result.final_residual)
```

These tests cover the deterministic bracket schedule, external versus internal starting-estimate handling, bounded iteration accounting, and truthful terminal statuses. A non-converged best estimate is diagnostic only and must not be consumed as a solved YTM.

### 4.5 Batch/Parallel Properties

```python
@given(list_of_bonds_strategy, yield_strategy, settlement_strategy)
def test_batch_sequential_parity(bonds, yield_rate, settlement):
    batch_results = price_batch(bonds, settlement, yield_rate)
    seq_results = [price(b, settlement, yield_rate) for b in bonds]
    for b, s in zip(batch_results, seq_results):
        assert batch_parity_equal(b.clean_price, s.clean_price)
        assert batch_parity_equal(b.dirty_price, s.dirty_price)

@given(bond_strategy, yield_strategy, settlement_strategy)
def test_parallel_sequential_parity(bond, yield_rate, settlement):
    parallel_result = price_parallel(bond, settlement, yield_rate)
    seq_result = price(bond, settlement, yield_rate)
    assert batch_parity_equal(parallel_result.clean_price, seq_result.clean_price)
```

### 4.6 Curve Discount-Factor Origin Normalization

The following tests make the curve valuation-date origin explicit and exercise the non-zero settlement denominator.

```python
def test_curve_relative_discount_factor_examples():
    # Discount-factor curve anchored at valuation date V.
    df_v = {0.0: 1.00, 1.0: 0.96, 2.0: 0.90}

    def df_from_settlement(t_s, t_t):
        assert t_s >= 0.0
        assert t_t >= t_s
        denominator = df_v[t_s]
        assert math.isfinite(denominator) and denominator > 0.0
        return df_v[t_t] / denominator

    # Settlement one year after V, payment two years after V.
    assert abs(df_from_settlement(1.0, 2.0) - 0.9375) < 1e-12
    # Settlement at V: DF_V(V) is the implicit 1.0 origin anchor.
    assert abs(df_from_settlement(0.0, 1.0) - 0.96) < 1e-12
    # Payment date equal to settlement date.
    assert abs(df_from_settlement(1.0, 1.0) - 1.0) < 1e-12


def test_curve_pricing_rejects_pre_valuation_settlement(bond, curve, settlement):
    assume(settlement < curve.valuation_date)
    with pytest.raises(ValueError, match="before curve valuation date"):
        price_curve(bond, settlement, curve)


@given(bond_strategy, flat_curve_strategy, settlement_strategy)
def test_curve_based_equals_yield_based_flat(bond, flat_yield, settlement):
    """Flat curve equivalence must include settlement after curve valuation date."""
    curve = build_flat_curve(
        flat_yield,
        valuation_date=settlement - timedelta(days=30),
        day_count=bond.day_count,
        compounding=bond.compounding,
    )
    assume(settlement >= curve.valuation_date)

    curve_result = price_curve(bond, settlement, curve)
    yield_result = price_yield(bond, settlement, flat_yield)

    assert prices_equal(curve_result.clean_price, yield_result.clean_price)
    assert prices_equal(curve_result.dirty_price, yield_result.dirty_price)
    assert prices_equal(curve_result.accrued_interest, yield_result.accrued_interest)
```

### 4.7 Negative-Rate Curve Admissibility

These specification tests separate basic numerical validity from optional curve-shape policy.

```python
def test_negative_continuous_zero_rate_can_generate_df_above_one():
    # Continuous zero rate of -1% over one year.
    df_1y = math.exp(-(-0.01) * 1.0)
    assert math.isfinite(df_1y)
    assert df_1y > 1.0


def periodic_rate_is_admissible(rate, m):
    return math.isfinite(rate) and rate > -m


def test_periodic_negative_rate_obeys_compounding_domain():
    m = 2
    assert periodic_rate_is_admissible(-0.005, m)
    assert not periodic_rate_is_admissible(-m, m)
    assert not periodic_rate_is_admissible(-2.01, m)


def test_linear_df_interpolation_preserves_positive_endpoints():
    endpoint_pairs = [
        (0.98, 1.02),            # interval crosses DF = 1
        (1.010050167, 1.02020134),  # both endpoints reflect negative rates
        (0.50, 0.90),
    ]
    for df_i, df_j in endpoint_pairs:
        assert math.isfinite(df_i) and df_i > 0.0
        assert math.isfinite(df_j) and df_j > 0.0
        for weight in (0.0, 0.25, 0.5, 0.75, 1.0):
            df_t = (1.0 - weight) * df_i + weight * df_j
            assert math.isfinite(df_t)
            assert df_t > 0.0


def test_increasing_discount_factors_pass_basic_validation():
    # DFs above one and increasing across pillars are valid when negative
    # rates/forwards are allowed and all other basic checks pass.
    curve = make_discount_factor_curve([(1.0, 1.01), (2.0, 1.02)])
    basic_result = validate_curve(curve)
    assert basic_result.valid


def test_non_increasing_df_rule_is_opt_in():
    curve = make_discount_factor_curve([(1.0, 1.01), (2.0, 1.02)])
    # The separate shape-policy diagnostic fails for this increasing-DF pair.
    policy_result = check_curve_shape(
        curve,
        policy="NON_NEGATIVE_INTERVAL_FORWARDS",
    )
    assert not policy_result.passed
```

The linear-DF property is restricted to interpolation inside a bracketed pillar interval. It does not authorize extrapolation. The periodic-rate boundary tests enforce the strict inequality `rate > -m`; the same compounding-domain and finite-positive-DF checks apply to every evaluated curve value.


### 4.8 Algorithm-Level Verification Matrix

The tests in this section are specification-level acceptance contracts for algorithms described in documents 02–08. They supplement the individual invariants and acceptance tables; they do not replace QuantLib reference validation in §5.

Each algorithm family must have (1) deterministic named fixtures, (2) an independent oracle or hand-computed expected result, and (3) bounded property-based tests. A test that calls the production algorithm to calculate its own expected value is not an independent correctness test.

| ID | Algorithm under test | Normative source | Required deterministic fixtures | Independent oracle / required assertions |
|----|----------------------|------------------|----------------------------------|------------------------------------------|
| ALG-01 | Month arithmetic, backward/forward schedule generation, EOM propagation and stub assembly | `03_schedule_specification.md` §§2–6 | Regular backward and forward schedules; EOM true/false; February 28/29; annual, semiannual, quarterly and monthly frequencies; short/long first and final stubs; both explicit coupon dates; single-period maturity; conflicting/duplicate coupon dates | Test-only month-index arithmetic with target-month day clamping; compare the complete ordered contractual date sequence, period count, stub flags, unique payment dates, issue/maturity endpoints and ICMA nominal reference-period coverage. |
| ALG-02 | Calendar business-day predicate and Following, Modified Following, Preceding adjustment | `02_financial_conventions.md` §§3–4; `03_schedule_specification.md` §8 | Weekend-only calendar; weekday holiday; Following staying in the month; Following crossing month-end; month-end holiday and consecutive non-business days | Independent membership check over explicit weekend/holiday sets and a day-by-day search oracle. Verify adjusted date, month-crossing rule and preservation of contractual dates. |
| ALG-03 | Ex-coupon date construction, entitlement, cash-flow filtering and negative accrued interest | `03_schedule_specification.md` §7; `04_pricing_mathematics.md` §§4–5 | Settlement one day before, on and one day after ex-coupon date; settlement on, before and after payment; calendar-day and business-day conventions; final coupon ex-period | Independently enumerate payment dates and entitlement predicates. Coupon eligibility changes at the ex-date boundary; principal remains eligible; paid cash flows are excluded; negative AI uses settlement date (not ex-date) in its numerator. |
| ALG-04 | Coupon amount, yield discount factor, dirty-price aggregation, accrued interest and reported-price rounding | `04_pricing_mathematics.md` §§1–7 | Zero-coupon single cash flow; one-coupon maturity cash flow; multi-coupon bond; zero and negative yield; periodic and continuous compounding; positive and negative AI; currency exponents 0, 2 and 3 | Hand-calculated cash-flow PVs and independently evaluated compounding formulas. Verify dirty price, AI, clean price and the round-dirty/round-AI/derive-clean sequence separately. |
| ALG-05 | Curve construction, short-end treatment, interpolation and settlement-origin normalization | `08_market_data_specification.md` §§2–4 and 6 | Implicit origin; first pillar; between-node midpoint; short-end query; DF above one; increasing positive DFs; settlement at valuation date; settlement after valuation; payment on settlement; query beyond maximum pillar | Independent implementations of each specified interpolation formula and the explicit ratio `DF_V(T)/DF_V(S)`. Verify node reproduction, midpoint values, finite positive outputs, boundary behavior and rejection of extrapolation. |
| ALG-06 | Yield initial estimate, deterministic bracketing, safeguarded Newton, Brent-Dekker/bisection fallback and terminal statuses | `05_analytics_specification.md` §1 | Positive, zero and negative roots; periodic and continuous compounding; exact endpoint root; no-root interval; external guess outside bounds; unsafe Newton proposal; non-finite objective; iteration exhaustion | Generate market prices from literal cash-flow vectors and an independent pricing formula. Use a test-only monotone bisection solver as the root oracle for positive cash flows; assert returned status, yield tolerance, price residual, bracket width and shared iteration budget. |
| ALG-07 | Macaulay/modified duration, DV01, convexity and finite-difference sensitivity | `05_analytics_specification.md` §§2–3 and 6 | Zero-coupon maturity identity; regular coupon bond; negative yield; periodic and continuous compounding; small positive and negative yield shocks | Independently calculate cash-flow PV weights and duration/convexity formulae; compare first and second numerical price derivatives using centered finite differences with a documented step size and tolerance. |
| ALG-08 | End-to-end composition of schedule, cash-flow entitlement, pricing, analytics and curve pricing | `03_schedule_specification.md`; `04_pricing_mathematics.md`; `05_analytics_specification.md`; `08_market_data_specification.md` | Regular and stub schedules; non-zero settlement-to-valuation offset; ex-coupon settlement; flat curve; payment on settlement; final principal with excluded coupon | Compare independently assembled eligible cash flows and prices across yield-based and curve-based paths. Assert identical entitlement, settlement basis, accrued interest and currency rounding; check curve/yield parity before and after common output rounding. |

#### Required named date and arithmetic fixtures

The following fixtures are mandatory. Dates are unadjusted contractual dates unless a business-day adjustment is explicitly identified.

| Fixture | Inputs | Expected result |
|---------|--------|-----------------|
| Backward semiannual, EOM enabled | Issue `2024-02-29`, maturity `2026-02-28`, frequency 2, `end_of_month_rule=True` | Unadjusted coupon/payment dates in ascending order: `2024-08-31, 2025-02-28, 2025-08-31, 2026-02-28`; first accrual start remains `2024-02-29`. |
| Backward semiannual, EOM disabled | Same dates and frequency, `end_of_month_rule=False` | Unadjusted coupon/payment dates: `2024-08-28, 2025-02-28, 2025-08-28, 2026-02-28`; first accrual start remains `2024-02-29`. |
| Forward with explicit first coupon | Issue `2025-01-15`, first coupon `2025-04-15`, maturity `2026-02-15`, frequency 2 | Unadjusted coupon/payment dates: `2025-04-15, 2025-10-15, 2026-02-15`. |
| Modified Following crosses month-end | Weekend Saturday/Sunday; `2025-05-31` is Saturday; May 30 and June 2 are business days | Following = `2025-06-02`; Modified Following = `2025-05-30`; Preceding = `2025-05-30`. |
| Modified Following remains in month | Weekend Saturday/Sunday; `2025-06-01` is Sunday; `2025-06-02` is a business day | Following = `2025-06-02`; Modified Following = `2025-06-02`; Preceding = `2025-05-30`. |
| Calendar-day ex-coupon boundary | Adjusted payment `2025-06-30`, `ex_coupon_days=5` | Ex-coupon date = `2025-06-25`; settlement `2025-06-24` retains coupon; settlement `2025-06-25` excludes coupon. |

#### Required hand-calculated pricing fixture

Use annual compounding, annual cash-flow times measured from settlement, no accrued interest, and positive eligible cash flows:

- Cash flows: `(t=1, amount=50)` and `(t=2, amount=1050)`.
- Yield: `y=0.05`.
- Expected dirty price before currency rounding: `50 / 1.05 + 1050 / (1.05 ** 2) = 1000`.
- Expected accrued interest: `0`.
- Expected clean price: `1000`.

A separate zero-coupon fixture uses one cash flow of `100` at `t=2`, annual yield `5%`, and expected dirty price `100 / (1.05 ** 2)`. These expected values are fixed inputs to the test; do not obtain them by calling the BondForge pricing path.

#### Curve interpolation fixture

Use a discount-factor curve with implicit origin `(t=0, DF=1.00)` and market nodes `(t=1, DF=0.96)`, `(t=2, DF=0.90)`.

- At `t=0`, every supported method returns exactly `1.0`.
- At both market pillars, every applicable method reproduces the supplied node value within the curve tolerance.
- At `t=1.5`, `LINEAR_DF` returns `0.93`; `LOG_LINEAR_DF` returns `sqrt(0.96 × 0.90)`.
- At `t=0.5`, the `LINEAR_DF` short-end rule returns `0.98`; the `LOG_LINEAR_DF` short-end rule returns `sqrt(0.96)`.
- A query above `t=2` raises the specified extrapolation error. No interpolation output may be clamped into the permitted range.
- `LINEAR_ZERO`, `CUBIC_SPLINE` and `FLAT_FORWARD` tests must use separately calculated values from their specified formulae and assert finite, strictly positive DFs.

**Spline testability limitation:** document 08 states that `CUBIC_SPLINE` is C² continuous but does not state spline boundary conditions or knot-derivative construction. Until those choices are specified, acceptance may assert C² continuity, finite/positive in-domain DFs and compounding-domain compliance, but must not claim exact QuantLib or exact interior numeric parity for the spline algorithm. Record the unresolved boundary-condition choice as a specification gap rather than choosing one implicitly in a test.

### 4.9 Property-Based Data Generation and Independent Oracle Rules

All property-based strategy names used in this document (including `bond_strategy`, `date_pair_strategy`, `yield_strategy`, `settlement_strategy`, `calendar_strategy`, `icma_accrual_strategy`, `curve_strategy`, `flat_curve_strategy` and `list_of_bonds_strategy`) are normative test-fixture contracts. Test implementations must make their generated domains explicit as follows:

| Strategy | Required generated domain and constraints |
|----------|--------------------------------------------|
| `calendar_strategy` | Weekend-day set is explicit and not all seven days; holiday set contains only valid dates in the test date range; include empty-holiday, single weekday-holiday and consecutive-holiday calendars. |
| `curve_strategy` | Curve valuation date lies in the date-test range; at least two positive, strictly increasing pillar times; node values satisfy the curve type and compounding domain; include DF curves with values both below and above one and negative-rate cases. |
| `date_pair_strategy` | Two ordered dates in `[2000-01-01, 2040-12-31]`; include equal and non-equal pairs. Day-count enumeration cases are limited to intervals of at most 3,660 days. |
| `bond_strategy` | Issue date in the date-test range; maturity after issue and no more than 30 years later; face value in `[1, 1,000,000]` at the configured currency minor-unit precision; fixed coupon rate in `[0.0001, 0.25]` and zero rate only for zero-coupon instruments; frequency in `{1, 2, 4, 12}`; include `BACKWARD` and `FORWARD`, both EOM settings, and valid first/last coupon-date combinations. |
| `settlement_strategy` | Settlement in the closed interval from issue date through the day before maturity; include explicit coupon-date, ex-coupon-date and payment-date boundary fixtures. |
| `yield_strategy` | Generated periodic yields lie in `[-0.5 × m, 2.0]` and therefore inside the operational domain for every supported `m`; include negative, zero and positive values. Continuous yields lie in `[-2.0, 2.0]`. Separate fixed fixtures cover the exact operational lower/upper boundaries, just-outside values and numerically sensitive proximity to `-m`. |
| `icma_accrual_strategy` | Ordered, contiguous, non-overlapping complete nominal reference periods; accrual endpoints contained in their union; frequencies in `{1, 2, 4, 12}`; regular periods and short/long first and final stubs with February and end-of-month cases. Generate invalid reference lists separately for rejection properties. |
| `flat_curve_strategy` | At least two positive, strictly increasing node times no greater than 30 years; one flat finite zero rate within the selected compounding domain; generated DFs are finite and strictly positive; include negative-rate cases with DFs greater than one. |
| `list_of_bonds_strategy` | Lists of 1–25 valid bonds, including repeated and distinct instruments; each element is independently valid so batch parity and input-isolation properties can be evaluated. |

Use Hypothesis with a reproducible profile equivalent to `@settings(max_examples=500, derandomize=True, deadline=None)` for algorithm property tests. The exact number may be raised for broader date or curve domains, but must not be silently reduced below 500 for this baseline profile. Retain each failing generated example as a named deterministic regression fixture after triage.

**Oracle independence requirements:**

1. The expected side of a test must not call the production function or an alias/wrapper around it. In particular, do not call `generate_schedule`, `adjust_business_day`, `year_fraction_*`, `get_eligible_cashflows`, `price`, `discount_factor`, `solve_yield` or `calculate_analytics` to construct the expected value for that same operation.
2. Month arithmetic oracles use independent year/month index arithmetic and explicit target-month day clamping; they do not call production `add_months` or `subtract_months` helpers.
3. Calendar oracles search dates from explicit weekend and holiday sets, rather than calling the production calendar's `is_business_day` or adjustment method.
4. Pricing and curve expected values are assembled from fixed cash-flow vectors and direct mathematical formulae. Solver test prices must not be generated by calling the same BondForge price implementation being tested.
5. Day-count oracles retain the independent day-enumeration/reference-period approaches already specified in §§4.4–4.5. QuantLib output is a separate reference result, not a substitute for a BondForge formula oracle.
6. A parity test may compare two production execution paths, but it cannot be the only correctness test for either path. At least one independent expected-value or invariant test is also required for each path.

### 4.10 Algorithm-Test Result and Evidence Requirements

For each `ALG-01` through `ALG-08`, the test report must record: algorithm ID and specification revision; deterministic fixture IDs; property-test example count/profile; oracle source or derivation; numeric tolerance or exact-comparison rule; pass/fail counts; skipped or unsupported cases; and retained regression cases.

- Date sequences, status codes, error codes and eligibility decisions require exact equality unless the relevant specification explicitly defines a tolerance.
- Monetary and floating-point comparisons use the tolerance defined by the relevant specification section; test authors must not introduce a wider local tolerance to make a failure pass.
- An unexecuted, skipped or unsupported test is not a pass. Its status must be reported distinctly and must block a claim that the algorithm family is fully validated.
- A deterministic fixture passing does not establish property coverage; property tests passing do not replace the named boundary fixtures.
- QuantLib results remain separately classified under §5 and under the BF-08 exit-status contract in §5.5.

---

### 4.11 Regression Coverage and Defect-Fix Retention

Regression coverage is cumulative. A correction is not considered protected merely because its original targeted check passed once. The defect that motivated each BF-01 through BF-10 remediation must remain represented by a stable test case with an independently reviewable expected result.

#### BF-01 through BF-10 regression matrix

| Regression group | Defect class preserved | Required regression cases and assertions | Stable case-ID namespace |
|------------------|-------------------------|------------------------------------------|-------------------------|
| BF-01 | ACT/ACT ISDA half-open year-boundary decomposition | Leap and non-leap year; single-day interval on each side of a year boundary; Dec 31 → Jan 1; multi-year interval; same-date zero; reversed-date rejection; compare against independent day enumeration and pinned QuantLib ISDA results | `BF01-ACTACTISDA-FORMULA-nnn`; `BF01-ACTACTISDA-INVALID-nnn`; `BF10-ACTACTISDA-QL-nnn` |
| BF-02 | 30E/360 ISDA D1/D2 and Termination Date rules | D1 February month-end and day 31; D2 day 31 both final and non-final; D2 February month-end final and non-final in leap/non-leap years; same-date interval; formula-oracle expected day counts | `BF02-30E360ISDA-FORMULA-nnn` |
| BF-03 | ACT/ACT ICMA complete nominal periods and half-open stub decomposition | Regular period; short/long first and final stubs; leap/EOM; multiple nominal reference periods; zero-length accrual; reject reversed dates, unsupported frequency, missing/gapped/overlapping/out-of-order/zero-length references; compare against independent daywise reference-period oracle | `BF03-ACTACTICMA-FORMULA-nnn`; `BF03-ICMA-INVALID-nnn`; `BF10-ACTACTICMA-QL-nnn` |
| BF-04 | Curve valuation-origin mismatch | `DF_S(T)=DF_V(T)/DF_V(S)`; settlement at valuation date; settlement after valuation date; payment on settlement date; reject settlement before valuation; reject non-finite or non-positive denominator; ensure absolute `DF_V(T)` is not used directly for later settlement | `BF04-CURVE-ORIGIN-nnn` |
| BF-05 | Negative-rate curve rejection and invalid DF assumptions | Accept finite negative continuous and periodic rates within their domains; accept finite positive `DF>1` and increasing DFs; reject periodic rate `≤ -m`, non-finite rates, and non-positive/non-finite supplied or evaluated DFs; test optional monotonicity policy separately | `BF05-NEG-RATE-nnn` |
| BF-06 | Yield solver domain, bracket and terminal-status contract | Positive/zero/negative roots; external guess outside bounds; deterministic symmetric bracket; no bracket; unsafe Newton step; non-finite objective; Brent/bisection fallback; shared iteration budget; price and yield tolerances both required; `MAX_ITER`, `DOMAIN_ERROR`, `BRACKET_FAILED` never converged | `BF06-YIELD-SOLVER-nnn` |
| BF-07 | Currency precision registry fallback and rounding defects | Lowercase/whitespace normalization; USD/JPY/KWD precision; zero minor-unit is valid; unknown and malformed codes reject; overlay merge/override; invalid overlay fails startup without fallback; immutable startup snapshot; `ROUND_HALF_UP` behavior | `BF07-CURRENCY-nnn` |
| BF-08 | Validation acceptance false success | All-executed pass returns success; each of `REF`, `PENDING`, `NOT_SUPPORTED` blocks exit 0; mismatch or execution failure returns failure; failure takes precedence over incomplete states; malformed status/expected value and empty matrix fail | `BF08-STATUS-nnn` |
| BF-09 | Correlated tests, missing boundaries and non-reproducible generated cases | Each algorithm family ALG-01–ALG-08 has fixed boundary fixtures plus an independent oracle; generated domains are bounded and reproducible; failing generated examples are promoted to retained deterministic fixtures; a parity test cannot be the sole correctness oracle | `BF09-ALGORITHM-nnn` |
| BF-10 | QuantLib mapping and reference-result integrity | Pin QuantLib 1.44; exact ACT/ACT ISDA/ICMA mappings; pass complete ICMA reference periods; use `Thirty360.ISDA` with contractual Termination Date; never substitute Italian; every reference case has finite expected value and tolerance; version mismatch fails | `BF10-*-QL-nnn` |

The namespaces above are stable identifiers, not an assertion that every listed test has already been implemented or executed. The current day-count validator includes numeric formula/reference fixtures for BF-01, BF-02, BF-03 and BF-10, plus BF-01 and BF-03 invalid-input cases and BF-08 status-contract cases. Curve-origin, negative-rate curve, yield-solver, currency-registry and algorithm-oracle regressions remain specified acceptance requirements until their corresponding runtime modules and test suites exist.

#### Regression case identity and record contract

Every automated regression case must have a unique, stable `case_id` matching:

```text
^[A-Z0-9]+(?:-[A-Z0-9]+)*-[0-9]{3}$
```

The identifier is immutable once merged. Do not reuse an ID for a different financial behavior. A case may be clarified or its assertion strengthened without changing its identity; when the tested behavior materially changes, add a new case and mark the old case as superseded rather than deleting its history.

A regression record must retain at least:

| Field | Requirement |
|-------|-------------|
| `case_id` | Stable unique identifier |
| `regression_issue` | Original BF issue (BF-01 … BF-10) |
| `algorithm_id` | Applicable ALG-01 … ALG-08, or explicit `N/A` |
| `specification_version` | Specification version and relevant document revision |
| `input_fixture` | Complete deterministic input, including dates, conventions, reference periods, currency/curve/solver settings as applicable |
| `expected_result` | Exact expected value, error/status code or invariant |
| `tolerance` | Exact comparison or the named tolerance from the normative specification |
| `oracle` | Formula oracle, independent implementation, QuantLib version/mapping or property invariant |
| `execution_status` | `PASS`, `FAIL`, `PENDING` or `NOT_SUPPORTED`; unexecuted is never silently treated as passing |
| `regression_origin` | Brief description of original defect and retained reproduction |

For property-based regressions, additionally retain the Hypothesis seed/profile and minimized failing example. The minimized example becomes a deterministic named fixture; keep the broader property test as well.

#### Regression execution and change-control rules

1. Run the full existing regression suite on every pull request that changes a covered financial algorithm, convention, validation contract or shared numerical utility. Run it again against the merge commit or protected mainline.
2. A test may not be deleted, disabled, weakened, marked as an expected failure, or have its expected result changed merely to make a build pass. Such a change requires a linked defect explanation, recalculation from the authoritative convention or independent oracle, and review of the replacement fixture.
3. A regression case may not be skipped without a visible non-passing status and a recorded reason. BF-08 exit semantics apply to suite-level acceptance.
4. A test failure found in production or during validation must be minimized, assigned a new stable case ID, and added before or with the corrective change.
5. Keep the original failing input and expected behavior even when a broader property test is introduced. Randomized coverage supplements; it does not replace; deterministic regression fixtures.
6. Report regression counts by issue group and algorithm family: configured, executed, passed, failed, skipped and unsupported. Do not aggregate skipped/unsupported into pass counts.
7. If a change affects multiple regression groups, all affected groups must run. A code path not present in the current repository is reported as not implemented/not executed rather than represented by a passing placeholder.

## 5. Reference Validation (QuantLib)

Every pricing calculation must be cross-validated against QuantLib.

### 5.1 Test Matrix

| Dimension | Values |
|-----------|--------|
| Instrument | Fixed-Rate, Zero-Coupon |
| Day-Count | All 7 conventions |
| Frequency | Annual, Semi, Quarterly, Monthly |
| Compounding | All 5 (incl. continuous) |
| Business-Day | Following, Mod Following, Preceding |
| Calendar | US, UK, TARGET |
| Stub | None, Short First, Long First, Short Last, Long Last |
| Ex-Coupon | 0, 5, 10 days |
| Pricing Mode | Yield-based, Curve-based |

### 5.2 Validation Criteria

```python
def validate_against_quantlib(our_price: Decimal, ql_price: Decimal, convention: DayCountConvention) -> bool:
    diff = abs(our_price - ql_price)
    # Tolerance depends on convention complexity
    tolerance = Decimal('1e-8')  # Base tolerance
    if convention in [DayCountConvention.ACT_ACT_ICMA, DayCountConvention.THIRTY_E_360_ISDA]:
        tolerance = Decimal('1e-6')  # More complex conventions
    return diff < tolerance
```

### 5.3 Required Coverage

- **100%** of convention/frequency combinations for standard bonds
- **100%** of stub/ex-coupon variations
- **At least 1000** randomly generated test cases per combination
- **All** QuantLib test cases must pass before release

### 5.4 QuantLib Configuration Mapping

| BondForge | QuantLib 1.44 reference mapping |
|-----------|-------------------------------|
| ACT_ACT_ISDA | `ActualActual(ActualActual.ISDA)` |
| ACT_ACT_ICMA | `ActualActual(ActualActual.Bond)` with explicit reference-period dates for stubs |
| ACT_360 | `Actual360()` |
| ACT_365_FIXED | `Actual365Fixed()` |
| THIRTY_360_US | `Thirty360(Thirty360.USA)` |
| THIRTY_E_360 | `Thirty360(Thirty360.European)` |
| THIRTY_E_360_ISDA | `Thirty360(Thirty360.ISDA, contractual_termination_date)` |

**30E/360 ISDA mapping:** Pass the bond's contractual maturity/Termination Date to the QuantLib `Thirty360.ISDA` constructor for every accrual period of that bond. For a non-final February month-end period, the ending date is adjusted to day 30; for the final period ending on the Termination Date, the February month-end exception is applied. The day-31 adjustment remains applicable, including when the ending date is the Termination Date. Do not substitute `Thirty360.Italian`: Italian is a separate February-specific convention, not the ISDA termination-date implementation.

**ACT/ACT ICMA mapping:** Use `ActualActual.Bond` and provide explicit unadjusted nominal reference-period start/end dates for irregular coupon periods. The reference period must not be inferred from the actual stub length. QuantLib's ISMA/Bond implementation supports reference-period-based calculation and schedule-based quasi-coupon construction; the reference inputs and convention frequency must be recorded for every stub comparison.

QuantLib API references: [Thirty360 class](https://rkapl123.github.io/QLAnnotatedSource/d5/d63/class_quant_lib_1_1_thirty360.html), [ActualActual implementation](https://rkapl123.github.io/QLAnnotatedSource/dd/d93/actualactual_8cpp_source.html), and [version history](https://rkapl123.github.io/QLAnnotatedSource/dc/dd1/history.html).

### 5.5 Validation Script Status Accounting

The validation script must account for every configured test case exactly once. A declared status describes the validation state, not a guaranteed result:

| Declared status | Required handling | Effect on overall validation |
|-----------------|-------------------|------------------------------|
| `PASS` | Execute the case and compare its result with a finite numeric expected value using the configured tolerance. A missing, non-numeric, boolean, or non-finite expected value is a validation failure. | Increments `passed` only when the comparison succeeds; mismatch or execution error increments `failed`. |
| `REF` | Execute the reference calculation and print its output for inspection, but do not treat the value as an acceptance assertion. | Increments `reference`; blocks success/exit code 0. |
| `PENDING` | Do not execute the case; record it as not yet validated. | Increments `pending`; blocks success/exit code 0. |
| `NOT_SUPPORTED` | Do not execute the case; record the unsupported validation explicitly. | Increments `not_supported`; blocks success/exit code 0. |

An execution error is a `FAIL`, including for a case declared `REF`. An unknown declared status or a `PASS` case without a finite numeric expected value is also a `FAIL`; no case may disappear from the summary because its expected value is missing. `FAIL` is an observed outcome, not a valid declared expected status. An empty test-case matrix is invalid.

The process exit contract is:

| Exit code | Meaning | Condition |
|-----------|---------|-----------|
| `0` | Complete validation pass | No failures and zero `REF`, `PENDING`, and `NOT_SUPPORTED` cases. |
| `1` | Validation failure | One or more mismatches, execution errors, or invalid test declarations. This takes precedence over incompleteness. |
| `2` | Incomplete validation | No failures, but at least one `REF`, `PENDING`, or `NOT_SUPPORTED` case remains. |

Consequently, a run containing reference-only output is partial, not successful. Exit code 0 is reserved for a complete acceptance run in which every configured case was actually asserted and passed.

---

### 5.6 Independent Reference Execution Protocol

- The acceptance-grade reference runtime is exactly QuantLib `1.44`. The validation script must print the runtime version and fail when it differs from the pinned reference version.
- A reference comparison is a numerical assertion, not a log-only calculation. Every required case must have a finite numeric expected value and a numeric tolerance; the actual QuantLib result is compared with that value and produces `PASS` or `FAIL`.
- The QuantLib version, convention identifier, start/end dates, Termination Date (where applicable), ACT/ACT ICMA reference-period dates (where applicable), expected value, actual value, difference and tolerance must be retained in the test output or validation report.
- ACT/ACT ISDA, ACT/ACT ICMA, ACT/360, ACT/365 Fixed, 30/360 US, 30E/360 and 30E/360 ISDA must use the exact mappings in §5.4. An approximate or semantically different day counter is not an acceptable reference.
- For 30E/360 ISDA, the contractual bond maturity/Termination Date is supplied to the QuantLib constructor for every coupon period. A test that uses the Italian convention, omits the Termination Date, or passes the current period end as the Termination Date for non-final periods is invalid.
- For ACT/ACT ICMA, irregular coupons use full, unadjusted nominal reference-period dates. Long first and final stubs must exercise all quasi-periods; a single actual stub period must not be substituted as its own nominal reference period.
- Keep formula-oracle results and QuantLib results as separate evidence. A formula oracle passing does not establish independent-library parity; a QuantLib comparison passing does not remove the need for the formula-oracle and property tests in §4.
- A result with status `REF`, `PENDING` or `NOT_SUPPORTED` is incomplete and cannot satisfy this section. The BF-08 fail-closed exit contract in §5.5 applies.
- The current repository validator covers curated deterministic day-count reference fixtures and ACT/ACT ICMA invalid-input contract checks. It does not yet implement the §5.3 target of at least 1,000 randomized reference cases per full matrix combination, nor does it execute full bond-price, yield-solver, duration/convexity, curve-interpolation or end-to-end pricing comparisons. Those coverage items remain pending and must not be reported as executed.

## 6. Performance Benchmarks (Non-Functional)

| Operation | Target (Single) | Target (Batch 10k) |
|-----------|-----------------|-------------------|
| Price + Analytics | < 1 ms | < 500 ms |
| Yield Solve | < 5 ms | < 2 s |
| Schedule Generation | < 0.1 ms | < 100 ms |
| Memory (10k bonds) | — | < 500 MB |

---

## 7. Acceptance Checklist

### 7.1 Functional

- [ ] All 7 day-count conventions implemented and tested
- [ ] All 3 business-day conventions implemented
- [ ] All 4 calendars (US, UK, TARGET, CUSTOM) loadable
- [ ] Schedule generation: backward, forward, stubs, ex-coupon
- [ ] Pricing: dirty, clean, AI, zero-coupon
- [ ] Analytics: YTM, MacD, ModD, Convexity, DV01, Sensitivity
- [ ] Elasticity model implemented (theoretical, no optimal price)
- [ ] Yield solver: safeguarded Newton-Raphson + Brent-Dekker with bisection fallback (correct derivative and bracket contract)
- [ ] Negative yield support
- [ ] Continuous compounding support
- [ ] Market data / yield curve pricing mode (architectural)

### 7.2 Validation

- [ ] Pydantic v2 schemas for all requests/responses
- [ ] Input validation with clear error messages
- [ ] Error response format standardized
- [ ] Convention traceability in every response
- [ ] COMPOUNDING_PERIODS mapping used in yield validation
- [ ] Mutable defaults use `default_factory`
- [ ] Validation script fails closed: exit 0 requires every configured case to execute and pass; REF, PENDING, and NOT_SUPPORTED block success

### 7.3 Invariants

- [ ] INV-01: Determinism verified (bitwise)
- [ ] INV-02: Dirty = Clean + AI (exact after rounding sequence)
- [ ] INV-03: Principal paid once
- [ ] INV-04: Schedule ordered
- [ ] INV-05: Zero-coupon correctness
- [ ] INV-06: Yield convergence
- [ ] INV-07: Monotonicity
- [ ] INV-08: Batch parity (within tolerances)
- [ ] INV-09: Parallel parity (within tolerances)
- [ ] INV-10: Input isolation
- [ ] INV-11: Ex-coupon cash flow exclusion
- [ ] INV-12: Principal preservation in ex-coupon
- [ ] INV-13: No pre-settlement cash flows
- [ ] INV-14: Contractual dates immutable
- [ ] INV-15: ACT/ACT ISDA decomposition
- [ ] INV-16: ACT/ACT ICMA reference periods
- [ ] INV-17: Schedule non-overlap
- [ ] INV-18: Maturity once
- [ ] INV-19: Curve nodes valid
- [ ] INV-20: Pricing mode consistency
- [ ] INV-21: Analytical derivative correctness
- [ ] INV-22: 30E/360 ISDA D1/D2 adjustments and Termination Date exception
- [ ] INV-23: ACT/ACT ICMA quasi-period decomposition and half-open endpoint coverage
- [ ] INV-24: Curve discount factors normalized from valuation date to settlement date
- [ ] INV-25: Negative-rate curve admissibility, compounding-domain checks, and opt-in monotonicity policy
- [ ] INV-26: Yield solver domain, deterministic bracket, shared iteration budget, and terminal-status integrity
- [ ] INV-27: Currency precision registry consistency, immutable startup snapshot, and no unknown-code fallback
- [ ] INV-28: Validation result completeness and fail-closed exit status
- [ ] INV-29: Algorithm families ALG-01–ALG-08 have independent oracles, named boundary fixtures and reproducible bounded property coverage
- [ ] INV-30: QuantLib reference validation uses pinned version 1.44, exact convention mappings, termination/reference-period parameters and numeric assertions
- [ ] INV-31: BF-01–BF-10 fixes have unique stable regression cases, retained original reproducers and issue-group execution reporting

### 7.4 Reference Validation

- [ ] QuantLib cross-validation for all conventions
- [ ] Tolerance thresholds documented per convention
- [ ] CI pipeline includes reference validation

### 7.5 Testing

- [ ] Unit tests: >90% coverage
- [ ] Property tests: all invariants in §4
- [ ] Integration tests: API endpoints
- [ ] Performance benchmarks: meet targets in §6

---

## 8. Definition of Done for Phase 1 (v1.2.1)

Phase 1 is complete **only when**:

- [ ] All 8 specification documents created and reviewed (01-08)
- [ ] All acceptance criteria in this document are testable
- [ ] QuantLib reference validation approach defined and executed
- [ ] Property test strategy documented and implemented
- [ ] No ambiguous financial conventions remain
- [ ] Cross-document consistency review passes
- [ ] Team agrees specification is implementation-ready

**Reminder:** Do not begin Phase 2 until financial specification is internally consistent and reference-validated.