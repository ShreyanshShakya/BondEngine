# BondForge – Pricing Mathematics Specification

**Version:** 1.2.1  
**Status:** Pricing and curve-origin specifications updated; BF-06 yield-solver contract specified; BF-07 currency precision registry implemented and CI-verified in PR #17; pricing, curve, and yield-solver runtime validation pending. See [validation status](09_validation_status.md).  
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

# Currency minor units are defined only by the canonical JSON-backed registry in §1.3.
# Do not maintain a second currency-decimal dictionary here.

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

### 1.3 Canonical Currency Precision Registry

There is exactly one currency-to-minor-unit lookup mechanism in v1.2.1: `CurrencyPrecisionRegistry`. The baseline and overlay loaders each return a mapping of normalized three-letter currency code to integer minor-unit exponent. All bond pricing, accrued-interest, cash-flow and market-data monetary rounding uses this registry. A second hard-coded mapping such as `CURRENCY_DECIMALS` is prohibited.

**Default data source and packaged resource:**

- The bundled default data asset is `bondforge/resources/currency_precision.json`.
- Its ISO baseline is derived from **SIX List One: Current Currency & Funds**, maintained by SIX Financial Information AG as the ISO 4217 Maintenance Agency.
- Include current ISO 4217 currency designations only. Do not include withdrawn/historical designations, List One rows marked as fund codes, precious-metal codes, test codes, or List Two fund registrations as bond-denomination currencies.
- Include only entries with a numeric ISO minor-unit exponent and copy that exponent exactly. The supported numeric range is 0 through 4. Entries with no applicable numeric exponent are not supported as bond-denomination currencies.
- Validate the entire bundled baseline and every overlay entry at load time. Do not infer missing values and do not default an unsupported code to 2.
- The bundled file records the source list, source revision/effective date and retrieval date so a registry update is reviewable and reproducible. It is a pinned application resource; the application does not fetch ISO data at runtime.

SIX's ISO 4217 maintenance page identifies SIX as the maintenance agency and publishes List One as the current currency-and-funds source: [SIX Financial Data Standards](https://www.six-group.com/en/products-services/financial-information/market-reference-data/data-standards.html).

**Bundled JSON shape (abbreviated):**

```json
{
  "schema_version": 1,
  "source": {
    "standard": "ISO 4217",
    "maintenance_agency": "SIX Financial Information AG",
    "list": "List One: Current Currency & Funds",
    "source_revision_date": "YYYY-MM-DD",
    "retrieved_date": "YYYY-MM-DD"
  },
  "currencies": {
    "USD": {"minor_units": 2},
    "JPY": {"minor_units": 0},
    "KWD": {"minor_units": 3}
  }
}
```

The abbreviated example is not the entire default registry. The packaged JSON must contain the complete supported current-currency baseline from the pinned source revision.

**Optional deployment override JSON:**

The environment variable `BONDFORGE_CURRENCY_PRECISION_CONFIG` may point to an absolute path to an additional JSON file. The file is an overlay, not a replacement: entries not mentioned in the overlay retain their bundled ISO values; an explicitly supplied code overrides that code's bundled value.

```json
{
  "schema_version": 1,
  "source": "deployment override",
  "currencies": {
    "USD": {"minor_units": 2},
    "XTS": {"minor_units": 2},
    "KWD": {"minor_units": 3}
  }
}
```

- Each override code must match `^[A-Z]{3}$`; each `minor_units` value must be an integer from 0 through 4 (booleans, strings, floats, negative values and values above 4 are invalid).
- An override may add an explicitly configured non-ISO/private-use code (including a test-only code in a test environment) or override an ISO exponent. Such an entry is an operator-supplied configuration, not an ISO default.
- An override that changes a bundled ISO exponent must be reported in startup diagnostics so the effective precision change is auditable; it must never be an implicit or silent substitution.
- The override file must be readable and valid at application startup. If the environment variable is set but the file is missing, unreadable, malformed, or invalid, startup fails with a configuration error. Do not silently fall back to the bundled registry.
- If the environment variable is unset, load only the bundled ISO baseline.
- Load and validate configuration once at startup, then expose an immutable registry snapshot. Configuration changes require an application restart; there is no per-request file reload or mutable runtime registration in v1.2.1.

**Precedence:** bundled ISO baseline → environment-selected JSON overlay. The overlay wins for a code it explicitly contains. There is no third hard-coded mapping and no request-level precision override.

**Currency code normalization and lookup:**

1. Accept a string containing exactly three ASCII letters, optionally surrounded by whitespace.
2. Trim surrounding whitespace and normalize to uppercase before validation or lookup. For example, lowercase usd with surrounding spaces normalizes to USD.
3. Look up the normalized code in the loaded registry.
4. If no entry exists, reject with `UnsupportedCurrencyError` / API error `UNSUPPORTED_CURRENCY`. Historical, unknown, and unconfigured codes are not assigned a guessed precision.
5. If an entry exists, its `minor_units` value must be an integer from 0 through 4. Otherwise reject the registry entry as invalid configuration.
6. A currency code explicitly present in the registry may have 0 minor units; zero is not a missing value.

**Registry contract:**

```python
class CurrencyPrecisionRegistry:
    def __init__(self, bundled_json, override_json=None):
        entries = load_iso_currency_entries(bundled_json)
        if override_json is not None:
            entries.update(load_validated_currency_overrides(override_json))
        self._entries = MappingProxyType(entries)  # immutable after startup

    def normalize_code(self, currency: str) -> str:
        if not isinstance(currency, str):
            raise InvalidCurrencyError("Currency must be a three-letter code")
        code = currency.strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", code, flags=re.ASCII):
            raise InvalidCurrencyError("Currency must be a three-letter ASCII code")
        return code

    @property
    def entries(self):
        return self._entries

    def get(self, currency: str) -> int:
        code = self.normalize_code(currency)
        if code not in self._entries:
            raise UnsupportedCurrencyError(f"Unsupported currency: {code}")
        return self._entries[code]

def load_default_currency_registry(override_path=None) -> CurrencyPrecisionRegistry:
    if override_path is None and "BONDFORGE_CURRENCY_PRECISION_CONFIG" in os.environ:
        configured_path = os.environ["BONDFORGE_CURRENCY_PRECISION_CONFIG"]
        if not configured_path:
            raise CurrencyPrecisionConfigError("Currency precision config path is empty")
        override_path = Path(configured_path)

    override_json = None
    if override_path is not None:
        path = Path(override_path)
        if not path.is_absolute() or not path.is_file() or not os.access(path, os.R_OK):
            raise CurrencyPrecisionConfigError("Currency precision override must be an absolute, readable file")
        override_json = load_json(path)  # Invalid JSON or schema fails startup; no fallback.

    return CurrencyPrecisionRegistry(
        bundled_json=package_resource("currency_precision.json"),
        override_json=override_json,
    )

# Construct once in the application startup lifecycle, never per request.
DEFAULT_CURRENCY_REGISTRY = load_default_currency_registry()

def normalize_currency_code(value: str) -> str:
    return DEFAULT_CURRENCY_REGISTRY.normalize_code(value)
```

**Monetary rounding:**

```python
def round_monetary(
    amount: Decimal,
    currency: str,
    registry: CurrencyPrecisionRegistry = DEFAULT_CURRENCY_REGISTRY,
) -> Decimal:
    if not amount.is_finite():
        raise ValueError("Monetary amount must be finite")
    places = registry.get(currency)
    quantizer = Decimal("1").scaleb(-places)
    return amount.quantize(quantizer, rounding=ROUND_HALF_UP)
```

The registry is constructed once during application startup and exposed as the immutable `DEFAULT_CURRENCY_REGISTRY` snapshot injected into request validation and pricing services. A module-level helper `normalize_currency_code(value)` delegates to that snapshot's `normalize_code(value)` method. The registry is passed consistently to `round_monetary`, price finalization, accrued-interest rounding, cash-flow presentation and other monetary-output formatting. An unknown code must never silently use two decimal places.

### 1.4 Rounding Sequence for Price Consistency (Critical)

**To maintain `P_dirty = P_clean + AI` exactly in reported values:**

```python
def finalize_prices(dirty: Decimal, clean: Decimal, ai: Decimal, currency: str) -> Tuple[Decimal, Decimal, Decimal]:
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

**Currency support:** The supported currency set and minor-unit exponents are determined by the bundled ISO 4217 registry plus the optional startup JSON overlay in §1.3. There is no implicit default currency and no fallback precision for unknown codes.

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
| PRICE-10 | Output rounding: currency-defined decimals | USD: 102.456789 → 102.46 |
| PRICE-11 | Negative yield support (y > -m) | y = -0.005 with semi-annual works |
| PRICE-12 | Yield domain validation | y ≤ -m rejected with clear error |
| PRICE-13 | Deterministic repeated execution | Bitwise identical outputs |
| PRICE-14 | Parallel = sequential | Within batch parity tolerances |
| PRICE-15 | Curve-based = yield-based (flat curve) | Same results when curve is flat |
| PRICE-16 | QuantLib price comparison passes | All conventions within tolerance |
| PRICE-17 | Curve discount factors are normalized from valuation date to settlement date | Explicit non-zero settlement-origin denominator test; `S=V` and `T=S` boundary tests |
| PRICE-18 | All reported monetary values use the shared currency precision registry | USD/KWD/JPY half-up rounding, case normalization and unknown-code rejection |