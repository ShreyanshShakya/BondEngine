# BondForge – Advanced Analytics Specification

**Version:** 1.2.1  
**Status:** Analytics contracts specified; BF-06 yield-solver contract updated; solver runtime tests and QuantLib analytics comparisons pending. See [validation status](09_validation_status.md).  
**Phase:** 1 – Financial Specification Hardening and Validation

---

## 1. Yield to Maturity (YTM) Solver

### 1.1 Problem Definition

Find `y` such that:
```
P_dirty(y) - P_market = 0
```
Where `P_market` is the observed dirty price (clean + accrued).

### 1.2 Solver Contract: Bounded Safeguarded Newton-Raphson with Brent-Dekker and Bisection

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

#### 1.2.1 Input and Search-Domain Contract

- `market_dirty_price` must be finite and strictly positive.
- `settlement_date` must be strictly before maturity. At maturity there is no remaining time value from which to identify a yield.
- The pricing function uses the same eligible future cash flows and day-count fractions as yield-based bond pricing.
- The supported mathematical domain for periodic compounding is `y > -m`, where `m ∈ {1, 2, 4, 12}`. For continuous compounding it is all real `y`.
- The solver uses the following finite operational search bounds to avoid unbounded search and to define a reproducible failure boundary. These are search limits, not a change to the mathematical compounding domain.

| Compounding | Mathematical domain | Operational search interval |
|---|---|---|
| Periodic, frequency `m` | `y > -m` | `[-m + 1e-10, 10.0]` |
| Continuous | `y ∈ ℝ` | `[-10.0, 10.0]` |

An externally supplied `initial_guess` must be finite and lie inside the operational search interval. Reject an out-of-range caller-supplied guess; do not silently clamp it. If the solver generates its own approximate starting guess, replace a non-finite generated value with `0.0` and clamp a finite value to the operational interval.

A root outside the operational interval is not returned as a valid solution. If no sign-changing bracket exists within that interval, return `BRACKET_FAILED`.

#### 1.2.2 Initial Guess

If the caller does not supply an initial guess, use the approximate yield formula:

```
y₀ ≈ (C + (F - P) / T) / ((F + P) / 2)
```

Where:
- `C` = Annual coupon amount (`Face_Value × Coupon_Rate`)
- `F` = Face value
- `P` = Market dirty price
- `T` = Approximate years to maturity (Actual/365 from settlement to maturity)

For zero-coupon bonds, use `y₀ = (F/P)^(1/T) - 1` as an annual-compounding-equivalent starting estimate. This is only a starting estimate; all subsequent pricing evaluations use the requested compounding convention.

#### 1.2.3 Deterministic Bracket Search

Let `L` and `U` be the operational lower and upper search bounds and let `c` be the validated or internally bounded starting estimate.

```python
def find_bracket(c, L, U, f):
    radius = max(0.01, 0.10 * abs(c))

    for _ in range(20):  # MAX_BRACKET_EXPANSIONS
        y_low = max(L, c - radius)
        y_high = min(U, c + radius)

        if not y_low < y_high:
            break

        f_low = f(y_low)
        f_high = f(y_high)

        if not is_finite(f_low) or not is_finite(f_high):
            raise DomainError("Non-finite pricing function at bracket endpoint")

        if f_low == 0.0:
            return ExactRoot(y_low)
        if f_high == 0.0:
            return ExactRoot(y_high)
        if (f_low < 0.0 < f_high) or (f_high < 0.0 < f_low):
            return (y_low, y_high)

        if y_low == L and y_high == U:
            break

        radius *= 2.0

    raise BracketFailedError("No sign-changing bracket within search bounds")
```

where `f(y) = P_dirty(y) - P_market`.

The first interval is centered on `c`. Each failed attempt doubles the radius symmetrically around the same center and clips the endpoints to `[L, U]`. This schedule handles positive, negative, and zero starting estimates without sign-dependent expansion logic. A bracket is accepted only when its endpoints have opposite signs; exact endpoint roots are checked before the sign test. After a bracket is found, evaluate `f(c)`; return `c` immediately if it is an exact root, otherwise use it as the initial Newton candidate. Bracket expansion is limited to 20 attempts and is not counted in the solver's `iterations` field.

#### 1.2.4 Safeguarded Newton-Raphson

After a sign-changing bracket is found:

```
y_next = y_current - f(y_current) / f'(y_current)
```

Where:

```
f'(y) = -Modified_Duration(y) × P_dirty(y)    [Periodic compounding]
f'(y) = -Macaulay_Duration(y) × P_dirty(y)    [Continuous compounding]
```

The derivative definitions and derivation are given below. A Newton candidate is accepted only when all of the following hold:

1. The derivative and candidate are finite, and `|f'(y)| ≥ 1e-14`.
2. The candidate lies strictly inside the current bracket and inside the operational search interval.
3. The candidate reduces the absolute price residual.

Update the sign-changing bracket after every accepted candidate. The Newton-stage budget is `min(20, floor(max_iter / 2))`, reserving at least half of the total candidate-iteration budget for bracketed fallback. If a candidate fails any safeguard, or the Newton-stage budget is reached without convergence, switch to the bracketed fallback; never evaluate an out-of-domain candidate and never clamp an iteration generated by Newton-Raphson.

**Derivative for periodic compounding:**

```
P = Σ CF_i × (1 + y/m)^(-m × t_i)
dP/dy = -Σ CF_i × t_i × (1 + y/m)^(-m × t_i)
      = -P × MacD / (1 + y/m)
      = -P × ModD
```

**Derivative for continuous compounding:**

```
P = Σ CF_i × exp(-y × t_i)
dP/dy = -Σ CF_i × t_i × exp(-y × t_i)
      = -P × MacD
```

The periodic derivative is `-P × ModD`; do not divide it by `(1 + y/m)` a second time.

#### 1.2.5 Brent-Dekker and Bisection Fallback

- Use Brent-Dekker on the current sign-changing bracket when safeguarded Newton-Raphson cannot provide a safe improving step.
- Preserve the bracket on every iteration.
- If a Brent interpolation proposal is non-finite or falls outside the current open bracket, use the bracket midpoint for that iteration (bisection).
- If the pricing function evaluates to a non-finite value at any in-domain candidate (bracket endpoint, Newton candidate, Brent candidate, or bisection midpoint), return `DOMAIN_ERROR`; do not clamp, substitute, or silently repair the value.
- A non-finite Newton derivative, or an unsafe Newton yield proposal rejected before price evaluation, disables Newton and activates Brent-Dekker; it does not by itself terminate the solve.
- The maximum iteration count is shared across Newton, Brent-Dekker, and bisection. Fallback iterations do not receive a new budget.

#### 1.2.6 Convergence and Tolerances

The API maps `abs_tolerance` to `abs_tol`, `rel_tolerance` to `rel_tol`, and `max_iterations` to `max_iter`. The request's absolute and relative tolerances are yield-space tolerances. At candidate yield `y`:

```
yield_tolerance = abs_tolerance + rel_tolerance × abs(y)
price_tolerance = max(
    PRICE_ABSOLUTE_TOLERANCE,
    PRICE_RELATIVE_TOLERANCE × abs(market_dirty_price)
)
```

A candidate is `CONVERGED` only when both conditions hold:

- `abs(P_dirty(y) - P_market) <= price_tolerance`; and
- the current sign-changing bracket half-width `(y_high - y_low) / 2` is no greater than `yield_tolerance`.

An exactly evaluated root (`f(y) == 0.0`) is immediately converged. A small price residual alone is not sufficient; the bracket-width test provides the explicit yield-error bound.

The default values are `abs_tolerance=1e-10`, `rel_tolerance=1e-12`, and `max_iterations=100`. The core solver validates the same limits as the API: `0 < abs_tolerance <= 1e-6`, `0 < rel_tolerance <= 1e-8`, and `10 <= max_iterations <= 1000`. All tolerance values must be finite.

#### 1.2.7 Iteration and Failure Semantics

- `iterations` counts candidate solver iterations after bracketing; it includes Newton, Brent-Dekker, and bisection steps, but excludes the bounded bracket-expansion attempts.
- Track the finite candidate with the smallest absolute price residual among the generated center, bracket endpoints, and solver candidates. Return that best candidate as a diagnostic estimate for every non-converged terminal status; on iteration exhaustion, status is `MAX_ITER` and `converged=False`.
- Return `BRACKET_FAILED` when no sign-changing bracket is found within the operational bounds after at most 20 expansions.
- Return `DOMAIN_ERROR` when the pricing function is non-finite at any evaluated in-domain yield. A non-finite Newton derivative or an unsafe Newton yield proposal rejected before price evaluation disables Newton and activates the bracketed fallback; it does not by itself terminate the solve.
- Return `CONVERGED` only under the convergence criteria above.
- Never report `MAX_ITER`, `DOMAIN_ERROR`, or `BRACKET_FAILED` as a converged result.

For conventional bonds with strictly positive eligible cash flows, dirty price is strictly decreasing in yield and a root, when it lies in the operational interval, is unique. With signed cash flows, multiple or absent roots are possible; the deterministic bracket search returns the first sign-changing interval encountered around the starting estimate and does not claim global uniqueness.

### 1.3 Negative Yield Support

- Negative yields are supported whenever they lie inside the compounding's mathematical domain and operational search interval.
- Periodic compounding requires `y > -m`; the search lower bound is `-m + 1e-10`.
- Continuous compounding has no mathematical lower bound; the operational search interval is `[-10, 10]`.
- Reject caller-supplied initial guesses outside the operational interval. Only internally generated starting estimates may be bounded automatically.

### 1.4 Output

```python
@dataclass
class YieldResult:
    yield_rate: Decimal           # Best estimate; not a root unless converged=True
    compounding: CompoundingFrequency
    iterations: int               # Newton + Brent-Dekker + bisection candidate steps
    converged: bool
    final_residual: float          # Absolute |P_calc - P_market|
    status: SolverStatus           # CONVERGED, MAX_ITER, DOMAIN_ERROR, BRACKET_FAILED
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

## 5. Demand Elasticity Model (Theoretical; Runtime Implemented)

### 5.1 Constant Elasticity Specification

```
Q(P) = Q₀ × (P / P₀)^ε
```

Where:
- `Q(P)` = Quantity demanded at price `P`
- `Q₀` = Reference quantity at reference price `P₀`
- `ε` = Price elasticity of demand (negative for normal goods)
- `P` = Current clean price
- `P₀` = Reference clean price

### 5.2 Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `elasticity` | Decimal | -1.0 | ε (typically -0.5 to -3.0 for bonds) |
| `reference_price` | Decimal | Par (100) | P₀ |
| `reference_quantity` | Decimal | 1.0 | Q₀ (normalized) |

### 5.3 Revenue Calculation (No Interior Maximum)

For the constant-elasticity demand function:
```
R(P) = P × Q(P) = Q₀ × P₀ × (P / P₀)^(ε + 1)
```

**Important:** With constant elasticity `ε < -1`, revenue `R(P)` is strictly increasing as `P → 0`. There is **no finite interior revenue-maximizing price** without additional constraints (e.g., minimum price, maximum quantity, or a different demand model).

**Implementation:** The core engine evaluates demand and revenue at a supplied clean price through `calculate_demand_elasticity()`. The optional analytics API uses the bond's calculated clean price when a `demand_elasticity` object is supplied. Reference price, reference quantity, and elasticity are configurable per request; documented defaults apply only when the optional object is present and its fields are omitted. Optimal price finding remains deferred until a more realistic demand model (e.g., linear, logit, or calibrated) is specified and validated.

### 5.4 Model Validation vs Calibration

| Aspect | Model Validation | Market Calibration |
|--------|------------------|-------------------|
| Purpose | Verify mathematical consistency | Fit to observed trading data |
| Method | Analytical properties, edge cases | Regression, maximum likelihood |
| Scope | Phase 1 specification | Future phase (not in MVP) |

**Decision:** The runtime implements the *theoretical model* and validates its mathematical properties. Empirical calibration to observed trading data is explicitly deferred.

---

## 6. Analytics Function Signatures

```python
def calculate_analytics(
    bond: Bond,
    settlement_date: date,
    yield_rate: Decimal,
    compounding: CompoundingFrequency,
    *,
    ex_coupon_days: int = 0,
    demand_elasticity: DemandElasticityParameters | None = None,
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

### 6.1 Elasticity Result (Theoretical)

```python
@dataclass
class ElasticityResult:
    reference_price: Decimal
    reference_quantity: Decimal
    elasticity: Decimal
    current_price: Decimal
    implied_quantity: Decimal
    revenue_at_current: Decimal
    # No optimal_price - no interior maximum for constant elasticity
```

---

## 7. Analytics Consistency Requirements

All analytics must use the **same cash-flow model** as pricing:

- Same eligible cash flows (ex-coupon exclusion)
- Same settlement date
- Same compounding convention
- Same year fractions
- Same discount factors
- Same accrued interest calculation

**Invariant:** Analytics computed at yield `y` must be consistent with pricing at yield `y`.

---

## 8. Acceptance Criteria

| ID | Requirement | Test |
|----|-------------|------|
| ANA-01 | Safeguarded Newton-Raphson converges for standard bonds | Fewer than 10 Newton iterations for the standard reference set when safeguarded Newton is applicable; both convergence criteria pass |
| ANA-02 | Newton-Raphson uses the correct derivative | `f'(y) = -ModD × P` (periodic), `-MacD × P` (continuous) |
| ANA-03 | Derivative verified against numerical differentiation | `|analytical - numerical| < 1e-8` |
| ANA-04 | Bracketed fallback is robust | Newton safeguard failure activates Brent-Dekker; unsafe Brent step uses bisection |
| ANA-05 | Negative yields supported | Valid negative periodic and continuous yields inside the operational search interval are recovered |
| ANA-06 | Macaulay duration = maturity for zero-coupon | Exact equality |
| ANA-07 | ModD = MacD / (1 + y/m) | Formula holds within float64 eps |
| ANA-08 | Convexity positive for standard bonds | Convexity > 0 |
| ANA-09 | DV01 = -ModD × P × 0.0001 | Formula holds |
| ANA-10 | Price sensitivity matches analytical duration | ΔP ≈ -ModD × Δy for small shifts |
| ANA-11 | Elasticity model: Q decreases as P increases (ε < 0) | Monotonicity check |
| ANA-12 | No optimal price claimed for constant elasticity | Revenue increases as P → 0 for ε < -1 |
| ANA-13 | Solver status codes distinguish terminal outcomes | CONVERGED, MAX_ITER, DOMAIN_ERROR, and BRACKET_FAILED |
| ANA-14 | Analytics share pricing cash-flow model | Ex-coupon treatment identical |
| ANA-15 | QuantLib duration/convexity comparison passes | Within tolerance |
| ANA-16 | Bracket expansion is deterministic | Positive, zero, and negative seeds produce the same ordered bracket on repeated runs; at most 20 expansions |
| ANA-17 | External and internal starting estimates are treated differently | External out-of-range guess rejected; generated estimate bounded to the operational interval |
| ANA-18 | Solver convergence uses both price and yield tolerances | Price residual and bracket half-width tests both pass |
| ANA-19 | Iteration budget is shared by all solver methods | Newton + Brent-Dekker + bisection iterations never exceed `max_iterations`; Newton receives at most `min(20, floor(max_iterations/2))`; exhaustion returns MAX_ITER without convergence |