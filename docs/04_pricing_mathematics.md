# BondForge – Pricing Mathematics Specification

**Version:** 1.2.1  
**Status:** BF-04 Curve Discount-Factor Normalization Specified; Validation Pending  
**Phase:** 1 – Financial Specification Hardening and Validation

---

## 1. Numerical Precision Policy

### 1.1 Hybrid Precision Model

| Component | Representation | Rationale |
|-----------|----------------|-----------|
| Input monetary values | `Decimal` (28 digits) | Exact representation of currency |
| Input rates/yields | `Decimal` (28 digits) | Exact representation of percentages |
| Core PV calculations | `float64` (NumPy) | Vectorized performance |
| Duration/Convexity | `float64` | Numerical differentiation stability |
| Yield solver | `float64` | Root-finding convergence |
| Batch processing | `float64` (NumPy arrays) | SIMD optimization |
| Output monetary values | `Decimal` (rounded) | Financial reporting accuracy |
| Final rounding | `ROUND_HALF_UP`, currency-defined decimals | Standard currency practice |

### 1.2 Precision Constants

```python
# Decimal context
FINANCIAL_PRECISION = 28
ROUNDING_MODE = ROUND_HALF_UP

# Currency precision: ISO 4217 minor units (default 2 for USD, EUR, GBP)
CURRENCY_DECIMALS = {"USD": 2, "EUR": 2, "GBP": 2, "JPY": 0}

# Yield-solver tolerances and deterministic search limits
YIELD_ABSOLUTE_TOLERANCE = 1e-10       # Yield-space absolute tolerance
YIELD_RELATIVE_TOLERANCE = 1e-12       # Yield-space relative tolerance
MAX_SOLVER_ITERATIONS = 100            # Default shared Newton + Brent + bisection budget
MAX_NEWTON_STEPS = 20
MAX_BRACKET_EXPANSIONS = 20
PERIODIC_YIELD_LOWER_EPSILON = 1e-10   # Operational lower bound: -m + epsilon
MAX_YIELD_SEARCH = 10.0                # Periodic upper bound
CONTINUOUS_YIELD_SEARCH_LOWER = -10.0
CONTINUOUS_YIELD_SEARCH_UPPER = 10.0

# Price residual tolerances (separate from yield-space tolerances)
PRICE_ABSOLUTE_TOLERANCE = 1e-8
PRICE_RELATIVE_TOLERANCE = 1e-10

# Batch/Parallel parity tolerances (wider than sequential)
BATCH_PARITY_ABS_TOL = 1e-10
BATCH_PARITY_REL_TOL = 1e-12
```

### 1.3 Currency Precision Registry

```python
# Default mapping (ISO 4217 minor units)
DEFAULT_CURRENCY_DECIMALS = {
    "USD": 2, "EUR": 2, "GBP": 2, "JPY": 0,
    "CHF": 2, "CAD": 2, "AUD": 2, "CNY": 2,
    "HKD": 2, "SGD": 2, "SEK": 2, "NOK": 2,
    "DKK": 2, "MXN": 2, "KRW": 0, "INR": 2,
    # ... extensible
}

class CurrencyPrecisionRegistry:
    def __init__(self, custom: Optional[Dict[str, int]] = None):
        self._precision = {**DEFAULT_CURRENCY_DECIMALS, **(custom or {})}
        # Normalize all keys to uppercase
        self._precision = {k.upper(): v for k, v in self._precision.items()}
    
    def get(self, currency: str) -> int:
        ccy = currency.upper()
        if ccy not in self._precision:
            raise ValueError(f"No precision defined for currency: {currency}")
        return self._precision[ccy]
    
    def register(self, currency: str, decimals: int) -> None:
        if decimals < 0:
            raise ValueError("Precision must be non-negative")
        self._precision[currency.upper()] = decimals

# Global default registry
DEFAULT_REGISTRY = CurrencyPrecisionRegistry()

# Usage in round_monetary:
def round_monetary(d: Decimal, currency: str, registry: Optional[CurrencyPrecisionRegistry] = None) -> Decimal:
    reg = registry or DEFAULT_REGISTRY
    places = reg.get(currency)
    quantizer = Decimal('0.1') ** places
    return d.quantize(quantizer, rounding=ROUND_HALF_UP)
```

**Validation Requirement:** Bond input currency must have defined precision in registry (default or custom). Currency codes normalized to uppercase.

### 1.4 Rounding Sequence for Price Consistency (Critical)

**To maintain `P_dirty = P_clean + AI` exactly in reported values:**

```python
def finalize_prices(dirty: Decimal, clean: Decimal, ai: Decimal, currency: str = "USD") -> Tuple[Decimal, Decimal, Decimal]:
    """
    Rounding sequence that preserves accounting identity.
    
    Strategy: Round dirty_price and accrued_interest independently,
    then compute clean_price = dirty_price - accrued_interest.
    This ensures the identity holds exactly in reported values.
    """
    dirty_rounded = round_monetary(dirty, currency)
    ai_rounded = round_monetary(ai, currency)
    clean_rounded = dirty_rounded - ai_rounded  # Exact, no additional rounding
    
    return clean_rounded, dirty_rounded, ai_rounded
```

**Why this order:** 
- Dirty price is the fundamental present value (sum of discounted cash flows)
- Accrued interest is a separate calculation (proportional coupon accrual)
- Clean price is a derived quantity (dirty - accrued)
- Rounding the two independent quantities and deriving the third guarantees the accounting identity holds in reported values

**Currency support:** v1.2.1 supports USD (2 decimals), EUR (2), GBP (2), JPY (0). The `CURRENCY_DECIMALS` mapping is extensible.

---

## 2. Coupon Calculation

### 2.1 Regular Coupon Period

```
Coupon_Amount = Face_Value × Coupon_Rate × Year_Fraction
```

Where `Year_Fraction = day_count_fraction(accrual_start, accrual_end, day_count_convention)`

### 2.2 Stub Period Coupons

- **Short/Long first coupon:** Use actual accrual period (issue_date to first_coupon_date)
- **Short/Long last coupon:** Use actual accrual period (last_coupon_date to maturity_date)
- **Formula identical:** `Face_Value × Coupon_Rate × Year_Fraction(actual_accrual_period)`

### 2.3 Zero-Coupon Bonds

```
Coupon_Amount = 0 for all periods
Principal paid only at maturity
```

---

## 3. Discount Factors

### 3.1 Periodic Compounding

For compounding frequency `m` (independent of coupon frequency):

```
DF(t) = (1 + y/m)^(-m × t)
```

Where:
- `y` = annual yield (decimal)
- `m` = compounding periods per year ∈ {1, 2, 4, 12}
- `t` = year fraction from settlement to cash flow (per bond day-count convention)

These periodic and continuous formulas define yield-based discounting. Curve-based pricing uses valuation-date discount factors normalized to settlement as specified in §4.4; an absolute curve discount factor must not be applied directly to a cash flow priced from a later settlement date.

### 3.2 Continuous Compounding

```
DF(t) = exp(-y × t)
```

### 3.3 Compounding Frequency Mapping

| Compounding Code | `m` | Formula |
|------------------|-----|---------|
| `ANNUAL` | 1 | (1 + y)^(-t) |
| `SEMIANNUAL` | 2 | (1 + y/2)^(-2t) |
| `QUARTERLY` | 4 | (1 + y/4)^(-4t) |
| `MONTHLY` | 12 | (1 + y/12)^(-12t) |
| `CONTINUOUS` | ∞ | exp(-y × t) |

**Rule:** Compounding frequency ≠ Coupon frequency. They are specified independently.

### 3.4 Valid Yield Domain

| Compounding | Valid Domain |
|-------------|--------------|
| Periodic (m) | y > -m |
| Continuous | y ∈ ℝ |

---

## 4. Canonical Pricing Pipeline

### 4.1 Single Sequence (All Pricing Functions Use This)

```
1. Validate bond and pricing inputs
2. Generate contractual schedule (§03_schedule_specification)
3. Generate adjusted payment schedule
4. Calculate coupon amounts using contractual accrual dates
5. Determine settlement-specific cash-flow eligibility (§03 §7)
6. Calculate settlement-to-payment year fractions
7. Calculate discount factors
8. Calculate dirty price
9. Calculate accrued interest
10. Calculate clean price
11. Apply output rounding (§1.4)
```

### 4.2 Cash Flow Eligibility (Ex-Coupon Integration)

**The buyer's eligible cash flows depend on settlement date relative to ex-coupon periods:**

```python
def get_eligible_cashflows(schedule: CouponSchedule, settlement_date: date) -> List[EligibleCashFlow]:
    """
    Returns cash flows the BUYER is entitled to receive.
    Excludes coupons where settlement is in ex-coupon period.
    Principal at maturity is ALWAYS paid to buyer.
    """
    eligible = []
    for period in schedule.adjusted_periods:
        ex_date = period.ex_coupon_date
        coupon_eligible = not (ex_date is not None and settlement_date >= ex_date)
        
        # Cash flows with payment date before settlement are already paid
        if period.adjusted_payment_date < settlement_date:
            continue
            
        amount = period.coupon_amount if coupon_eligible else Decimal("0")
        if period.is_final:
            amount += period.face_value  # Principal always eligible
            
        eligible.append(EligibleCashFlow(
            period=period.period_index,
            payment_date=period.adjusted_payment_date,
            amount=amount,
            year_fraction=period.contractual_period.year_fraction,
            coupon_excluded=not coupon_eligible
        ))
    return eligible
```

### 4.3 Present Value (Dirty Price) – Yield-Based

```
P_dirty = Σ(CF_i.amount × DF(t_i))  for i = 1 to N_eligible
```

Where:
- `CF_i.amount` = Eligible cash flow amount (from §4.2)
- `t_i` = Year fraction from settlement to cash flow i (using bond's day-count convention)
- `DF(t_i)` = Discount factor per §3
- `N_eligible` = Number of eligible cash flows

### 4.4 Present Value – Curve-Based (Market Data Engine)

For `CURVE_BASED` pricing mode (§08_market_data_specification), curve nodes and interpolated discount factors are measured from the curve valuation date `V`, not from the bond settlement date `S`.

For every eligible cash flow with payment date `T_i`, calculate:

```
t_S  = year_fraction(V, S, curve.day_count)
t_Ti = year_fraction(V, T_i, curve.day_count)

DF_V(S)  = curve.discount_factor(t_S)
DF_V(T_i) = curve.discount_factor(t_Ti)

DF_S(T_i) = DF_V(T_i) / DF_V(S)

P_dirty = Σ(CF_i.amount × DF_S(T_i))
```

Where:
- `V` = curve valuation date.
- `S` = settlement date.
- `T_i` = eligible cash-flow payment date.
- `DF_V(X)` = discount factor from valuation date `V` to date `X`, obtained using the curve's time origin and day-count convention.
- `DF_S(T_i)` = discount factor from settlement date `S` to payment date `T_i`.

**Required normalization and domain rules:**
- `settlement_date < curve.valuation_date` is rejected; pre-valuation settlement is unsupported.
- The curve has an implicit valuation-date origin anchor: `DF_V(V) = DF(0) = 1`. This anchor is part of the curve's mathematical definition and is not an additional market quote.
- `DF_V(S)` must be finite and strictly positive before division. Invalid or non-finite interpolated values are rejected; do not clamp or silently substitute a value.
- Eligible cash flows have `T_i >= S`. When `T_i = S`, the relative discount factor is exactly `1`.
- When `S = V`, the denominator is `1`, so the relative factor reduces to the valuation-date curve discount factor: `DF_S(T_i) = DF_V(T_i)`.

Using `DF_V(T_i)` directly when `S > V` over-discounts the cash flow because it discounts from `V`, not from the pricing settlement date. The ratio above converts the curve's valuation-date discount factors into settlement-to-payment discount factors.

---

## 5. Accrued Interest

### 5.1 Standard Calculation (Non-Ex-Coupon)

```
AI = Coupon_Amount × (Accrued_Year_Fraction / Full_Coupon_Period_Year_Fraction)
```

Where:
- `Accrued_Year_Fraction` = day_count_fraction(last_coupon_date, settlement_date)
- `Full_Coupon_Period_Year_Fraction` = day_count_fraction(last_coupon_date, next_coupon_date)

### 5.2 Ex-Coupon Period (Negative AI)

```
If settlement_date ≥ ex_coupon_date:
    AI = -Coupon_Amount × (
        year_fraction(settlement_date, payment_date, day_count)
        / full_period_year_fraction
    )
Else:
    AI = Standard formula above
```

**Key correction from v1.1:** Uses actual `settlement_date` (not `ex_coupon_date`) for the negative AI numerator.

### 5.3 Settlement on Coupon Date

| Settlement Date | AI |
|-----------------|-----|
| Regular coupon date (non-ex) | 0 |
| Ex-coupon date or later | Negative (per §5.2) |
| Between coupons | Standard positive AI |

---

## 6. Clean Price

```
P_clean = P_dirty - AI
```

**Invariant:** `P_dirty = P_clean + AI` (exactly, after rounding sequence in §1.4)

---

## 7. Zero-Coupon Bond Pricing

### 7.1 Single Cash Flow

For yield-based pricing:

```
P = Face_Value × DF_yield(year_fraction(S, T, bond.day_count))
```

For curve-based pricing, where the curve is anchored at valuation date `V`:

```
P = Face_Value × [DF_V(T) / DF_V(S)]
```

Here `S` is settlement date and `T` is maturity/payment date. The curve-based expression must use the same settlement normalization as §4.4.

### 7.2 Compounding Options

| Compounding | Formula |
|-------------|---------|
| Annual | `F / (1 + y)^t` |
| Periodic (m) | `F / (1 + y/m)^(m×t)` |
| Continuous | `F × exp(-y × t)` |

---

## 8. Pricing Function Signatures

```python
def price_bond(
    bond: Bond,
    settlement_date: date,
    yield_rate: Decimal,
    compounding: CompoundingFrequency,
    *,
    ex_coupon_days: int = 0,
    pricing_mode: PricingMode = PricingMode.YIELD_BASED,
    discount_curve: Optional[DiscountCurve] = None
) -> PricingResult:
    """
    Returns:
        clean_price: Decimal
        dirty_price: Decimal
        accrued_interest: Decimal
        cash_flows: List[CashFlow]  # Eligible CFs only (audit trail)
    """
```

```python
def price_bonds_batch(
    bonds: List[Bond],
    settlement_dates: List[date],
    yields: List[Decimal],
    compounding: CompoundingFrequency,
    *,
    ex_coupon_days: int = 0
) -> List[PricingResult]:
    """
    Vectorized implementation using NumPy.
    Must produce results within BATCH_PARITY tolerances of sequential pricing.
    """
```

---

## 9. Numerical Consistency Rules

### 9.1 Deterministic Execution (INV-01)

- **Identical inputs + identical environment** → **bitwise identical outputs**
- No non-deterministic operations: no random seeds, no thread-dependent ordering, no hash randomization effects
- Environment includes: Python version, NumPy version, OS, hardware (for float64)
- Set `PYTHONHASHSEED=0` for multiprocessing reproducibility

### 9.2 Batch Parity (INV-08)

- `batch_price(x_i) ≈ sequential_price(x_i)` within `BATCH_PARITY_ABS_TOL` / `BATCH_PARITY_REL_TOL`
- Use explicit reduction order in NumPy (e.g., `np.sum(..., axis=0)` with sorted indices)
- Avoid `np.sum` on unsorted arrays where order affects rounding

### 9.3 Parallel Parity (INV-09)

- `parallel_price(x) ≈ sequential_price(x)` within batch parity tolerances
- Use deterministic parallel frameworks (e.g., `joblib` with fixed `prefer="threads"` or process pool with fixed chunking)

### 9.4 Input Isolation (INV-10)

- One invalid bond cannot corrupt other calculations
- Batch processing must catch per-bond errors and return partial results with error status
- No shared mutable state between bond calculations

---

## 10. Acceptance Criteria

| ID | Requirement | Test |
|----|-------------|------|
| PRICE-01 | Dirty = Clean + Accrued Interest | Exact equality after rounding sequence |
| PRICE-02 | Zero-coupon: no intermediate coupons | All CF_i = 0 except final |
| PRICE-03 | Price monotonic in yield | Higher yield → lower price (positive CFs) |
| PRICE-04 | Batch = sequential results | Within `BATCH_PARITY` tolerances |
| PRICE-05 | Continuous vs periodic compounding | Cross-verify with known formulas |
| PRICE-06 | Ex-coupon produces negative AI | Settlement in ex-period → AI < 0 |
| PRICE-07 | Ex-coupon excludes coupon from CFs | Eligible CFs skip ex-coupon period |
| PRICE-08 | Ex-coupon does NOT exclude principal | Final principal always eligible |
| PRICE-09 | ACT/ACT ICMA uses reference period | Coupon period year fraction in denominator |
| PRICE-09 | Output rounding: currency-defined decimals | USD: 102.456789 → 102.46 |
| PRICE-10 | Negative yield support (y > -m) | y = -0.005 with semi-annual works |
| PRICE-10 | Yield domain validation | y ≤ -m rejected with clear error |
| PRICE-11 | Deterministic repeated execution | Bitwise identical outputs |
| PRICE-12 | Parallel = sequential | Within batch parity tolerances |
| PRICE-13 | Curve-based = yield-based (flat curve) | Same results when curve is flat |
| PRICE-15 | Curve discount factors are normalized from valuation date to settlement date | Explicit non-zero settlement-origin denominator test; `S=V` and `T=S` boundary tests |
| PRICE-14 | QuantLib price comparison passes | All conventions within tolerance |