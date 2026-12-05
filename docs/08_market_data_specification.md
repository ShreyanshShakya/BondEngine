# BondForge – Market Data Engine Specification

**Version:** 1.2.1  
**Status:** Curve and currency-registry semantics specified; BF-04/BF-05 updates applied. Zero-rate and discount-factor curve runtime, four interpolation methods, in-memory registry, and curve-based pricing are implemented in PR #21; CI passed: 235 base tests, 285 QuantLib-enabled tests, and 86/86 day-count regression cases. Three interpolation methods passed direct QuantLib 1.44 comparisons; cubic spline has deterministic unit coverage. Forward/par curves, flat-forward interpolation, persistence, and vendor ingestion remain deferred. See [validation status](09_validation_status.md).  
**Phase:** 1 – Financial Specification Hardening and Validation

---

## 1. Overview

The Market Data Engine provides structured yield curve and discount factor curve construction, validation, and interpolation for curve-based bond pricing. It is a separate, first-class module that integrates with the pricing engine through a well-defined interface.

### 1.1 Design Principles

- **Separation of concerns:** Market data ingestion is independent of pricing mathematics
- **Validation first:** All curves validated before use in pricing
- **Traceability:** Every curve has an ID, source, timestamp, and validation status
- **Extensibility:** New interpolation methods and curve types can be added without modifying pricing code
- **QuantLib alignment:** Curve construction semantics align with QuantLib for reference validation

---

## 2. Supported Curve Types

| Curve Type | Code | Description | Required Compounding |
|------------|------|-------------|---------------------|
| Zero Rate Curve | `ZERO_RATES` | Continuously or periodically compounded zero rates | Yes (for periodic) |
| Discount Factor Curve | `DISCOUNT_FACTORS` | Direct discount factors | No |
| Forward Rate Curve | `FORWARD_RATES` | Forward rates for future periods | Yes |
| Par Rate Curve | `PAR_RATES` | Par yields for standard instruments | Yes |

**v1.2.1 Scope:** Zero Rate Curves and Discount Factor Curves are fully specified. Forward and Par curves are defined for future implementation.

---

## 3. Curve Data Model

### 3.1 Curve Identity

```python
@dataclass
class CurveIdentity:
    curve_id: str              # Unique identifier (e.g., "USD_OIS_2026-03-15")
    currency: str              # ISO 4217 (e.g., "USD")
    valuation_date: date       # Curve as-of date
    curve_type: CurveType      # ZERO_RATES, DISCOUNT_FACTORS, etc.
    source: str                # Data source (e.g., "BLOOMBERG", "INTERNAL")
    timestamp: datetime        # Observation/publication timestamp
    day_count: DayCountConvention  # Time convention for curve
    compounding: Optional[CompoundingFrequency]  # For rate-based curves
    interpolation: InterpolationMethod
```

`CurveIdentity.currency` is normalized and validated with the shared `CurrencyPrecisionRegistry` in `04_pricing_mathematics.md` §1.3. By default it must be a current ISO 4217 currency code; a non-ISO/private-use code is permitted only when explicitly supplied by the startup JSON overlay. The stored code is uppercase and must match the bond currency after normalization. Curve currency must not use a separate hard-coded precision map.

### 3.2 Curve Nodes

```python
@dataclass
class CurveNode:
    tenor: str                 # Tenor string (e.g., "1M", "3M", "1Y", "5Y")
    value: Decimal             # Rate or discount factor value
    # Derived fields (computed on curve build):
    pillar_date: date          # Valuation date + tenor
    time_to_pillar: float      # Year fraction from valuation_date using curve.day_count
```

### 3.3 Complete Curve

```python
@dataclass
class DiscountCurve:
    identity: CurveIdentity
    nodes: List[CurveNode]     # Sorted by tenor/pillar_date
    # Computed fields:
    discount_factors: List[float]  # DF at each pillar
    zero_rates: List[float]        # Zero rates at each pillar (if available)
    forward_rates: List[float]     # Forward rates between pillars
    first_pillar_time: float       # First positive market-node time from valuation_date
    max_pillar_time: float         # Last market-node time from valuation_date
    
    def discount_factor(self, t: float) -> float:
        """Return DF from valuation_date to curve time t.

        The valuation-date origin is implicit with DF(0) = 1. The short
        interval to the first positive market pillar uses the explicit
        short-end boundary rule in §3.3. No extrapolation beyond max_pillar.
        """
        if t < 0:
            raise ValueError("Negative time to pillar")
        if t == 0:
            return 1.0
        if t > self.max_pillar_time:
            raise ExtrapolationError("Beyond maximum curve pillar")
        if t < self.first_pillar_time:
            return self._short_end_discount_factor(t)
        return self._interpolate_market_nodes(t)
    
    def zero_rate(self, t: float) -> float:
        """Get zero rate at positive time t; the zero-time rate is undefined."""
        if t <= 0:
            raise ValueError("Zero rate is undefined at t=0")
        df = self.discount_factor(t)
        if self.identity.compounding == CompoundingFrequency.CONTINUOUS:
            return -math.log(df) / t
        else:
            m = COMPOUNDING_PERIODS[self.identity.compounding]
            return m * (df ** (-1.0 / (m * t)) - 1.0)
```

**Valuation-date origin anchor (implicit, not a market quote):**

Every curve is defined with the origin point `(valuation_date, t=0, DF=1.0)`. It is inserted into the internal interpolation knot sequence but is not counted toward the minimum number of uploaded market nodes. The first quoted node must have a positive tenor and a time measured from the valuation date using `curve.day_count`.

- `curve.discount_factor(0.0)` returns exactly `1.0`.
- For `0 < t < first_market_node.time_to_pillar`, use the explicit short-end boundary rule below; do not treat a valid positive time after valuation as a pre-first-pillar error.
- Negative `t` is invalid. A query after the maximum market pillar is extrapolation and raises an explicit error.
- The origin anchor is used for settlement normalization when settlement equals the curve valuation date.

**Short-end boundary rule for `0 < t < first market pillar`:**
- `LINEAR_DF` and `LOG_LINEAR_DF`: interpolate from the implicit `(0, 1.0)` origin point to the first market discount-factor node using the selected DF interpolation.
- `LINEAR_ZERO` and `CUBIC_SPLINE`: hold the first quoted zero rate flat from `t=0` through the first pillar, then calculate `DF(t)` using the curve compounding convention. The zero rate itself is undefined at `t=0`; only `DF(0)=1` is defined.
- `FLAT_FORWARD`: use the initial forward rate implied by the origin DF of `1.0` and the first market DF node, held constant from `t=0` to that first pillar. For first-pillar time `t_1` and DF `DF_1`, compute `f_0 = -ln(DF_1)/t_1` for continuous compounding, or `f_0 = m × (DF_1^(-1/(m×t_1)) - 1)` for periodic compounding. Then calculate the short-end DF using the corresponding flat-forward formula in §6.3.
- All short-end results must remain finite and strictly positive. Invalid values raise `INTERPOLATION_FAILURE`; no clamping is permitted.

---

## 4. Curve Building

### 4.1 Zero Rate Curve → Discount Factors

For periodic compounding:
```
DF(t) = (1 + r/m)^(-m × t)
```

For continuous compounding:
```
DF(t) = exp(-r × t)
```

Where `r` is the zero rate from the curve node.

### 4.2 Discount Factor Curve

Direct use of supplied discount factors. No conversion needed.

### 4.3 Node Processing Pipeline

```
1. Normalize curve currency to uppercase and resolve its minor-unit entry through the shared currency precision registry.
2. Parse tenor strings → pillar dates
3. Calculate time_to_pillar using curve's day_count convention
4. Convert rates to discount factors (if ZERO_RATES)
5. Sort by time_to_pillar
6. Validate (see §5), including currency support and consistency with the bond currency at pricing time
7. Build interpolation structures
8. Compute derived forward rates
9. Store in curve registry
```

---

## 5. Curve Validation

### 5.1 Structural Validation

| Check | Error Code | Description |
|-------|------------|-------------|
| Minimum nodes | `INSUFFICIENT_NODES` | At least 2 nodes required |
| Unique tenors | `DUPLICATE_TENOR` | No duplicate tenor strings |
| Ordered pillars | `UNORDERED_PILLARS` | Pillars must be strictly increasing |
| Positive tenors | `NON_POSITIVE_TENOR` | All tenors > 0 |
| Valid values | `INVALID_VALUE` | Finite numeric inputs; applicable rate bounds are checked under financial validation |
| Currency match | `CURRENCY_MISMATCH` | All curves same currency |
| Valuation date | `STALE_VALUATION` | Curve date ≤ settlement date |

### 5.2 Financial Validation

| Check | Error Code | Description |
|-------|------------|-------------|
| Positive DFs | `NON_POSITIVE_DF` | All discount factors > 0 |
| Finite DFs | `NON_FINITE_DF` | All DFs must be finite |
| Strictly increasing time | `UNORDERED_PILLARS` | Pillar times strictly increasing |
| Valid values | `INVALID_VALUE` | Finite values; rate inputs must satisfy the selected compounding domain |
| Minimum pillars | `INSUFFICIENT_NODES` | At least 2 nodes required |
| Currency match | `CURRENCY_MISMATCH` | All curves same currency |
| Valuation date | `STALE_VALUATION` | Curve date ≤ settlement date |
| Valid compounding | `INVALID_COMPOUNDING` | Required for rate-based curves |
| Interpolation support | `UNSUPPORTED_INTERPOLATION` | Method supported for curve type |

**Basic admissibility for negative rates and discount factors:**

Negative zero rates and negative forward rates are supported. They are not rejected merely because their sign is negative. Basic curve validity is determined by structural checks, finite input values, the selected compounding-domain constraints, and strictly positive finite discount factors.

- For continuous compounding, finite negative zero and forward rates are mathematically admissible. The generated discount factors must still be finite and strictly positive.
- For periodic compounding with frequency `m`, each zero rate or applicable forward rate must satisfy `rate > -m`, so the compounding base `1 + rate/m` remains strictly positive.
- For simple compounding, a zero rate at time `t > 0` must satisfy `r > -1/t`; a forward rate over an accrual interval of length `τ > 0` must satisfy `f > -1/τ`.
- For direct `DISCOUNT_FACTORS` curves, every supplied DF must be finite and strictly positive. A DF greater than 1.0 is valid and can represent negative implied rates. There is no basic upper bound of 1.0.
- Every interpolated/evaluated DF must also be finite and strictly positive. Values that underflow to zero, overflow to infinity, or become non-finite are rejected.

Basic validation does **not** require discount factors to be non-increasing. An increasing DF sequence is not, by itself, an invalid curve when negative interval forwards are allowed.

**Interpolation method behavior for negative rates:**

| Method | Negative Rate Support | Requirements |
|--------|----------------------|--------------|
| `LINEAR_ZERO` | ✅ Supported | Interpolates zero rates linearly. Negative rates are valid when they satisfy the selected compounding domain; the interpolated rate is then converted to a DF. |
| `LOG_LINEAR_DF` | ✅ Supported | Requires finite, strictly positive DF nodes. Log-linear interpolation preserves positivity and supports DFs greater than 1.0. |
| `LINEAR_DF` | ✅ Supported | Requires finite, strictly positive endpoint DFs. Within a pillar interval, linear interpolation is a convex combination of its endpoints and therefore remains strictly positive, including when one or both endpoints exceed 1.0. |
| `FLAT_FORWARD` | ✅ Supported | Negative forwards are valid when they satisfy the selected compounding domain; a negative forward can produce an increasing DF. |
| `CUBIC_SPLINE` | ⚠️ Use with validation | Spline overshoot can move an interpolated zero rate outside its compounding domain. Validate the interpolated rate against that domain and require the resulting DF to remain finite and strictly positive. |

**Why `LINEAR_DF` preserves positivity:** For `t ∈ [t_i, t_{i+1}]`, let `λ = (t - t_i)/(t_{i+1} - t_i)`, so `0 ≤ λ ≤ 1`. Then:

```
DF(t) = (1 - λ) × DF_i + λ × DF_{i+1}
```

If both endpoint DFs are strictly positive, this convex combination is strictly positive. The conclusion is unchanged when either endpoint is greater than 1.0. This guarantee applies within the interpolation interval; extrapolation remains prohibited by §6.2.

**Critical Rule:** Any invalid evaluated discount factor (`DF ≤ 0`, NaN, or infinite) **must be rejected with `INTERPOLATION_FAILURE`**. Clamping or silent correction is not permitted. This numerical-validity rule is separate from curve-shape or monotonicity diagnostics.

**Optional curve-shape diagnostics (not part of basic admissibility):**

- A non-increasing-DF check may be enabled as an explicit policy when the caller requires non-negative interval forwards.
- Do not infer that policy solely from the sign of quoted zero-rate nodes; evaluate the relevant interval DF/forward shape.
- Under the default negative-rate-supporting policy, increasing DFs are allowed and must not cause basic validation to fail.
- If a caller explicitly selects a strict non-negative-forward/monotonicity policy, report that policy result separately from basic curve validity.
- Convention-specific compounding-domain checks remain mandatory regardless of whether optional shape diagnostics are enabled.

### 5.3 Validation Result

```python
@dataclass
class CurveValidationResult:
    curve_id: str
    valid: bool
    errors: List[str]
    warnings: List[str]
    node_count: int
    tenor_range: str  # e.g., "1M - 30Y"
```

`valid` and `errors` represent structural and basic financial admissibility. Optional curve-shape diagnostics belong in `warnings` or a separate policy result; an increasing DF sequence must not set basic `valid=False` solely because it reflects admissible negative forwards.

---

## 6. Interpolation Methods

### 6.1 Supported Methods

| Method | Code | Applicable To | Description |
|--------|------|---------------|-------------|
| Linear Zero | `LINEAR_ZERO` | Zero rates, DFs | Linear interpolation on zero rates |
| Linear Discount | `LINEAR_DF` | Discount factors | Linear interpolation on DFs |
| Log-Linear DF | `LOG_LINEAR_DF` | Discount factors | Log-linear on DFs (ensures positive) |
| Cubic Spline | `CUBIC_SPLINE` | Zero rates | C² continuous on zero rates |
| Flat Forward | `FLAT_FORWARD` | Forward rates | Piecewise constant forwards |

### 6.2 Extrapolation Behavior

**No silent extrapolation.** The supported interpolation domain starts at the implicit valuation-date anchor and ends at the last market pillar. Queries after the maximum market pillar raise an error. Positive times before the first quoted pillar use the short-end boundary rule in §3.3.

```python
def discount_factor(self, t: float) -> float:
    if t < 0:
        raise ValueError("Negative time to pillar")
    if t == 0:
        return 1.0
    if t > self.max_pillar_time:
        raise ExtrapolationError("Time exceeds curve max pillar")
    if t < self.first_pillar_time:
        df = self._short_end_discount_factor(t)
    else:
        df = self._interpolate_market_nodes(t)
    if not math.isfinite(df) or df <= 0:
        raise InterpolationError("INTERPOLATION_FAILURE")
    return df
```

### 6.3 Interpolation Formulas

#### Linear Zero (on zero rates)
```
r(t) = r_i + (r_{i+1} - r_i) × (t - t_i) / (t_{i+1} - t_i)
DF(t) = (1 + r(t)/m)^(-m×t)  [periodic]
DF(t) = exp(-r(t)×t)         [continuous]
```

#### Linear Discount Factor
```
DF(t) = DF_i + (DF_{i+1} - DF_i) × (t - t_i) / (t_{i+1} - t_i)
```

#### Log-Linear Discount Factor
```
log(DF(t)) = log(DF_i) + (log(DF_{i+1}) - log(DF_i)) × (t - t_i) / (t_{i+1} - t_i)
DF(t) = exp(log(DF(t)))
```

#### Flat Forward
```
f(t) = f_i  for t ∈ [t_i, t_{i+1})
DF(t) = DF_i × (1 + f_i/m)^(-m×(t-t_i))  [periodic]
DF(t) = DF_i × exp(-f_i×(t-t_i))         [continuous]
```

---

## 7. Curve Registry

### 7.1 In-Memory Registry

```python
class CurveRegistry:
    def __init__(self):
        self._curves: Dict[str, DiscountCurve] = {}
    
    def add(self, curve: DiscountCurve) -> None:
        if curve.identity.curve_id in self._curves:
            raise ValueError(f"Curve {curve.identity.curve_id} already exists")
        self._curves[curve.identity.curve_id] = curve
    
    def get(self, curve_id: str) -> DiscountCurve:
        if curve_id not in self._curves:
            raise CurveNotFoundError(f"Curve {curve_id} not found")
        return self._curves[curve_id]
    
    def remove(self, curve_id: str) -> None:
        del self._curves[curve_id]
    
    def list_curves(self) -> List[CurveIdentity]:
        return [c.identity for c in self._curves.values()]
```

### 7.2 Persistence (Future)

- Redis/DB backend for production
- Versioned curve storage
- Audit trail of curve changes

---

## 8. Pricing Integration

### 8.1 Curve-Based Pricing Mode

When `pricing_mode = CURVE_BASED`:

```
1. Resolve discount_curve_id from request and retrieve the curve from the registry.
2. Validate `settlement_date >= curve.valuation_date`; otherwise reject before interpolation.
3. For each eligible cash flow with payment date `T_i >= settlement_date`:
   a. `t_S = year_fraction(curve.valuation_date, settlement_date, curve.day_count)`
   b. `t_T = year_fraction(curve.valuation_date, payment_date, curve.day_count)`
   c. `DF_V(S) = curve.discount_factor(t_S)`
   d. `DF_V(T_i) = curve.discount_factor(t_T)`
   e. Validate `DF_V(S)` and `DF_V(T_i)` are finite and strictly positive.
   f. `DF_S(T_i) = DF_V(T_i) / DF_V(S)`
   g. `PV_i = CF_i.amount × DF_S(T_i)`
4. Sum `PV_i` → dirty price.
5. Calculate accrued interest using the bond's day-count convention.
6. Derive clean price.
```

**Mathematical Formula:**

The discount factor from settlement date S to payment date T is obtained via the discount factor ratio:

```
DF_settlement(T) = DF_valuation(T) / DF_valuation(S)
```

Where:
- `V` = curve valuation date
- `S` = settlement date  
- `T` = payment date
- `DF_valuation(t)` = discount factor from valuation date to time t (from curve)
- `DF_settlement(T)` = discount factor from settlement to payment date

This ensures that both the payment date and settlement date are measured from the curve's valuation date, maintaining consistency with the curve's time origin.

**Worked normalization checks (discount-factor curve):**

| Curve time `t` from `V` | `DF_V(t)` |
|---:|---:|
| 0.0 (implicit valuation anchor) | 1.00 |
| 1.0 | 0.96 |
| 2.0 | 0.90 |

- Settlement at `S=V+1Y`, payment at `T=V+2Y`: `DF_S(T)=0.90/0.96=0.9375`; a cash flow of 100 has PV 93.75. Using the unnormalized `DF_V(T)=0.90` directly would incorrectly produce PV 90.00.
- Settlement at valuation date (`S=V`): `DF_S(T)=DF_V(T)/1.00`.
- Payment on settlement date (`T=S`): `DF_S(S)=DF_V(S)/DF_V(S)=1.00`.


### 8.2 Consistency Requirements

| Aspect | Requirement |
|--------|-------------|
| Cash flow eligibility | Identical to yield-based pricing (ex-coupon rules) |
| Settlement date | Same for both modes; must satisfy `settlement_date ≥ curve.valuation_date`; pre-valuation settlement is rejected before discount-factor lookup |
| Accrued interest | Uses bond's day_count (not curve's) |
| Rounding | Same rounding sequence (§04 §1.4) |
| Ex-coupon treatment | Identical |

**Pre-valuation Settlement Policy:** Settlement dates before the curve valuation date are **rejected** with a `ValueError("Settlement date before curve valuation date not supported")`. This is a runtime check after resolving the curve from the registry; the request schema alone does not know the selected curve's valuation date.

### 8.3 Flat Curve Equivalence

A flat zero-rate curve at yield `y` must produce **identical** results to yield-based pricing at yield `y` (within numerical tolerance).

```python
def test_flat_curve_equivalence(bond, settlement):
    valuation_date = settlement - timedelta(days=30)
    curve = build_flat_curve(
        y=0.05,
        valuation_date=valuation_date,
        day_count=bond.day_count,
        compounding=bond.compounding,
    )
    assert settlement > curve.valuation_date
    curve_price = price_curve(bond, settlement, curve)
    yield_price = price_yield(bond, settlement, Decimal("0.05"))
    assert prices_equal(curve_price.clean_price, yield_price.clean_price)
    assert prices_equal(curve_price.dirty_price, yield_price.dirty_price)
    assert prices_equal(curve_price.accrued_interest, yield_price.accrued_interest)
```

**Note:** The flat curve must be built using the bond's day-count convention and compounding frequency. The settlement date must be on or after the curve valuation date. At least one equivalence test must use settlement strictly after valuation date so the test exercises the `DF_V(S)` denominator rather than only the `S=V` special case.

---

## 9. API Schemas

See `06_api_schema.md` for complete Pydantic models:
- `DiscountCurveInput` / `YieldCurveInput`
- `CurveNodeInput`
- `MarketDataInput`
- `CurvePricingRequest` / `CurvePricingResponse`
- `CurveValidationResult`

---

## 10. Reference Validation (QuantLib)

### 10.1 Curve Construction Mapping

| BondForge | QuantLib |
|-----------|----------|
| `LINEAR_ZERO` | `ZeroCurve(..., Linear())` |
| `LOG_LINEAR_DF` | `DiscountCurve(..., LogLinear())` |
| `FLAT_FORWARD` | `ForwardCurve(..., FlatForward())` |
| `CUBIC_SPLINE` | `ZeroCurve(..., Cubic())` |

### 10.2 Validation Test Cases

For each interpolation method:
1. Build curve in BondForge and QuantLib with same nodes
2. Query DF at multiple time points (including between nodes)
3. Compare within tolerance: `|DF_bondforge - DF_quantlib| < 1e-10`

### 10.3 Edge Cases

- Query at valuation date: returns the implicit origin value `DF(0)=1`.
- Query between valuation date and first positive-tenor market pillar: interpolate from the implicit origin anchor.
- Query at exact market pillar dates and between market pillars.
- Query before valuation date: reject negative time.
- Query after last market pillar: explicit extrapolation error.
- Settlement strictly after valuation date: settlement-to-payment DF uses `DF_V(T)/DF_V(S)`.
- Settlement equal to valuation date: denominator equals 1.
- Payment date equal to settlement date: relative discount factor equals 1.
- Negative rate curves.
- Very short/long tenors

---

## 11. Acceptance Criteria

| ID | Requirement | Test |
|----|-------------|------|
| MKT-01 | Zero rate curve builds correct DFs | Compare against QuantLib |
| MKT-02 | Discount factor curve returns correct DFs | Direct comparison |
| MKT-03 | Interpolation methods produce expected DFs | QuantLib cross-validation |
| MKT-04 | Extrapolation raises explicit error | Test beyond max pillar |
| MKT-05 | Curve validation rejects invalid curves | All error codes triggered |
| MKT-06 | Negative-rate curves and DFs greater than 1.0 are accepted when compounding and positivity constraints are satisfied | Negative zero-rate and increasing-DF cases pass basic validation; no default monotonicity rejection |
| MKT-07 | Curve-based pricing = yield-based (flat curve) | Equivalence test |
| MKT-08 | Cash flow eligibility identical across modes | Ex-coupon test |
| MKT-09 | Curve registry supports CRUD operations | Add, get, remove, list |
| MKT-10 | Curve traceability in pricing response | discount_curve_id present |
| MKT-11 | Curve discount factors are normalized from valuation date to settlement date | Non-zero settlement-origin test plus `S=V`, `T=S`, and pre-valuation rejection boundaries |
| MKT-12 | Linear DF interpolation preserves positive values within a pillar interval | Positive finite endpoints produce positive finite interpolated values, including endpoints above 1.0 |
| MKT-13 | DF monotonicity is an opt-in shape policy, not a default validity rule | An increasing-DF curve passes basic validation; strict monotonicity is checked only when explicitly requested |
| MKT-14 | Curve currency uses the shared precision registry | Lowercase/whitespace-normalized supported currency resolves to uppercase; unsupported code rejects |
| MKT-15 | Bond and curve currencies match after normalization | `"usd"` matches `"USD"`; `"EUR"` does not match `"USD"` |

---

## 12. Implementation Architecture

```text
src/bondforge/
    market_data/
        __init__.py
        models.py          # CurveIdentity, CurveNode, DiscountCurve, enums
        builder.py         # Curve construction from nodes
        interpolation.py   # Interpolation implementations
        validation.py      # Structural and financial validation
        registry.py        # CurveRegistry
        errors.py          # CurveNotFoundError, ExtrapolationError, etc.
```

The market data engine has **no dependency** on the pricing engine. The pricing engine depends on the market data engine via the `DiscountCurve` interface.