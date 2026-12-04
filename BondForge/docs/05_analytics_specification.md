# BondForge – Advanced Analytics Specification

**Version:** 1.2.1  
**Status:** Reference Validated (Review 5.1 Corrected)  
**Phase:** 1 – Financial Specification Hardening and Validation

---

## 1. Yield to Maturity (YTM) Solver

### 1.1 Problem Definition

Find `y` such that:
```
P_dirty(y) - P_market = 0
```
Where `P_market` is the observed dirty price (clean + accrued).

### 1.2 Algorithm: Safeguarded Newton-Raphson with Bisection Fallback

```python
def solve_yield(
    bond: Bond,
    settlement_date: date,
    market_dirty_price: Decimal,
    compounding: CompoundingFrequency,
    *,
    initial_guess: Optional[float] = None,
    abs_tol: float = 1e-10,
    rel_tol: float = 1e-12,
    max_iter: int = 100
) -> YieldResult:
```

#### 1.2.1 Initial Guess

If not provided, use **approximate yield formula**:

```
y₀ ≈ (C + (F - P) / T) / ((F + P) / 2)
```

Where:
- `C` = Annual coupon amount (`Face_Value × Coupon_Rate`)
- `F` = Face value
- `P` = Market dirty price
- `T` = Approximate years to maturity (Actual/365 from settlement to maturity)

**For zero-coupon bonds:** `y₀ = (F/P)^(1/T) - 1` (annual compounding equivalent)

**Domain validation:** Reject externally supplied initial guesses outside valid yield domain (`y ≤ -m` for periodic compounding). Generate valid internal guesses automatically.

#### 1.2.2 Newton-Raphson Iteration (Corrected Derivative)

```
y_{n+1} = y_n - f(y_n) / f'(y_n)

Where:
f(y) = P_dirty(y) - P_market
f'(y) = -Modified_Duration(y) × P_dirty(y)          [Periodic compounding]
f'(y) = -Macaulay_Duration(y) × P_dirty(y)          [Continuous compounding]
```

**Derivation for periodic compounding:**
```
P = Σ CF_i × (1 + y/m)^(-m × t_i)
dP/dy = Σ CF_i × (-m × t_i) × (1 + y/m)^(-m × t_i - 1) × (1/m)
      = -Σ CF_i × t_i × (1 + y/m)^(-m × t_i) / (1 + y/m)
      = -P × Σ [t_i × PV(CF_i) / P] / (1 + y/m)
      = -P × MacD / (1 + y/m)
      = -P × ModD
```

**For continuous compounding:**
```
P = Σ CF_i × exp(-y × t_i)
dP/dy = -Σ CF_i × t_i × exp(-y × t_i)
      = -P × MacD
```

**Critical:** The derivative does NOT include an extra `(1 + y/m)` denominator. The v1.1 specification had `f'(y) = -ModD × P / (1 + y/m)` which was incorrect.

#### 1.2.3 Safeguards

| Safeguard | Threshold | Action |
|-----------|-----------|--------|
| Derivative near zero | `|f'(y)| < 1e-14` | Switch to bisection |
| Iteration diverges | `|y_{n+1} - y_n|` increasing | Bracket and bisect |
| Yield outside domain | `y ≤ -m` (periodic) | Clamp to `(-m + ε, max_yield)` |
| Max iterations reached | `n ≥ max_iter` | Return best estimate + `MAX_ITER` status |

#### 1.2.4 Bracketed Fallback (Bisection)

```
1. Find bracket [y_low, y_high] where f(y_low) × f(y_high) < 0
   - Start from initial guess ± 1%
   - Expand exponentially toward domain boundaries until sign change or domain boundary
   - Maximum 20 bracket expansion attempts
2. Bisection until |y_high - y_low| < abs_tol
```

**Exact Bracketing Algorithm:**

```python
def find_bracket(y_center, compounding, lower_bound, upper_bound):
    if y_center > 0:
        y_low = max(y_center * 0.9, lower_bound)
        y_high = min(y_center * 1.1, upper_bound)
    elif y_center < 0:
        y_low = max(y_center * 1.1, lower_bound)   # More negative
        y_high = min(y_center * 0.9, upper_bound)   # Less negative
    else:
        y_low, y_high = lower_bound * 0.1, upper_bound * 0.1
    
    # Check exact endpoints
    f_low, f_high = f(y_low), f(y_high)
    if f_low == 0: return y_low
    if f_high == 0: return y_high
    
    max_expansions = 20
    for _ in range(max_expansions):
        if f_low * f_high < 0:
            return y_low, y_high
        if abs(f_low) < abs(f_high):
            y_high = min(y_high * 2, upper_bound)
        else:
            y_low = max(y_low / 2, lower_bound)
        f_low, f_high = f(y_low), f(y_high)
    
    raise BracketFailedError("Could not bracket root within domain")
```

**Critical Rules:**
- Always ensure `y_low < y_high`
- Handle positive/negative/zero initial guesses correctly
- Check exact endpoint roots before expansion
- Expand toward bounds systematically
- Maximum 20 bracket expansion attempts
- Raise `BracketFailedError` if no sign-changing bracket exists

### 1.3 Negative Yield Support

- **Valid domain:** `y > -m` for periodic compounding (where `m` = compounding frequency)
- **Continuous:** `y ∈ ℝ` (no lower bound)
- **Solver behavior:** Reject invalid externally supplied guesses; bracket search respects domain bounds

### 1.4 Output

```python
@dataclass
class YieldResult:
    yield_rate: Decimal           # Annual yield (decimal)
    compounding: CompoundingFrequency
    iterations: int
    converged: bool
    final_residual: float         # |P_calc - P_market|
    status: SolverStatus          # CONVERGED, MAX_ITER, DOMAIN_ERROR, BRACKET_FAILED
```

---

## 2. Duration Measures

### 2.1 Macaulay Duration

```
MacD = Σ(t_i × PV(CF_i)) / P_dirty
```

Where:
- `t_i` = Year fraction from settlement to cash flow `i`
- `PV(CF_i)` = Present value of cash flow `i` at current yield
- `P_dirty` = Dirty price

**For zero-coupon:** `MacD = t_maturity` (single cash flow)

### 2.2 Modified Duration

```
ModD = MacD / (1 + y/m)          # Periodic compounding
ModD = MacD                      # Continuous compounding
```

**Interpretation:** `%ΔP ≈ -ModD × Δy`

### 2.3 Dollar Duration (DV01)

```
DV01 = -ModD × P_dirty × 0.0001  # Price change for 1bp yield shift
```

---

## 3. Convexity

### 3.1 Formula (Periodic Compounding)

```
Convexity = Σ[t_i × (t_i + 1/m) × PV(CF_i)] / [P_dirty × (1 + y/m)²]
```

### 3.2 Formula (Continuous Compounding)

```
Convexity = Σ[t_i² × PV(CF_i)] / P_dirty
```

### 3.3 Interpretation

```
%ΔP ≈ -ModD × Δy + ½ × Convexity × (Δy)²
```

---

## 4. Price Sensitivity (Repricing)

### 4.1 Yield Shock Scenarios

| Scenario | Yield Shift |
|----------|-------------|
| Parallel up | +100 bps |
| Parallel down | -100 bps |
| Steepening | Short -50bp, Long +50bp |
| Flattening | Short +50bp, Long -50bp |
| Custom | User-defined curve shifts |

### 4.2 Output

```python
@dataclass
class SensitivityResult:
    base_price: Decimal
    shocked_prices: Dict[str, Decimal]    # scenario -> price
    price_changes: Dict[str, Decimal]     # scenario -> ΔP
    dv01: Decimal
    convexity_adjustment: Decimal
```

---

## 4. Demand Elasticity Model (Theoretical)

### 4.1 Constant Elasticity Specification

```
Q(P) = Q₀ × (P / P₀)^ε
```

Where:
- `Q(P)` = Quantity demanded at price `P`
- `Q₀` = Reference quantity at reference price `P₀`
- `ε` = Price elasticity of demand (negative for normal goods)
- `P` = Current clean price
- `P₀` = Reference clean price

### 4.2 Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `elasticity` | Decimal | -1.0 | ε (typically -0.5 to -3.0 for bonds) |
| `reference_price` | Decimal | Par (100) | P₀ |
| `reference_quantity` | Decimal | 1.0 | Q₀ (normalized) |

### 4.3 Revenue Calculation (No Interior Maximum)

For the constant-elasticity demand function:
```
R(P) = P × Q(P) = Q₀ × P₀ × (P / P₀)^(ε + 1)
```

**Important:** With constant elasticity `ε < -1`, revenue `R(P)` is strictly increasing as `P → 0`. There is **no finite interior revenue-maximizing price** without additional constraints (e.g., minimum price, maximum quantity, or a different demand model).

**Decision:** The MVP includes demand estimation and revenue calculation at a supplied price. Optimal price finding is deferred until a more realistic demand model (e.g., linear, logit, or calibrated) is specified and validated.

### 4.4 Model Validation vs Calibration

| Aspect | Model Validation | Market Calibration |
|--------|------------------|-------------------|
| Purpose | Verify mathematical consistency | Fit to observed trading data |
| Method | Analytical properties, edge cases | Regression, maximum likelihood |
| Scope | Phase 1 specification | Future phase (not in MVP) |

**Decision:** Phase 1 defines the *theoretical model*; empirical calibration is explicitly deferred.

---

## 5. Analytics Function Signatures

```python
def calculate_analytics(
    bond: Bond,
    settlement_date: date,
    yield_rate: Decimal,
    compounding: CompoundingFrequency,
    *,
    ex_coupon_days: int = 0
) -> AnalyticsResult:

@dataclass
class AnalyticsResult:
    yield_to_maturity: Decimal
    macaulay_duration: float
    modified_duration: float
    convexity: float
    dv01: Decimal
    price_sensitivity: SensitivityResult
    demand_elasticity: Optional[ElasticityResult] = None
```

### 5.1 Elasticity Result (Theoretical)

```python
@dataclass
class ElasticityResult:
    reference_price: str
    reference_quantity: str
    elasticity: str
    current_price: str
    implied_quantity: str
    revenue_at_current: str
    # No optimal_price - no interior maximum for constant elasticity
```

---

## 6. Analytics Consistency Requirements

All analytics must use the **same cash-flow model** as pricing:

- Same eligible cash flows (ex-coupon exclusion)
- Same settlement date
- Same compounding convention
- Same year fractions
- Same discount factors
- Same accrued interest calculation

**Invariant:** Analytics computed at yield `y` must be consistent with pricing at yield `y`.

---

## 6. Acceptance Criteria

| ID | Requirement | Test |
|----|-------------|------|
| ANA-01 | Newton-Raphson converges for standard bonds | < 10 iterations, residual < 1e-10 |
| ANA-02 | Newton-Raphson uses correct derivative | `f'(y) = -ModD × P` (periodic), `-MacD × P` (continuous) |
| ANA-03 | Derivative verified against numerical differentiation | `|analytical - numerical| < 1e-8` |
| ANA-04 | Bisection fallback activates on divergence | Non-convergent case switches method |
| ANA-05 | Negative yields supported | y = -0.5% priced correctly |
| ANA-06 | Macaulay duration = maturity for zero-coupon | Exact equality |
| ANA-06 | ModD = MacD / (1 + y/m) | Formula holds within float64 eps |
| ANA-07 | Convexity positive for standard bonds | Convexity > 0 |
| ANA-07 | DV01 = -ModD × P × 0.0001 | Formula holds |
| ANA-08 | Price sensitivity matches analytical duration | ΔP ≈ -ModD × Δy for small shifts |
| ANA-08 | Elasticity model: Q decreases as P increases (ε < 0) | Monotonicity check |
| ANA-09 | No optimal price claimed for constant elasticity | Revenue increases as P → 0 for ε < -1 |
| ANA-09 | Solver status codes distinguish convergence modes | CONVERGED vs MAX_ITER vs DOMAIN_ERROR |
| ANA-10 | Analytics share pricing cash-flow model | Ex-coupon treatment identical |
| ANA-10 | QuantLib duration/convexity comparison passes | Within tolerance |