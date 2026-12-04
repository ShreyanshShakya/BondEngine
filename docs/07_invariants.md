# BondForge – System Invariants & Acceptance Criteria

**Version:** 1.2.1  
**Status:** BF-01/BF-03 QuantLib Reference Execution Pending; BF-02–BF-06 Specification Remediation Applied; BF-07 Currency Precision Registry Specified, Validation Pending  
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

---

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

| BondForge | QuantLib |
|-----------|----------|
| ACT_ACT_ISDA | `ActualActual(ActualActual.ISDA)` |
| ACT_ACT_ICMA | `ActualActual(ActualActual.Bond)` |
| ACT_360 | `Actual360()` |
| ACT_365_FIXED | `Actual365Fixed()` |
| THIRTY_360_US | `Thirty360(Thirty360.USA)` |
| THIRTY_E_360 | `Thirty360(Thirty360.European)` |
| THIRTY_E_360_ISDA | `Thirty360(Thirty360.Italian)` |

**Note:** QuantLib's `Thirty360.Italian` implements 30E/360 (European) but **does not implement the ISDA termination date exception**. BondForge must implement ISDA 4.16(h) exactly and document the deviation.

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