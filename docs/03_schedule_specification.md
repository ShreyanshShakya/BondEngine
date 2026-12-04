# BondForge – Coupon Schedule Generation Specification

**Version:** 1.2.1  
**Status:** Runtime schedule and calendar primitives implemented in PR #19; 199 base tests and 244 tests with QuantLib 1.44 passed, including three direct QuantLib schedule date comparisons. Built-in official holiday datasets remain caller-supplied. See [validation status](09_validation_status.md).  
**Phase:** 1 – Financial Specification Hardening and Validation

---

## 1. Architectural Principle

**Contractual and adjusted schedules are separate data structures.**

```
Contractual Schedule (Accrual Dates)
        |
        |-- Period 1: accrual_start, accrual_end, unadjusted_payment_date
        |-- Period 2: ...
        |-- Period N: ...
        |
        v
Business-Day Adjustment
        |
        v
Actual Payment Schedule (Payment Dates)
        |
        |-- Period 1: adjusted_payment_date
        |-- Period 2: ...
        |-- Period N: ...
```

This preserves accrual integrity while adjusting actual cash-flow dates.

---

## 2. Canonical Schedule Model

### 2.1 Contractual Coupon Period

```python
@dataclass
class ContractualCouponPeriod:
    period_index: int                    # 1-based
    accrual_start_date: date             # Unadjusted, inclusive
    accrual_end_date: date               # Unadjusted, exclusive (== maturity_date for final period)
    unadjusted_payment_date: date        # Unadjusted
    coupon_rate: Decimal                 # Annual rate
    face_value: Decimal                  # Principal
    day_count: DayCountConvention        # For year fraction
    is_stub: bool                        # True if first/last irregular
    stub_type: Optional[StubType]        # SHORT_FIRST, LONG_FIRST, etc.
    year_fraction: Decimal               # Precomputed using day_count
    reference_periods: List[Tuple[date, date]]     # Complete nominal periods for ACT/ACT ICMA; empty otherwise
```

### 2.1.1 Accrual Interval and Termination-Date Semantics

Every contractual coupon period uses the half-open accrual interval
`[accrual_start_date, accrual_end_date)`: the start date is included and the end date is excluded. The final contractual period ends at `maturity_date`, so its `accrual_end_date` equals the bond's maturity/termination date; no extra calendar day is added.

For `THIRTY_E_360_ISDA`, pass the period's `accrual_end_date` as `end` and the bond's contractual `maturity_date` as `termination_date`. The engine applies the February month-end exception only when `end == termination_date`; day-31 adjustments always apply. This avoids confusing the maturity date with the following calendar day.

```python
year_fraction = year_fraction_30e_360_isda(
    contractual_period.accrual_start_date,
    contractual_period.accrual_end_date,
    termination_date=bond.maturity_date,
)
```

The production day-count API returns `Decimal` values. Keep the year fraction as Decimal when multiplying coupon rates and face values; convert only at external interfaces that explicitly require a floating-point value.

### 2.1.2 ACT/ACT ICMA Nominal Reference-Period Construction

`reference_periods` contains every complete nominal determination period that intersects the contractual accrual interval. The periods are unadjusted, ordered, non-overlapping, contiguous across the accrual interval, and may extend beyond the actual coupon stub.

```python
def build_icma_reference_periods(period, period_index, period_count, frequency, end_of_month_rule):
    months = 12 // frequency
    refs = []

    if not period.is_stub:
        return [(period.accrual_start_date, period.accrual_end_date)]

    # First stub (or a bond with a single accrual period):
    # build backwards from the first coupon / accrual end.
    if period_index == 0:
        quasi_end = period.accrual_end_date
        while quasi_end > period.accrual_start_date:
            quasi_start = add_months_unadjusted(
                quasi_end, -months, end_of_month_rule
            )
            refs.append((quasi_start, quasi_end))
            quasi_end = quasi_start
        return list(reversed(refs))

    # Final stub: build forwards from the final stub's accrual start.
    if period_index == period_count - 1:
        quasi_start = period.accrual_start_date
        while quasi_start < period.accrual_end_date:
            quasi_end = add_months_unadjusted(
                quasi_start, months, end_of_month_rule
            )
            refs.append((quasi_start, quasi_end))
            quasi_start = quasi_end
        return refs

    raise ValueError("Irregular ACT/ACT ICMA period must be first or final")

```

`add_months_unadjusted` must apply the same contractual month-end rule used by the schedule generator. Do not apply holiday calendars or business-day adjustments when constructing nominal reference periods. Store full nominal periods: for example, a short first stub ending 2025-04-15 at semi-annual frequency uses the reference period 2024-10-15 to 2025-04-15, even if the actual accrual begins on 2025-01-15.

A first stub is anchored backwards from its first coupon date. A final stub is anchored forwards from its accrual start date. If the bond has a single short accrual period, use the first-period/backward rule. The generated list must satisfy the coverage and continuity checks in §1.2 of `02_financial_conventions.md`.

### 2.2 Adjusted Payment Period

```python
@dataclass
class AdjustedPaymentPeriod:
    period_index: int
    contractual_period: ContractualCouponPeriod
    adjusted_payment_date: date          # After business-day adjustment
    ex_coupon_date: Optional[date]       # If ex_coupon_days > 0
    coupon_amount: Decimal               # Calculated using contractual accrual dates
    face_value: Decimal                  # Explicit field – copy from contractual_period.face_value
    is_final: bool                       # Explicit field – set during construction
    
    def to_cashflow(self, eligible: bool = True) -> CashFlow:
        """Convert to cash flow. If not eligible, coupon = 0 but principal retained."""
        coupon = self.coupon_amount if eligible else Decimal("0")
        principal = self.face_value if self.is_final else Decimal("0")
        return CashFlow(
            period=self.period_index,
            payment_date=self.adjusted_payment_date,
            coupon_amount=coupon,
            principal_amount=principal,
            total_amount=coupon + principal,
            year_fraction=self.contractual_period.year_fraction
        )
```

### 2.3 Full Schedule

```python
@dataclass
class CouponSchedule:
    bond_id: str
    contractual_periods: List[ContractualCouponPeriod]
    adjusted_periods: List[AdjustedPaymentPeriod]
    issue_date: date
    maturity_date: date
    frequency: int
    day_count: DayCountConvention
    business_day_convention: BusinessDayConvention
    calendar: Calendar
    ex_coupon_days: int
    ex_coupon_convention: ExCouponConvention  # CALENDAR_DAYS, BUSINESS_DAYS, MARKET_SPECIFIC
    generation_mode: GenerationMode
    
    def get_eligible_cashflows(self, settlement_date: date) -> List[CashFlow]:
        """
        Returns cash flows the BUYER is entitled to receive.
        Excludes coupons where settlement is in ex-coupon period.
        Principal at maturity is ALWAYS eligible.
        """
        eligible = []
        for period in self.adjusted_periods:
            ex_date = period.ex_coupon_date
            coupon_eligible = not (
                ex_date is not None 
                and settlement_date >= ex_date
            )
            
            # Settlement on or before payment date: cash flow is eligible
            # Settlement after payment date: cash flow already paid
            payment_eligible = period.adjusted_payment_date >= settlement_date
            
            if not payment_eligible:
                continue
                
            eligible.append(period.to_cashflow(eligible=coupon_eligible))
        return eligible
```

---

## 3. Schedule Generation Modes

| Mode | Description | Use Case |
|------|-------------|----------|
| `BACKWARD` | Generate from maturity backward to issue | Standard bonds |
| `FORWARD` | Generate from issue forward to maturity | Bonds with explicit first coupon date |

**Default:** `BACKWARD`

---

## 4. Backward Generation Algorithm (Corrected)

### 4.1 Precise Algorithm

```
Input: issue_date, maturity_date, frequency, end_of_month_rule
Output: List of contractual coupon periods (ascending by accrual_start)

1. Initialize empty list: periods = []
2. current_end = maturity_date
3. while True:
     current_start = subtract_months(current_end, 12 / frequency)
     
     # Month-end rule: if current_end is month-end, current_start should be month-end
     if end_of_month_rule and is_month_end(current_end):
         current_start = end_of_month(current_start)
     
     # Stop condition: current_start <= issue_date
     if current_start <= issue_date:
         # Final (first) period: accrual starts at issue_date
         first_start = issue_date
         first_end = current_end
         periods.append(Period(first_start, first_end, first_end))
         break
     
     # Regular period
     periods.append(Period(current_start, current_end, current_end))
     current_end = current_start

4. Reverse periods list to ascending order by accrual_start
5. Set unadjusted_payment_date = accrual_end_date for each period
6. For ACT/ACT ICMA, assign the complete nominal reference-period list to each contractual period using §2.1.2. The first stub is anchored backwards from its first coupon date; the final stub is anchored forwards from its accrual start.
7. Return periods
```

### 4.2 Key Properties

| Property | Guarantee |
|----------|-----------|
| First period | `accrual_start == issue_date` |
| Last period | `accrual_end == maturity_date` |
| Maturity | Appears exactly once as `accrual_end` of last period |
| No duplicates | All `unadjusted_payment_date` values unique |
| Strictly ascending | `accrual_start[i] < accrual_start[i+1]` |

### 4.3 Month-End Handling (Backward)

| `end_of_month_rule` | Behavior |
|---------------------|----------|
| `False` (default) | `2026-07-31` - 6 months = `2026-01-31`; previous = `2025-07-31` |
| `True` | If maturity is month-end, ALL coupon dates are month-ends |

**Rule:** When `end_of_month_rule = True`, the month-end property propagates backward from maturity. If maturity is 31st, all coupon dates fall on month-ends (28th/29th/30th/31st as appropriate).

---

## 5. Forward Generation Algorithm

### 5.1 Precise Algorithm

```
Input: issue_date, maturity_date, frequency, end_of_month_rule, first_coupon_date (optional)
Output: List of contractual coupon periods (ascending)

1. If first_coupon_date provided:
     first_end = first_coupon_date
   Else:
     first_end = add_months(issue_date, 12 / frequency)
     if end_of_month_rule and is_month_end(issue_date):
         first_end = end_of_month(first_end)

2. periods = [Period(issue_date, first_end, first_end)]
3. current_end = first_end

4. while current_end < maturity_date:
     next_end = add_months(current_end, 12 / frequency)
     
     if end_of_month_rule and is_month_end(current_end):
         next_end = end_of_month(next_end)
     
     if next_end >= maturity_date:
         # Final period ends at maturity
         periods.append(Period(current_end, maturity_date, maturity_date))
         break
     
     periods.append(Period(current_end, next_end, next_end))
     current_end = next_end

5. For ACT/ACT ICMA, assign the complete nominal reference-period list to each contractual period using §2.1.2. The first stub is anchored backwards from its first coupon date; the final stub is anchored forwards from its accrual start.
6. Return periods
```

---

## 6. Stub Period Handling

### 6.1 Stub Types

| Type | Description | Accrual Period Length |
|------|-------------|----------------------|
| `SHORT_FIRST` | First period shorter than regular | < regular |
| `LONG_FIRST` | First period longer than regular | > regular |
| `SHORT_LAST` | Final period shorter than regular | < regular |
| `LONG_LAST` | Final period longer than regular | > regular |

### 6.2 First Coupon Date (`first_coupon_date`)

- **Provided:** Overrides regular backward/forward generation for first period
- **Not provided:** Regular generation applies
- **Validation:** Must be > issue_date and < maturity_date

### 6.3 Last Coupon Date (`last_coupon_date`)

- **Provided:** Overrides regular generation for final period
- **Not provided:** Maturity date is final coupon date
- **Validation:** Must be > issue_date and ≤ maturity_date

### 6.4 Stub Convention Resolution

| Provided Parameters | Resulting Schedule |
|---------------------|-------------------|
| Neither first nor last | Regular periods throughout |
| `first_coupon_date` only | Short/long first stub; regular thereafter |
| `last_coupon_date` only | Regular until last stub |
| Both | Short/long first stub, regular middle, short/long last stub |

### 6.5 Duplicate Date Prevention

**Rule:** After generating all periods, verify no duplicate `unadjusted_payment_date` values. If duplicates found (can occur when stub dates coincide with regular dates), merge periods by extending the earlier period's `accrual_end` and removing the duplicate. Raise validation error if merging would change contractual economics.

### 6.6 Explicit Coupon Date Conflicts

| Conflict | Resolution |
|----------|------------|
| `first_coupon_date` inconsistent with `generation_mode` | Use explicit date; emit warning |
| `first_coupon_date` ≥ `last_coupon_date` | Validation error |
| `last_coupon_date` > `maturity_date` | Validation error |
| Maturity < one nominal period | Single period: issue_date → maturity_date |

---

## 7. Ex-Coupon Period Handling

### 7.1 Definition

An **ex-coupon period** is the interval before a coupon payment during which the bond trades *without* entitlement to the upcoming coupon.

### 7.2 Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `ex_coupon_days` | Integer | 0 | Days before coupon date when ex-coupon applies |
| `ex_coupon_convention` | Enum | `CALENDAR_DAYS` | `CALENDAR_DAYS`, `BUSINESS_DAYS`, `MARKET_SPECIFIC` |

### 7.3 Ex-Coupon Date Calculation

**CALENDAR_DAYS:**
```
ex_coupon_date = adjusted_payment_date - timedelta(days=ex_coupon_days)
```

**BUSINESS_DAYS:**
```
ex_coupon_date = subtract_business_days(adjusted_payment_date, ex_coupon_days, calendar)
```

**MARKET_SPECIFIC:** Delegates to market-specific module

**Endpoint Treatment:** Ex-coupon date is the first date where the bond trades ex-coupon. Settlement ON the ex-coupon date = ex-coupon (buyer not entitled).

### 7.4 Coupon Entitlement Rules

| Settlement Date | Coupon Eligible? | Principal Eligible? | Accrued Interest |
|-----------------|------------------|---------------------|------------------|
| `settlement < ex_coupon_date` | Yes | If final, yes | Standard AI (positive) |
| `settlement ≥ ex_coupon_date` | **No** | If final, yes | **Negative AI** |

### 7.5 Accrued Interest During Ex-Coupon Period

```
If settlement_date ≥ ex_coupon_date:
    AI = -Coupon_Amount * (
        year_fraction(settlement_date, payment_date, day_count)
        / full_period_year_fraction
    )
Else:
    AI = Coupon_Amount * (
        year_fraction(last_coupon_date, settlement_date, day_count)
        / full_period_year_fraction
    )
```

**Critical:** 
- Uses actual `settlement_date` (not `ex_coupon_date`) for negative AI calculation
- Negative accrued interest is valid and must be supported
- `full_period_year_fraction` = year fraction of the full coupon period (accrual_start to accrual_end)

### 7.6 Ex-Coupon Impact on Cash Flows

When pricing with settlement in an ex-coupon period:
1. The **coupon** for that period is excluded from buyer's cash flows (seller retains it)
2. The **principal** at maturity is ALWAYS included in buyer's cash flows
3. Accrued interest is negative (buyer compensates seller for accrued coupon)

```python
def get_eligible_cashflows(schedule, settlement_date):
    eligible = []
    for period in schedule.adjusted_periods:
        ex_date = period.ex_coupon_date
        coupon_eligible = not (ex_date and settlement_date >= ex_date)
        
        payment_eligible = period.adjusted_payment_date >= settlement_date
        if not payment_eligible:
            continue
            
        eligible.append(period.to_cashflow(eligible=coupon_eligible))
    return eligible
```

---

## 8. Business-Day Adjustment

### 8.1 Application Rules

| Date Type | Adjustment Applied? |
|-----------|---------------------|
| Contractual accrual dates | **Never** |
| Unadjusted payment dates | **Yes** → adjusted_payment_date |
| Maturity payment date | **Yes** |
| Ex-coupon date | **No** (calendar/business days from adjusted payment) |
| Settlement date | **No** (provided as-is) |

### 8.2 Contractual vs Adjusted Separation

The contractual schedule is generated first and never modified. Business-day adjustment creates a parallel adjusted schedule that references the contractual periods. This ensures:

- Year fractions use contractual accrual dates
- ACT/ACT ICMA reference periods use contractual dates
- Accrued interest uses contractual dates
- Only actual payment dates are adjusted

---

## 9. Leap Year Handling

- **ACT conventions:** Actual days counted (Feb 29 exists in leap years)
- **30/360 conventions:** February treated as 30 days; Feb 29 → Feb 30 → adjusted to 30
- **Month-end rule:** `2024-02-29` + 1 year = `2025-02-28` (not 29)

---

## 10. Settlement on Coupon Date

| Scenario | Coupon Eligible | AI |
|----------|-----------------|-----|
| Settlement = coupon date (regular, non-ex) | Yes | 0 |
| Settlement = coupon date (ex-coupon) | No | Negative |
| Settlement between coupon dates | Yes | Standard positive |

---

## 11. Reference Periods for ACT/ACT ICMA

The former single-reference-period rule (period N-1 for backward generation or period 1 for forward generation) is superseded by §2.1.2 and is not sufficient for irregular coupon periods.

For each contractual period using ACT/ACT ICMA, store the full ordered `reference_periods` list generated under §2.1.2. Regular periods have one nominal period; short and long first/final stubs may require one or more complete quasi-coupon periods. Do not collapse a stub to one adjacent regular coupon period or store only one `reference_period` tuple.

**SCH-17:** The schedule's reference-period list must cover every date in the contractual accrual interval exactly once, and each reference period must retain its complete unadjusted nominal boundaries.

---

## 12. Acceptance Criteria

| ID | Requirement | Test |
|----|-------------|------|
| SCH-01 | Backward: first period starts at issue_date | First period accrual_start == issue_date |
| SCH-02 | Backward: no duplicate maturity | Maturity appears only as last period's accrual_end |
| SCH-03 | Forward generation from first_coupon_date | First coupon respected |
| SCH-04 | end_of_month_rule=True preserves month-ends (backward) | Maturity 31st → all coupons month-ends |
| SCH-05 | Short first stub (first_coupon_date early) | First period < regular |
| SCH-06 | Long first stub (first_coupon_date late) | First period > regular |
| SCH-07 | Short last stub (last_coupon_date early) | Final period < regular |
| SCH-08 | Long last stub (last_coupon_date late) | Final period > regular |
| SCH-09 | Contractual vs adjusted dates separated | Adjusted dates differ on holidays |
| SCH-10 | Ex-coupon produces negative AI | Settlement in ex-period → AI < 0 |
| SCH-11 | Ex-coupon excludes coupon from buyer's CFs | Next coupon skipped in eligible CFs |
| SCH-12 | Ex-coupon does NOT exclude principal | Final principal always in eligible CFs |
| SCH-13 | Leap year Feb 29 handled per convention | ACT counts 29; 30/360 treats as 30 |
| SCH-14 | Schedule dates strictly ascending | No duplicate or out-of-order dates |
| SCH-15 | Maturity always final payment | Last period accrual_end == maturity |
| SCH-16 | No duplicate unadjusted payment dates | All unadjusted_payment_date unique |
| SCH-17 | Complete ACT/ACT ICMA nominal reference-period list assigned | Full quasi-period list covers each accrual interval exactly once, including first/final stubs |
| SCH-18 | QuantLib schedule comparison passes | Same dates, same conventions |