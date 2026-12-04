# BondForge – Market Data Engine Specification

**Version:** 1.2.1  
**Status:** BF-04 Curve Time-Origin and Settlement Normalization Specified; Validation Pending  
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

## 2. Curve Data Model

### 2.1 Curve Identity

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

### 2.2 Curve Nodes

```python
@dataclass
class CurveNode:
    tenor: str                 # Tenor string (e.g., "1M", "3M", "1Y", "5Y")
    value: Decimal             # Rate or discount factor value
    # Derived fields (computed on curve build):
    pillar_date: date          # Valuation date + tenor
    time_to_pillar: float      # Year fraction from valuation_date using curve.day_count
```

### 2.3 Complete Curve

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
        short-end boundary rule in §2.3. No extrapolation beyond max_pillar.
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
- `FLAT_FORWARD`: use the initial forward rate implied by the origin DF of `1.0` and the first market DF node, held constant from `t=0` to that first pillar. For first-pillar time `t_1` and DF `DF_1`, compute `f_0 = -ln(DF_1)/t_1` for continuous compounding, or `f_0 = m × (DF_1^(-1/(m×t_1)) - 1)` for periodic compounding. Then calculate the short-end DF using the corresponding flat-forward formula in §4.3.
- All short-end results must remain finite and strictly positive. Invalid values raise `INTERPOLATION_FAILURE`; no clamping is permitted.

---

## 3. Curve Building

### 3.1 Zero Rate Curve → Discount Factors

For periodic compounding:
```
DF(t) = (1 + r/m)^(-m × t)
```

For continuous compounding:
```
DF(t) = exp(-r × t)
```

Where `r` is the zero rate from the curve node.

### 3.2 Discount Factor Curve

Direct use of supplied discount factors. No conversion needed.

### 3.3 Node Processing Pipeline

```
1. Parse tenor strings → pillar dates
2. Calculate time_to_pillar using curve's day_count convention
3. Convert rates to discount factors (if ZERO_RATES)
4. Sort by time_to_pillar
5. Validate (see §5)
6. Build interpolation structures
7. Compute derived forward rates
8. Store in curve registry
```

---

## 4. Curve Validation

### 4.1 Structural Validation

| Check | Error Code | Description |
|-------|------------|-------------|
| Minimum nodes | `INSUFFICIENT_NODES` | At least 2 nodes required |
| Unique tenors | `DUPLICATE_TENOR` | No duplicate tenor strings |
| Ordered pillars | `UNORDERED_PILLARS` | Pillars must be strictly increasing |
| Positive tenors | `NON_POSITIVE_TENOR` | All tenors > 0 |
| Valid values | `INVALID_VALUE` | Finite, reasonable values |
| Currency match | `CURRENCY_MISMATCH` | All curves same currency |
| Valuation date | `STALE_VALUATION` | Curve date ≤ settlement date |

### 4.2 Financial Validation

| Check | Error Code | Description |
|-------|------------|-------------|
| Positive DFs | `NON_POSITIVE_DF` | All discount factors > 0 |
| Finite DFs | `NON_FINITE_DF` | All DFs must be finite |
| Strictly increasing time | `UNORDERED_PILLARS` | Pillar times strictly increasing |
| Valid values | `INVALID_VALUE` | Finite, reasonable values |
| Minimum pillars | `INSUFFICIENT_NODES` | At least 2 nodes required |
| Currency match | `CURRENCY_MISMATCH` | All curves same currency |
| Valuation date | `STALE_VALUATION` | Curve date ≤ settlement date |
| Valid compounding | `INVALID_COMPOUNDING` | Required for rate-based curves |
| Interpolation support | `UNSUPPORTED_INTERPOLATION` | Method supported for curve type |

**Negative rate handling:** Curves with negative rates are NOT rejected by the basic validation. The following bounds apply per compounding convention:

| Compounding | Zero Rate Bound | Forward Rate Bound |
|-------------|-----------------|-------------------|
| Continuous | `r > -∞` | `f > -∞` |
| Periodic (m) | `r > -m` | `f > -m` |
| Simple | `r > -1/t` | `f > -1/τ` |

**Interpolation Method Requirements for Negative Rates:**

| Method | Negative Rate Support | Requirements |
|--------|----------------------|--------------|
| `LINEAR_ZERO` | ✅ Full | Zero rates interpolated linearly; DFs computed from rates; requires `r > -m` for periodic |
| `LOG_LINEAR_DF` | ✅ Preferred | Log-linear on DFs; naturally preserves DF > 0; works for all negative rates |
| `LINEAR_DF` | ❌ **Prohibited** | Can produce DF ≤ 0 for steep negative curves; **rejection required, no clamping** |
| `FLAT_FORWARD` | ✅ Full | Forward rates held constant; preserves sign; works if forward > -m |
| `CUBIC_SPLINE` | ⚠️ Caution | May overshoot; requires validation that all DFs > 0 in interval |

**Critical Rule:** Invalid interpolated discount factors (DF ≤ 0, NaN, infinite) **must be rejected with `INTERPOLATION_FAILURE`**. Clamping or silent correction is not permitted.

**Arbitrage Validation (Optional/Configurable):**
- For positive-rate curves: DFs must be non-increasing (DF(t_i) ≥ DF(t_j) for t_i < t_j)
- For negative-rate curves: No monotonicity requirement
- Forward rates must satisfy convention-specific bounds (e.g., f > -m for periodic)
- Document limitations of each interpolation method under negative-rate conditions

### 4.3 Validation Result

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

---

## 4. Interpolation Methods

### 4.1 Supported Methods

| Method | Code | Applicable To | Description |
|--------|------|---------------|-------------|
| Linear Zero | `LINEAR_ZERO` | Zero rates, DFs | Linear interpolation on zero rates |
| Linear Discount | `LINEAR_DF` | Discount factors | Linear interpolation on DFs |
| Log-Linear DF | `LOG_LINEAR_DF` | Discount factors | Log-linear on DFs (ensures positive) |
| Cubic Spline | `CUBIC_SPLINE` | Zero rates | C² continuous on zero rates |
| Flat Forward | `FLAT_FORWARD` | Forward rates | Piecewise constant forwards |

### 4.2 Extrapolation Behavior

**No silent extrapolation.** The supported interpolation domain starts at the implicit valuation-date anchor and ends at the last market pillar. Queries after the maximum market pillar raise an error. Positive times before the first quoted pillar use the short-end boundary rule in §2.3.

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

### 4.3 Interpolation Formulas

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

## 5. Curve Registry

### 5.1 In-Memory Registry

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

### 5.2 Persistence (Future)

- Redis/DB backend for production
- Versioned curve storage
- Audit trail of curve changes

---

## 6. Pricing Integration

### 6.1 Curve-Based Pricing Mode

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


### 6.2 Consistency Requirements

| Aspect | Requirement |
|--------|-------------|
| Cash flow eligibility | Identical to yield-based pricing (ex-coupon rules) |
| Settlement date | Same for both modes; must satisfy `settlement_date ≥ curve.valuation_date`; pre-valuation settlement is rejected before discount-factor lookup |
| Accrued interest | Uses bond's day_count (not curve's) |
| Rounding | Same rounding sequence (§04 §1.4) |
| Ex-coupon treatment | Identical |

**Pre-valuation Settlement Policy:** Settlement dates before the curve valuation date are **rejected** with a `ValueError("Settlement date before curve valuation date not supported")`. This is a runtime check after resolving the curve from the registry; the request schema alone does not know the selected curve's valuation date.

### 6.3 Flat Curve Equivalence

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

## 7. API Schemas

See `06_api_schema.md` for complete Pydantic models:
- `DiscountCurveInput` / `YieldCurveInput`
- `CurveNodeInput`
- `MarketDataInput`
- `CurvePricingRequest` / `CurvePricingResponse`
- `CurveValidationResult`

---

## 7. Reference Validation (QuantLib)

### 7.1 Curve Construction Mapping

| BondForge | QuantLib |
|-----------|----------|
| `LINEAR_ZERO` | `ZeroCurve(..., Linear())` |
| `LOG_LINEAR_DF` | `DiscountCurve(..., LogLinear())` |
| `FLAT_FORWARD` | `ForwardCurve(..., FlatForward())` |
| `CUBIC_SPLINE` | `ZeroCurve(..., Cubic())` |

### 7.2 Validation Test Cases

For each interpolation method:
1. Build curve in BondForge and QuantLib with same nodes
2. Query DF at multiple time points (including between nodes)
3. Compare within tolerance: `|DF_bondforge - DF_quantlib| < 1e-10`

### 7.3 Edge Cases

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

## 8. Acceptance Criteria

| ID | Requirement | Test |
|----|-------------|------|
| MKT-01 | Zero rate curve builds correct DFs | Compare against QuantLib |
| MKT-02 | Discount factor curve returns correct DFs | Direct comparison |
| MKT-03 | Interpolation methods produce expected DFs | QuantLib cross-validation |
| MKT-04 | Extrapolation raises explicit error | Test beyond max pillar |
| MKT-05 | Curve validation rejects invalid curves | All error codes triggered |
| MKT-06 | Negative rate curves accepted | Arbitrage check passes |
| MKT-07 | Curve-based pricing = yield-based (flat curve) | Equivalence test |
| MKT-08 | Cash flow eligibility identical across modes | Ex-coupon test |
| MKT-09 | Curve registry supports CRUD operations | Add, get, remove, list |
| MKT-10 | Curve traceability in pricing response | discount_curve_id present |
| MKT-11 | Curve discount factors are normalized from valuation date to settlement date | Non-zero settlement-origin test plus `S=V`, `T=S`, and pre-valuation rejection boundaries |

---

## 9. Implementation Architecture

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