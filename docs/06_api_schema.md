# BondForge – API Schema Specification

**Version:** 1.2.1  
**Status:** API schema contracts defined; BF-06/BF-07 contracts specified; Pydantic/FastAPI runtime validation pending. See [validation status](09_validation_status.md).  
**Phase:** 1 – Financial Specification Hardening and Validation

---

## 1. Technology Stack

| Layer | Technology |
|-------|------------|
| Validation | Pydantic v2 |
| API Framework | FastAPI |
| Serialization | JSON (request/response) |
| Decimal Handling | String representation in JSON |

---

## 2. Enumerations

### 2.1 Instrument Type

```python
class InstrumentType(str, Enum):
    FIXED_RATE = "FIXED_RATE"
    ZERO_COUPON = "ZERO_COUPON"
```

### 2.2 Day-Count Convention

```python
class DayCountConvention(str, Enum):
    ACT_ACT_ISDA = "ACT_ACT_ISDA"
    ACT_ACT_ICMA = "ACT_ACT_ICMA"
    ACT_360 = "ACT_360"
    ACT_365_FIXED = "ACT_365_FIXED"
    THIRTY_360_US = "THIRTY_360_US"
    THIRTY_E_360 = "THIRTY_E_360"
    THIRTY_E_360_ISDA = "THIRTY_E_360_ISDA"
```

### 2.3 Business-Day Convention

```python
class BusinessDayConvention(str, Enum):
    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"
```

### 2.4 Compounding Frequency

```python
class CompoundingFrequency(str, Enum):
    ANNUAL = "ANNUAL"
    SEMIANNUAL = "SEMIANNUAL"
    QUARTERLY = "QUARTERLY"
    MONTHLY = "MONTHLY"
    CONTINUOUS = "CONTINUOUS"

# Mapping to period count (m) for calculations
COMPOUNDING_PERIODS = {
    CompoundingFrequency.ANNUAL: 1,
    CompoundingFrequency.SEMIANNUAL: 2,
    CompoundingFrequency.QUARTERLY: 4,
    CompoundingFrequency.MONTHLY: 12,
    CompoundingFrequency.CONTINUOUS: None,  # Special case: continuous
}
```

### 2.5 Coupon Frequency

```python
class CouponFrequency(int, Enum):
    ANNUAL = 1
    SEMIANNUAL = 2
    QUARTERLY = 4
    MONTHLY = 12
```

### 2.6 Calendar Code

```python
class CalendarCode(str, Enum):
    US = "US"
    UK = "UK"
    TARGET = "TARGET"
    CUSTOM = "CUSTOM"
```

### 2.7 Stub Convention

```python
class StubConvention(str, Enum):
    SHORT_FIRST = "SHORT_FIRST"
    LONG_FIRST = "LONG_FIRST"
    SHORT_LAST = "SHORT_LAST"
    LONG_LAST = "LONG_LAST"
```

### 2.8 Generation Mode

```python
class GenerationMode(str, Enum):
    BACKWARD = "BACKWARD"
    FORWARD = "FORWARD"
```

### 2.9 Ex-Coupon Convention

```python
class ExCouponConvention(str, Enum):
    CALENDAR_DAYS = "CALENDAR_DAYS"
    BUSINESS_DAYS = "BUSINESS_DAYS"
    MARKET_SPECIFIC = "MARKET_SPECIFIC"
```

### 2.10 Solver Status

```python
class SolverStatus(str, Enum):
    CONVERGED = "CONVERGED"
    MAX_ITER = "MAX_ITER"
    DOMAIN_ERROR = "DOMAIN_ERROR"
    BRACKET_FAILED = "BRACKET_FAILED"
```

- `CONVERGED`: both the price-residual tolerance and bracket-derived yield-error bound are satisfied.
- `MAX_ITER`: the shared Newton/Brent/bisection iteration budget is exhausted; the returned yield is only the best estimate.
- `DOMAIN_ERROR`: the pricing function is non-finite at an evaluated in-domain yield; a non-finite Newton derivative alone triggers Brent-Dekker fallback.
- `BRACKET_FAILED`: no sign-changing bracket was found inside the operational search interval after at most 20 expansions.

### 2.11 Pricing Status

```python
class PricingStatus(str, Enum):
    SUCCESS = "SUCCESS"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    CALCULATION_ERROR = "CALCULATION_ERROR"
    SOLVER_FAILED = "SOLVER_FAILED"
```

### 2.12 Pricing Mode

```python
class PricingMode(str, Enum):
    YIELD_BASED = "YIELD_BASED"
    CURVE_BASED = "CURVE_BASED"
```

### 2.13 Interpolation Method

```python
class InterpolationMethod(str, Enum):
    LINEAR_ZERO = "LINEAR_ZERO"
    LINEAR_DF = "LINEAR_DF"
    LOG_LINEAR_DF = "LOG_LINEAR_DF"
    CUBIC_SPLINE = "CUBIC_SPLINE"
    FLAT_FORWARD = "FLAT_FORWARD"
```

### 2.14 Curve Type

```python
class CurveType(str, Enum):
    ZERO_RATES = "ZERO_RATES"
    DISCOUNT_FACTORS = "DISCOUNT_FACTORS"
    FORWARD_RATES = "FORWARD_RATES"
    PAR_RATES = "PAR_RATES"
```

---

## 3. Request Models

### 3.1 Bond Input

```python
class BondInput(BaseModel):
    bond_id: str = Field(..., min_length=1, max_length=64)
    instrument_type: InstrumentType
    face_value: str = Field(..., pattern=r'^\d+(\.\d+)?$')  # Decimal as string
    coupon_rate: str = Field(..., pattern=r'^\d+(\.\d+)?$')
    issue_date: date
    maturity_date: date
    coupon_frequency: CouponFrequency
    day_count: DayCountConvention
    business_day_convention: BusinessDayConvention
    calendar: CalendarCode
    currency: str = Field(..., pattern=r'^[A-Za-z]{3}$')
    
    # Optional
    first_coupon_date: Optional[date] = None
    last_coupon_date: Optional[date] = None
    end_of_month_rule: bool = False
    stub_convention: StubConvention = StubConvention.SHORT_FIRST
    ex_coupon_days: int = Field(0, ge=0, le=30)
    ex_coupon_convention: ExCouponConvention = ExCouponConvention.CALENDAR_DAYS
    generation_mode: GenerationMode = GenerationMode.BACKWARD

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency_code(cls, value):
        return normalize_currency_code(value)  # trim, validate three ASCII letters, uppercase

    @model_validator(mode='after')
    def validate_instrument_specific(self):
        if self.instrument_type == InstrumentType.ZERO_COUPON:
            if Decimal(self.coupon_rate) != Decimal('0'):
                raise ValueError('Zero-coupon bond must have coupon_rate = 0')
            # Zero-coupon ignores coupon_frequency for pricing, but validate it's a valid enum
        else:  # FIXED_RATE
            if Decimal(self.coupon_rate) <= Decimal('0'):
                raise ValueError('Fixed-rate bond must have coupon_rate > 0')
        if Decimal(self.face_value) <= Decimal('0'):
            raise ValueError('Face value must be positive')
        DEFAULT_CURRENCY_REGISTRY.get(self.currency)  # rejects unsupported/unconfigured codes
        if self.maturity_date <= self.issue_date:
            raise ValueError('Maturity date must be after issue date')
        # Validate first/last coupon dates if provided
        if self.first_coupon_date is not None:
            if not (self.issue_date < self.first_coupon_date < self.maturity_date):
                raise ValueError('first_coupon_date must be between issue_date and maturity_date')
        if self.last_coupon_date is not None:
            if not (self.issue_date < self.last_coupon_date <= self.maturity_date):
                raise ValueError('last_coupon_date must be between issue_date and maturity_date')
        if self.first_coupon_date and self.last_coupon_date:
            if self.first_coupon_date >= self.last_coupon_date:
                raise ValueError('first_coupon_date must be before last_coupon_date')
        return self
```

Bond and market-data currency inputs use the shared BF-07 normalization and lookup path: trim surrounding whitespace, uppercase the three-letter ASCII code, then resolve it through `DEFAULT_CURRENCY_REGISTRY`. Input casing is not significant; serialized and stored currency codes are uppercase. A syntactically valid but unregistered code is rejected rather than assigned a two-decimal default.

### 3.2 Pricing Request

```python
class PricingRequest(BaseModel):
    bond: BondInput
    settlement_date: date
    yield_rate: str = Field(..., pattern=r'^-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$')  # Can be negative
    compounding: CompoundingFrequency
    pricing_mode: PricingMode = PricingMode.YIELD_BASED
    discount_curve_id: Optional[str] = None  # For CURVE_BASED mode
    
    # Optional: override bond's ex_coupon_days for this pricing
    ex_coupon_days: Optional[int] = Field(None, ge=0, le=30)

    @model_validator(mode='after')
    def validate_yield_domain(self):
        from bondforge.conventions import COMPOUNDING_PERIODS
        y = Decimal(self.yield_rate)
        m = COMPOUNDING_PERIODS.get(self.compounding)
        if m is not None and y <= -Decimal(m):
            raise ValueError(f'Yield must be > -{m} for {self.compounding} compounding')
        if self.settlement_date > self.bond.maturity_date:
            raise ValueError('Settlement date cannot be after maturity')
        if self.settlement_date < self.bond.issue_date:
            raise ValueError('Settlement date cannot be before issue date')
        if self.pricing_mode == PricingMode.CURVE_BASED and not self.discount_curve_id:
            raise ValueError('discount_curve_id required for CURVE_BASED pricing')
        return self
```

### 3.3 Batch Pricing Request

```python
class BatchPricingRequest(BaseModel):
    requests: List[PricingRequest] = Field(..., min_length=1, max_length=10000)
    
    @model_validator(mode='after')
    def validate_consistency(self):
        # Optional: ensure all same compounding for vectorization
        # Optional: ensure all same settlement_date for batch efficiency
        return self
```

### 3.4 Analytics Request

```python
class AnalyticsRequest(BaseModel):
    bond: BondInput
    settlement_date: date
    yield_rate: str = Field(..., pattern=r'^-?(?:\d+(\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$')
    compounding: CompoundingFrequency
    ex_coupon_days: Optional[int] = Field(None, ge=0, le=30)
    include_sensitivity: bool = True
    include_elasticity: bool = False
    elasticity_params: Optional[ElasticityParams] = None

    @model_validator(mode='after')
    def validate_settlement(self):
        if self.settlement_date > self.bond.maturity_date:
            raise ValueError('Settlement date cannot be after maturity')
        if self.settlement_date < self.bond.issue_date:
            raise ValueError('Settlement date cannot be before issue date')
        return self
```

### 3.5 Yield Solver Request

```python
class YieldSolverRequest(BaseModel):
    bond: BondInput
    settlement_date: date
    market_dirty_price: str = Field(..., pattern=r'^\d+(\.\d+)?$')
    compounding: CompoundingFrequency
    initial_guess: Optional[str] = Field(None, pattern=r'^-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$')
    abs_tolerance: float = Field(1e-10, gt=0, le=1e-6, allow_inf_nan=False)
    rel_tolerance: float = Field(1e-12, gt=0, le=1e-8, allow_inf_nan=False)
    max_iterations: int = Field(100, ge=10, le=1000)

    @model_validator(mode='after')
    def validate_inputs(self):
        if self.settlement_date >= self.bond.maturity_date:
            raise ValueError('Yield solving requires settlement strictly before maturity')
        if self.settlement_date < self.bond.issue_date:
            raise ValueError('Settlement date cannot be before issue date')

        market_price = Decimal(self.market_dirty_price)
        if not market_price.is_finite() or market_price <= 0:
            raise ValueError('Market dirty price must be finite and strictly positive')

        from bondforge.conventions import COMPOUNDING_PERIODS
        m = COMPOUNDING_PERIODS.get(self.compounding)
        if m is not None:
            lower_bound = -Decimal(m) + Decimal('1e-10')
            upper_bound = Decimal('10.0')
        else:
            lower_bound = Decimal('-10.0')
            upper_bound = Decimal('10.0')

        # Reject, rather than clamp, caller-supplied guesses outside the operational search interval.
        if self.initial_guess is not None:
            y = Decimal(self.initial_guess)
            if not y.is_finite() or y < lower_bound or y > upper_bound:
                raise ValueError(
                    f'Initial guess must be within [{lower_bound}, {upper_bound}] '
                    f'for {self.compounding} compounding'
                )
        return self
```

The API maps an out-of-range caller-supplied initial guess to `INVALID_YIELD`, and a settlement date on or after maturity to `YIELD_UNDEFINED_AT_MATURITY`.

### 3.6 Elasticity Parameters

```python
class ElasticityParams(BaseModel):
    elasticity: str = Field(..., pattern=r'^-?\d+(\.\d+)?$')  # ε
    reference_price: str = Field('100', pattern=r'^\d+(\.\d+)?$')  # P₀
    reference_quantity: str = Field('1.0', pattern=r'^\d+(\.\d+)?$')  # Q₀
```

---

## 4. Market Data Request Models

### 4.1 Curve Node Input

```python
class CurveNodeInput(BaseModel):
    tenor: str = Field(..., pattern=r'^\d+[DWMY]$')  # e.g., "1D", "1W", "1M", "3M", "1Y", "5Y", "10Y"
    value: str = Field(..., pattern=r'^-?\d+(\.\d+)?$')  # Decimal string
```

### 4.2 Discount Curve Input

```python
class DiscountCurveInput(BaseModel):
    curve_id: str = Field(..., min_length=1, max_length=64)
    currency: str = Field(..., pattern=r'^[A-Za-z]{3}
```

### 4.3 Yield Curve Input

```python
class YieldCurveInput(BaseModel):
    curve_id: str = Field(..., min_length=1, max_length=64)
    currency: str = Field(..., pattern=r'^[A-Za-z]{3}$')
    valuation_date: date
    # Yield curves are zero-rate or par-rate inputs; both require compounding.
    curve_type: CurveType = CurveType.ZERO_RATES
    nodes: List[CurveNodeInput] = Field(..., min_length=2)
    interpolation: InterpolationMethod = InterpolationMethod.LINEAR_ZERO
    day_count: DayCountConvention
    compounding: CompoundingFrequency
    source: Optional[str] = None
    timestamp: Optional[datetime] = None

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency_code(cls, value):
        return normalize_currency_code(value)

    @model_validator(mode="after")
    def validate_currency_and_curve_type(self):
        DEFAULT_CURRENCY_REGISTRY.get(self.currency)
        if self.curve_type not in {CurveType.ZERO_RATES, CurveType.PAR_RATES}:
            raise ValueError("YieldCurveInput supports only ZERO_RATES and PAR_RATES")
        return self
```

### 4.4 Market Data Input

```python
class MarketDataInput(BaseModel):
    as_of_date: date
    currency: str = Field(..., pattern=r'^[A-Za-z]{3}$')
    discount_curve: DiscountCurveInput
    yield_curves: Dict[str, YieldCurveInput] = Field(default_factory=dict)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency_code(cls, value):
        return normalize_currency_code(value)

    @model_validator(mode="after")
    def validate_currency_support(self):
        DEFAULT_CURRENCY_REGISTRY.get(self.currency)
        if self.discount_curve.currency != self.currency:
            raise ValueError("Market-data currency must match the discount-curve currency")
        for curve_name, curve in self.yield_curves.items():
            if curve.currency != self.currency:
                raise ValueError(f"Market-data currency must match yield curve {curve_name}")
        return self
```

### 4.5 Curve Pricing Request

```python
class CurvePricingRequest(BaseModel):
    bond: BondInput
    settlement_date: date
    discount_curve_id: str
    ex_coupon_days: Optional[int] = Field(None, ge=0, le=30)
    pricing_mode: PricingMode = PricingMode.CURVE_BASED
```

---

After resolving `discount_curve_id` from the curve registry, the pricing service must compare the normalized `bond.currency` with the resolved curve currency. If they differ, reject the request with `CURVE_CURRENCY_MISMATCH`; the Pydantic request model cannot perform this registry-dependent check by itself.

## 5. Response Models

### 5.1 Cash Flow Detail

```python
class CashFlow(BaseModel):
    period: int
    payment_date: date              # Adjusted payment date
    accrual_start_date: date        # Contractual
    accrual_end_date: date          # Contractual
    coupon_amount: str              # Decimal string
    principal_amount: str           # Decimal string (0 except maturity)
    total_amount: str               # Decimal string
    year_fraction: float            # For audit
    discount_factor: float          # For audit
    present_value: str              # Decimal string
    coupon_excluded: bool = False   # True if ex-coupon excluded this coupon
```

### 5.2 Pricing Result

```python
class PricingResult(BaseModel):
    bond_id: str
    clean_price: str
    dirty_price: str
    accrued_interest: str
    yield_to_maturity: str
    macaulay_duration: float
    modified_duration: float
    convexity: float
    dv01: str
    cash_flows: List[CashFlow]
    pricing_method: str = "YIELD_DISCOUNTING"
    day_count: DayCountConvention
    compounding: CompoundingFrequency
    business_day_convention: BusinessDayConvention
    calendar: CalendarCode
    settlement_date: date
    status: PricingStatus
    error_message: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
```

### 5.3 Analytics Result

```python
class AnalyticsResult(BaseModel):
    bond_id: str
    yield_to_maturity: str
    macaulay_duration: float
    modified_duration: float
    convexity: float
    dv01: str
    price_sensitivity: Optional[SensitivityResult] = None
    demand_elasticity: Optional[ElasticityResult] = None
    status: PricingStatus
    error_message: Optional[str] = None
```

### 5.4 Sensitivity Result

```python
class SensitivityResult(BaseModel):
    base_price: str
    scenarios: Dict[str, ScenarioResult]
    
class ScenarioResult(BaseModel):
    price: str
    price_change: str
    yield_shift_bps: int
```

### 5.5 Elasticity Result (Corrected: No Optimal Price)

```python
class ElasticityResult(BaseModel):
    reference_price: str
    reference_quantity: str
    elasticity: str
    current_price: str
    implied_quantity: str
    revenue_at_current: str
    # No optimal_price or optimal_revenue - constant elasticity has no interior maximum
```

### 5.6 Yield Solver Result

```python
class YieldSolverResult(BaseModel):
    bond_id: str
    yield_rate: str            # Best estimate; only a root when converged=True
    compounding: CompoundingFrequency
    iterations: int            # Newton + Brent-Dekker + bisection candidate steps
    converged: bool
    final_residual: float      # Absolute |P_calc - P_market|
    solver_status: SolverStatus
    error_message: Optional[str] = None
```

The solver core returns this result for every terminal status. `error_message` is empty for `CONVERGED` and populated for every non-converged terminal status. At the HTTP boundary, return the result normally for `CONVERGED`. For `MAX_ITER`, `DOMAIN_ERROR`, or `BRACKET_FAILED`, return HTTP 422 with `SOLVER_DID_NOT_CONVERGE`; put the serialized `YieldSolverResult` (including status, best estimate, iteration count, and residual) in `ErrorResponse.error.details`.

### 5.7 Curve Validation Result

```python
class CurveValidationResult(BaseModel):
    curve_id: str
    valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    node_count: int
    tenor_range: str  # e.g., "1M - 30Y"
```

### 5.8 Curve Pricing Response

```python
class CurvePricingResponse(BaseModel):
    bond_id: str
    clean_price: str
    dirty_price: str
    accrued_interest: str
    discount_curve_id: str
    cash_flows: List[CashFlow]
    settlement_date: date
    status: PricingStatus
    error_message: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
```

### 5.9 Batch Response

```python
class BatchPricingResponse(BaseModel):
    results: List[PricingResult]
    summary: BatchSummary

class BatchSummary(BaseModel):
    total: int
    succeeded: int
    failed: int
    validation_errors: int
    calculation_errors: int
```

### 5.10 Error Response

```python
class ErrorResponse(BaseModel):
    error: ErrorDetail

class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    request_id: Optional[str] = None
```

### 5.11 Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `VALIDATION_ERROR` | 400 | Input validation failed |
| `INVALID_DATE` | 400 | Date parsing or logic error |
| `INVALID_CURRENCY` | 400 | Currency code is not exactly three ASCII letters |
| `UNSUPPORTED_CURRENCY` | 400 | Currency code has no entry in the loaded precision registry |
| `INVALID_YIELD` | 400 | Yield or caller-supplied initial guess outside the supported domain/search interval |
| `MATURITY_BEFORE_SETTLEMENT` | 400 | Settlement after maturity |
| `YIELD_UNDEFINED_AT_MATURITY` | 400 | Yield solving requested on or after maturity |
| `SETTLEMENT_BEFORE_ISSUE` | 400 | Settlement before issue date |
| `UNSUPPORTED_CONVENTION` | 400 | Unknown enum value |
| `SOLVER_DID_NOT_CONVERGE` | 422 | Yield solver failed |
| `CALCULATION_ERROR` | 500 | Internal calculation failure |
| `CALENDAR_NOT_FOUND` | 404 | Calendar code not registered |
| `CURVE_NOT_FOUND` | 404 | Discount curve ID not found |
| `CURVE_VALIDATION_ERROR` | 400 | Curve validation failed |
| `CURVE_CURRENCY_MISMATCH` | 400 | Bond currency differs from the resolved discount-curve currency |
| `MISSING_CURVE_ID` | 400 | discount_curve_id required for CURVE_BASED |

---

## 6. Example Requests/Responses

### 6.1 Pricing Request (Yield-Based)

```json
{
  "bond": {
    "bond_id": "US_TREASURY_2031",
    "instrument_type": "FIXED_RATE",
    "face_value": "1000.00",
    "coupon_rate": "0.08",
    "issue_date": "2026-01-15",
    "maturity_date": "2031-01-15",
    "coupon_frequency": 2,
    "day_count": "ACT_ACT_ISDA",
    "business_day_convention": "MODIFIED_FOLLOWING",
    "calendar": "US",
    "currency": "USD"
  },
  "settlement_date": "2026-03-15",
  "yield_rate": "0.075",
  "compounding": "SEMIANNUAL"
}
```

### 6.2 Pricing Request (Curve-Based)

```json
{
  "bond": {
    "bond_id": "US_TREASURY_2031",
    "instrument_type": "FIXED_RATE",
    "face_value": "1000.00",
    "coupon_rate": "0.08",
    "issue_date": "2026-01-15",
    "maturity_date": "2031-01-15",
    "coupon_frequency": 2,
    "day_count": "ACT_ACT_ISDA",
    "business_day_convention": "MODIFIED_FOLLOWING",
    "calendar": "US",
    "currency": "USD"
  },
  "settlement_date": "2026-03-15",
  "yield_rate": "0.075",
  "compounding": "SEMIANNUAL",
  "pricing_mode": "CURVE_BASED",
  "discount_curve_id": "USD_OIS_2026-03-15"
}
```

### 6.3 Discount Curve Input

```json
{
  "curve_id": "USD_OIS_2026-03-15",
  "currency": "USD",
  "valuation_date": "2026-03-15",
  "curve_type": "ZERO_RATES",
  "nodes": [
    {"tenor": "1M", "value": "0.045"},
    {"tenor": "3M", "value": "0.046"},
    {"tenor": "6M", "value": "0.047"},
    {"tenor": "1Y", "value": "0.048"},
    {"tenor": "2Y", "value": "0.049"},
    {"tenor": "5Y", "value": "0.050"},
    {"tenor": "10Y", "value": "0.051"},
    {"tenor": "30Y", "value": "0.052"}
  ],
  "interpolation": "LINEAR_ZERO",
  "day_count": "ACT_360",
  "compounding": "SEMIANNUAL"
}
```

### 6.4 Pricing Response

```json
{
  "bond_id": "US_TREASURY_2031",
  "clean_price": "1025.42",
  "dirty_price": "1032.09",
  "accrued_interest": "6.67",
  "yield_to_maturity": "0.075",
  "macaulay_duration": 4.12,
  "modified_duration": 3.97,
  "convexity": 19.82,
  "dv01": "0.41",
  "cash_flows": [
    {
      "period": 1,
      "payment_date": "2026-07-15",
      "accrual_start_date": "2026-01-15",
      "accrual_end_date": "2026-07-15",
      "coupon_amount": "40.00",
      "principal_amount": "0.00",
      "total_amount": "40.00",
      "year_fraction": 0.4986,
      "discount_factor": 0.9632,
      "present_value": "38.53",
      "coupon_excluded": false
    }
  ],
  "pricing_method": "YIELD_DISCOUNTING",
  "day_count": "ACT_ACT_ISDA",
  "compounding": "SEMIANNUAL",
  "business_day_convention": "MODIFIED_FOLLOWING",
  "calendar": "US",
  "settlement_date": "2026-03-15",
  "status": "SUCCESS"
}
```

### 6.5 Validation Error Response

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid bond parameters",
    "details": {
      "field_errors": [
        {"field": "coupon_rate", "message": "Fixed-rate bond must have coupon_rate > 0"},
        {"field": "maturity_date", "message": "Maturity date must be after issue date"}
      ]
    },
    "request_id": "req_abc123"
  }
}
```

---

## 7. Acceptance Criteria

| ID | Requirement | Test |
|----|-------------|------|
| SCHEMA-01 | All enums reject unknown values | 400 with VALIDATION_ERROR |
| SCHEMA-02 | Decimal fields accept string format | "1000.00" parsed correctly |
| SCHEMA-03 | Negative yields accepted for valid domain | -0.005 works with semi-annual |
| SCHEMA-04 | Yield domain validation rejects y ≤ -m | -0.51 with semi-annual → 400 |
| SCHEMA-05 | Settlement after maturity rejected | 400 MATURITY_BEFORE_SETTLEMENT |
| SCHEMA-06 | Settlement before issue rejected | 400 SETTLEMENT_BEFORE_ISSUE |
| SCHEMA-07 | Batch request size limited | >10000 → 400 |
| SCHEMA-08 | Response includes convention traceability | All convention fields present |
| SCHEMA-09 | Cash flows include contractual + adjusted dates | Both date types in each CF |
| SCHEMA-10 | Error responses follow standard format | ErrorResponse schema |
| SCHEMA-11 | Pydantic v2 validation used | No custom validators for basic types |
| SCHEMA-12 | Mutable defaults use default_factory | warnings: List[str] = Field(default_factory=list) |
| SCHEMA-13 | COMPOUNDING_PERIODS mapping used in validation | Yield domain check uses mapping |
| SCHEMA-14 | Elasticity result omits optimal_price | No optimal_price field in response |
| SCHEMA-15 | Curve-based pricing requires discount_curve_id | 400 MISSING_CURVE_ID |
| SCHEMA-16 | Market data schemas validate curve nodes and curve-type requirements | Min 2 nodes, valid tenors, ordered; compounding required only for rate-based curve types |
| SCHEMA-17 | Currency precision in output rounding | Registry-derived: USD → 2, JPY → 0, KWD → 3 decimals |
| SCHEMA-18 | Bond and all curve/market-data currency inputs normalize consistently | `" usd "` becomes `"USD"` before registry lookup for bonds, discount curves, yield curves and market-data envelope |
| SCHEMA-19 | Unsupported currency rejected without fallback | Unregistered valid-format code → 400 UNSUPPORTED_CURRENCY |
| SCHEMA-20 | Currency override configuration is validated at startup | Invalid/unreadable JSON or invalid exponent fails startup; no silent fallback |)
    valuation_date: date
    # Supported here: ZERO_RATES, DISCOUNT_FACTORS and FORWARD_RATES.
    curve_type: CurveType = CurveType.ZERO_RATES
    nodes: List[CurveNodeInput] = Field(..., min_length=2)
    interpolation: InterpolationMethod = InterpolationMethod.LINEAR_ZERO
    day_count: DayCountConvention
    compounding: Optional[CompoundingFrequency] = None  # Required for ZERO_RATES/FORWARD_RATES; omitted for DISCOUNT_FACTORS
    source: Optional[str] = None
    timestamp: Optional[datetime] = None

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency_code(cls, value):
        return normalize_currency_code(value)

    @model_validator(mode="after")
    def validate_currency_and_curve_type(self):
        DEFAULT_CURRENCY_REGISTRY.get(self.currency)
        if self.curve_type == CurveType.PAR_RATES:
            raise ValueError("PAR_RATES must be supplied through YieldCurveInput")
        if self.curve_type in {CurveType.ZERO_RATES, CurveType.FORWARD_RATES} and self.compounding is None:
            raise ValueError("compounding is required for rate-based discount curves")
        if self.curve_type == CurveType.DISCOUNT_FACTORS and self.compounding is not None:
            raise ValueError("compounding must be omitted for discount-factor curves")
        return self
```

### 4.3 Yield Curve Input

```python
class YieldCurveInput(BaseModel):
    curve_id: str = Field(..., min_length=1, max_length=64)
    currency: str = Field(..., pattern=r'^[A-Z]{3}$')
    valuation_date: date
    curve_type: CurveType = CurveType.ZERO_RATES
    nodes: List[CurveNodeInput] = Field(..., min_length=2)
    interpolation: InterpolationMethod = InterpolationMethod.LINEAR_ZERO
    day_count: DayCountConvention
    compounding: CompoundingFrequency
    source: Optional[str] = None
    timestamp: Optional[datetime] = None
```

### 4.4 Market Data Input

```python
class MarketDataInput(BaseModel):
    as_of_date: date
    currency: str = Field(..., pattern=r'^[A-Za-z]{3}$')
    discount_curve: DiscountCurveInput
    yield_curves: Dict[str, YieldCurveInput] = Field(default_factory=dict)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency_code(cls, value):
        return normalize_currency_code(value)

    @model_validator(mode="after")
    def validate_currency_support(self):
        DEFAULT_CURRENCY_REGISTRY.get(self.currency)
        return self
```

### 4.5 Curve Pricing Request

```python
class CurvePricingRequest(BaseModel):
    bond: BondInput
    settlement_date: date
    discount_curve_id: str
    ex_coupon_days: Optional[int] = Field(None, ge=0, le=30)
    pricing_mode: PricingMode = PricingMode.CURVE_BASED
```

---

## 5. Response Models

### 5.1 Cash Flow Detail

```python
class CashFlow(BaseModel):
    period: int
    payment_date: date              # Adjusted payment date
    accrual_start_date: date        # Contractual
    accrual_end_date: date          # Contractual
    coupon_amount: str              # Decimal string
    principal_amount: str           # Decimal string (0 except maturity)
    total_amount: str               # Decimal string
    year_fraction: float            # For audit
    discount_factor: float          # For audit
    present_value: str              # Decimal string
    coupon_excluded: bool = False   # True if ex-coupon excluded this coupon
```

### 5.2 Pricing Result

```python
class PricingResult(BaseModel):
    bond_id: str
    clean_price: str
    dirty_price: str
    accrued_interest: str
    yield_to_maturity: str
    macaulay_duration: float
    modified_duration: float
    convexity: float
    dv01: str
    cash_flows: List[CashFlow]
    pricing_method: str = "YIELD_DISCOUNTING"
    day_count: DayCountConvention
    compounding: CompoundingFrequency
    business_day_convention: BusinessDayConvention
    calendar: CalendarCode
    settlement_date: date
    status: PricingStatus
    error_message: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
```

### 5.3 Analytics Result

```python
class AnalyticsResult(BaseModel):
    bond_id: str
    yield_to_maturity: str
    macaulay_duration: float
    modified_duration: float
    convexity: float
    dv01: str
    price_sensitivity: Optional[SensitivityResult] = None
    demand_elasticity: Optional[ElasticityResult] = None
    status: PricingStatus
    error_message: Optional[str] = None
```

### 5.4 Sensitivity Result

```python
class SensitivityResult(BaseModel):
    base_price: str
    scenarios: Dict[str, ScenarioResult]
    
class ScenarioResult(BaseModel):
    price: str
    price_change: str
    yield_shift_bps: int
```

### 5.5 Elasticity Result (Corrected: No Optimal Price)

```python
class ElasticityResult(BaseModel):
    reference_price: str
    reference_quantity: str
    elasticity: str
    current_price: str
    implied_quantity: str
    revenue_at_current: str
    # No optimal_price or optimal_revenue - constant elasticity has no interior maximum
```

### 5.6 Yield Solver Result

```python
class YieldSolverResult(BaseModel):
    bond_id: str
    yield_rate: str            # Best estimate; only a root when converged=True
    compounding: CompoundingFrequency
    iterations: int            # Newton + Brent-Dekker + bisection candidate steps
    converged: bool
    final_residual: float      # Absolute |P_calc - P_market|
    solver_status: SolverStatus
    error_message: Optional[str] = None
```

The solver core returns this result for every terminal status. `error_message` is empty for `CONVERGED` and populated for every non-converged terminal status. At the HTTP boundary, return the result normally for `CONVERGED`. For `MAX_ITER`, `DOMAIN_ERROR`, or `BRACKET_FAILED`, return HTTP 422 with `SOLVER_DID_NOT_CONVERGE`; put the serialized `YieldSolverResult` (including status, best estimate, iteration count, and residual) in `ErrorResponse.error.details`.

### 5.7 Curve Validation Result

```python
class CurveValidationResult(BaseModel):
    curve_id: str
    valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    node_count: int
    tenor_range: str  # e.g., "1M - 30Y"
```

### 5.8 Curve Pricing Response

```python
class CurvePricingResponse(BaseModel):
    bond_id: str
    clean_price: str
    dirty_price: str
    accrued_interest: str
    discount_curve_id: str
    cash_flows: List[CashFlow]
    settlement_date: date
    status: PricingStatus
    error_message: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
```

### 5.9 Batch Response

```python
class BatchPricingResponse(BaseModel):
    results: List[PricingResult]
    summary: BatchSummary

class BatchSummary(BaseModel):
    total: int
    succeeded: int
    failed: int
    validation_errors: int
    calculation_errors: int
```

### 5.10 Error Response

```python
class ErrorResponse(BaseModel):
    error: ErrorDetail

class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    request_id: Optional[str] = None
```

### 5.11 Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `VALIDATION_ERROR` | 400 | Input validation failed |
| `INVALID_DATE` | 400 | Date parsing or logic error |
| `INVALID_CURRENCY` | 400 | Currency code is not exactly three ASCII letters |
| `UNSUPPORTED_CURRENCY` | 400 | Currency code has no entry in the loaded precision registry |
| `INVALID_YIELD` | 400 | Yield or caller-supplied initial guess outside the supported domain/search interval |
| `MATURITY_BEFORE_SETTLEMENT` | 400 | Settlement after maturity |
| `YIELD_UNDEFINED_AT_MATURITY` | 400 | Yield solving requested on or after maturity |
| `SETTLEMENT_BEFORE_ISSUE` | 400 | Settlement before issue date |
| `UNSUPPORTED_CONVENTION` | 400 | Unknown enum value |
| `SOLVER_DID_NOT_CONVERGE` | 422 | Yield solver failed |
| `CALCULATION_ERROR` | 500 | Internal calculation failure |
| `CALENDAR_NOT_FOUND` | 404 | Calendar code not registered |
| `CURVE_NOT_FOUND` | 404 | Discount curve ID not found |
| `CURVE_VALIDATION_ERROR` | 400 | Curve validation failed |
| `MISSING_CURVE_ID` | 400 | discount_curve_id required for CURVE_BASED |

---

## 6. Example Requests/Responses

### 6.1 Pricing Request (Yield-Based)

```json
{
  "bond": {
    "bond_id": "US_TREASURY_2031",
    "instrument_type": "FIXED_RATE",
    "face_value": "1000.00",
    "coupon_rate": "0.08",
    "issue_date": "2026-01-15",
    "maturity_date": "2031-01-15",
    "coupon_frequency": 2,
    "day_count": "ACT_ACT_ISDA",
    "business_day_convention": "MODIFIED_FOLLOWING",
    "calendar": "US",
    "currency": "USD"
  },
  "settlement_date": "2026-03-15",
  "yield_rate": "0.075",
  "compounding": "SEMIANNUAL"
}
```

### 6.2 Pricing Request (Curve-Based)

```json
{
  "bond": {
    "bond_id": "US_TREASURY_2031",
    "instrument_type": "FIXED_RATE",
    "face_value": "1000.00",
    "coupon_rate": "0.08",
    "issue_date": "2026-01-15",
    "maturity_date": "2031-01-15",
    "coupon_frequency": 2,
    "day_count": "ACT_ACT_ISDA",
    "business_day_convention": "MODIFIED_FOLLOWING",
    "calendar": "US",
    "currency": "USD"
  },
  "settlement_date": "2026-03-15",
  "yield_rate": "0.075",
  "compounding": "SEMIANNUAL",
  "pricing_mode": "CURVE_BASED",
  "discount_curve_id": "USD_OIS_2026-03-15"
}
```

### 6.3 Discount Curve Input

```json
{
  "curve_id": "USD_OIS_2026-03-15",
  "currency": "USD",
  "valuation_date": "2026-03-15",
  "curve_type": "ZERO_RATES",
  "nodes": [
    {"tenor": "1M", "value": "0.045"},
    {"tenor": "3M", "value": "0.046"},
    {"tenor": "6M", "value": "0.047"},
    {"tenor": "1Y", "value": "0.048"},
    {"tenor": "2Y", "value": "0.049"},
    {"tenor": "5Y", "value": "0.050"},
    {"tenor": "10Y", "value": "0.051"},
    {"tenor": "30Y", "value": "0.052"}
  ],
  "interpolation": "LINEAR_ZERO",
  "day_count": "ACT_360",
  "compounding": "SEMIANNUAL"
}
```

### 6.4 Pricing Response

```json
{
  "bond_id": "US_TREASURY_2031",
  "clean_price": "1025.42",
  "dirty_price": "1032.09",
  "accrued_interest": "6.67",
  "yield_to_maturity": "0.075",
  "macaulay_duration": 4.12,
  "modified_duration": 3.97,
  "convexity": 19.82,
  "dv01": "0.41",
  "cash_flows": [
    {
      "period": 1,
      "payment_date": "2026-07-15",
      "accrual_start_date": "2026-01-15",
      "accrual_end_date": "2026-07-15",
      "coupon_amount": "40.00",
      "principal_amount": "0.00",
      "total_amount": "40.00",
      "year_fraction": 0.4986,
      "discount_factor": 0.9632,
      "present_value": "38.53",
      "coupon_excluded": false
    }
  ],
  "pricing_method": "YIELD_DISCOUNTING",
  "day_count": "ACT_ACT_ISDA",
  "compounding": "SEMIANNUAL",
  "business_day_convention": "MODIFIED_FOLLOWING",
  "calendar": "US",
  "settlement_date": "2026-03-15",
  "status": "SUCCESS"
}
```

### 6.5 Validation Error Response

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid bond parameters",
    "details": {
      "field_errors": [
        {"field": "coupon_rate", "message": "Fixed-rate bond must have coupon_rate > 0"},
        {"field": "maturity_date", "message": "Maturity date must be after issue date"}
      ]
    },
    "request_id": "req_abc123"
  }
}
```

---

## 7. Acceptance Criteria

| ID | Requirement | Test |
|----|-------------|------|
| SCHEMA-01 | All enums reject unknown values | 400 with VALIDATION_ERROR |
| SCHEMA-02 | Decimal fields accept string format | "1000.00" parsed correctly |
| SCHEMA-03 | Negative yields accepted for valid domain | -0.005 works with semi-annual |
| SCHEMA-04 | Yield domain validation rejects y ≤ -m | -0.51 with semi-annual → 400 |
| SCHEMA-05 | Settlement after maturity rejected | 400 MATURITY_BEFORE_SETTLEMENT |
| SCHEMA-06 | Settlement before issue rejected | 400 SETTLEMENT_BEFORE_ISSUE |
| SCHEMA-06 | Batch request size limited | >10000 → 400 |
| SCHEMA-07 | Response includes convention traceability | All convention fields present |
| SCHEMA-08 | Cash flows include contractual + adjusted dates | Both date types in each CF |
| SCHEMA-09 | Error responses follow standard format | ErrorResponse schema |
| SCHEMA-10 | Pydantic v2 validation used | No custom validators for basic types |
| SCHEMA-11 | Mutable defaults use default_factory | warnings: List[str] = Field(default_factory=list) |
| SCHEMA-12 | COMPOUNDING_PERIODS mapping used in validation | Yield domain check uses mapping |
| SCHEMA-13 | Elasticity result omits optimal_price | No optimal_price field in response |
| SCHEMA-13 | Curve-based pricing requires discount_curve_id | 400 MISSING_CURVE_ID |
| SCHEMA-14 | Market data schemas validate curve nodes | Min 2 nodes, valid tenors, ordered |
| SCHEMA-15 | Currency precision in output rounding | Registry-derived: USD → 2, JPY → 0, KWD → 3 decimals |
| SCHEMA-16 | Bond and market-data currency inputs normalize consistently | `" usd "` becomes `"USD"` before registry lookup |
| SCHEMA-17 | Unsupported currency rejected without fallback | Unregistered valid-format code → 400 UNSUPPORTED_CURRENCY |
| SCHEMA-18 | Currency override configuration is validated at startup | Invalid/unreadable JSON or invalid exponent fails startup; no silent fallback |