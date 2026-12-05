# BondForge – Financial Conventions Specification

**Version:** 1.2.1  
**Status:** All seven production day-count conventions are implemented in `bondforge.day_count`; 207 tests and 42 direct QuantLib 1.44 comparisons passed in PR #18. The 86-case regression harness also passed. See [validation status](09_validation_status.md).  
**Phase:** 1 – Financial Specification Hardening and Validation

---

## 1. Day-Count Conventions

Seven core conventions are specified and implemented. The production API returns `Decimal` year fractions, uses half-open accrual intervals, and requires explicit ICMA nominal reference periods and the 30E/360 ISDA contractual termination date. Unit, property, and direct QuantLib reference results are tracked in the validation register.

### 1.1 Convention Identifiers

| Code | Name | Alias |
|------|------|-------|
| `ACT_ACT_ISDA` | Actual/Actual ISDA | `ACT/ACT ISDA` |
| `ACT_ACT_ICMA` | Actual/Actual ICMA | `ACT/ACT ICMA` |
| `ACT_360` | Actual/360 | `ACT/360` |
| `ACT_365_FIXED` | Actual/365 Fixed | `ACT/365F`, `ACT/365 Fixed` |
| `THIRTY_360_US` | 30/360 US | `30/360 US`, `30U/360` |
| `THIRTY_E_360` | 30E/360 (European) | `30E/360` |
| `THIRTY_E_360_ISDA` | 30E/360 ISDA | `30E/360 ISDA` |

**Optional extension:** `THIRTY_E_PLUS_360` (30E+/360) – not required for v1.2.1.

---

### 1.2 Year Fraction Definitions

Let `d1 = (Y1, M1, D1)` and `d2 = (Y2, M2, D2)` with `d1 â‰¤ d2`.

All algorithms use **half-open intervals** `[start, end)` internally for day counting to avoid boundary-day ambiguity, then convert to the convention's specific treatment.

#### ACT/ACT ISDA (Corrected – Year-Boundary Decomposition with Half-Open Intervals)

**Algorithm:**
```
function year_fraction_act_act_isda(d1, d2):
    if d1 == d2: return 0.0
    if d1 > d2: raise ValueError("d1 must be <= d2")

    yf = 0.0
    current = d1

    for year in range(d1.year, d2.year + 1):
        year_start = date(year, 1, 1)
        year_end_exclusive = date(year + 1, 1, 1)

        segment_start = max(current, year_start)
        segment_end = min(d2, year_end_exclusive)

        if segment_start < segment_end:
            # Half-open interval [segment_start, segment_end): end is excluded.
            actual_days = (segment_end - segment_start).days
            denominator = 366 if is_leap_year(year) else 365
            yf += actual_days / denominator

        current = year_end_exclusive

    return yf
```

**Key properties:**
- Splits at **every** January 1 boundary
- Each segment uses its calendar year's actual days (365 or 366)
- Correctly handles multi-year intervals, leap years, and cross-year boundaries

#### ACT/ACT ICMA (Actual/Actual ICMA, Reference-Period Decomposition)

**Required inputs:**
- `accrual_start`, `accrual_end`: The half-open accrual interval `[accrual_start, accrual_end)`.
- `reference_periods`: An ordered list of complete nominal (quasi-coupon) periods `[(ref_start_1, ref_end_1), ...]` that are contiguous and collectively cover the accrual interval. These are not clipped to the actual stub boundaries.
- `frequency`: Coupon periods per year: 1, 2, 4, or 12.

All dates are unadjusted contractual dates. The start date is included and the end date is excluded. Day counts are calculated using date differences; neither numerator nor denominator uses an inclusive `+1`.

**Formula:**

For every nominal reference period `R_j = [r_start_j, r_end_j)` that overlaps the accrual interval, define the intersection:

```
segment_start_j = max(accrual_start, r_start_j)
segment_end_j   = min(accrual_end, r_end_j)
segment_days_j  = (segment_end_j - segment_start_j).days
reference_days_j = (r_end_j - r_start_j).days
```

Then:

```
year_fraction = Î£ [ segment_days_j / (reference_days_j Ã— frequency) ]
```

A regular coupon period therefore has year fraction `1 / frequency`. An irregular period is split over one or more complete nominal reference periods; each segment uses the actual day count of its own nominal period in the denominator. Do not reuse one reference-period denominator across all segments of a long stub.

**Algorithm:**
```
function year_fraction_act_act_icma(accrual_start, accrual_end, reference_periods, frequency):
    if accrual_start > accrual_end:
        raise ValueError("accrual_start must be <= accrual_end")
    if accrual_start == accrual_end:
        return 0.0
    if frequency not in {1, 2, 4, 12}:
        raise ValueError("Unsupported coupon frequency")
    if reference_periods is empty:
        raise ValueError("ACT/ACT ICMA requires nominal reference periods")

    # Validate the ordered reference-period sequence.
    for each (ref_start, ref_end) in reference_periods:
        require ref_start < ref_end
        require periods are ordered and do not overlap

    covered_until = accrual_start
    yf = 0.0

    for each (ref_start, ref_end) in reference_periods:
        segment_start = max(accrual_start, ref_start)
        segment_end = min(accrual_end, ref_end)

        if segment_start >= segment_end:
            continue

        # Any uncovered date indicates missing determination-period input.
        if segment_start != covered_until:
            raise ValueError("Reference periods do not contiguously cover accrual")

        segment_days = (segment_end - segment_start).days
        reference_days = (ref_end - ref_start).days
        yf += segment_days / (reference_days * frequency)
        covered_until = segment_end

    if covered_until != accrual_end:
        raise ValueError("Reference periods do not cover accrual end")

    return yf
```

**Schedule-derived reference periods:**
- Regular coupon period: use the period's own unadjusted `[accrual_start, accrual_end)` as the single reference period.
- Short or long first coupon: generate full nominal periods backwards from the first coupon date in increments of `12 / frequency` months until they cover the issue/accrual start; retain the full first nominal period even when it begins before issue.
- Short or long final coupon: generate full nominal periods forwards from the start of the final accrual period until they cover maturity; retain the full final nominal period even when it ends after maturity.
- If a bond has only one accrual period, treat it as the first period and generate reference periods backwards from maturity.
- Generate reference dates from the unadjusted coupon schedule, applying its end-of-month rule. Do not use business-day-adjusted payment dates.

**Worked test cases (all intervals are half-open):**

| Case | Accrual interval | Frequency | Complete nominal reference periods | Calculation | Year fraction |
|---|---|---:|---|---|---:|
| Regular semi-annual | [2025-01-15, 2025-07-15) | 2 | [2025-01-15, 2025-07-15) | 181 / (181 Ã— 2) | 0.5 |
| Short first | [2025-01-15, 2025-04-15) | 2 | [2024-10-15, 2025-04-15) | 90 / (182 Ã— 2) | 0.2472527473 |
| Long first | [2002-08-15, 2003-07-15) | 2 | [2002-07-15, 2003-01-15), [2003-01-15, 2003-07-15) | 153 / (184 Ã— 2) + 181 / (181 Ã— 2) | 0.9157608696 |
| Short final | [2000-01-30, 2000-06-30) | 2 | [2000-01-30, 2000-07-30) | 152 / (182 Ã— 2) | 0.4175824176 |
| Long final | [2025-01-15, 2025-05-15) | 4 | [2025-01-15, 2025-04-15), [2025-04-15, 2025-07-15) | 90 / (90 Ã— 4) + 30 / (91 Ã— 4) | 0.3324175824 |
| Short first, EOM / leap year | [2024-01-31, 2024-04-30) | 2 | [2023-10-31, 2024-04-30) | 90 / (182 Ã— 2) | 0.2472527473 |

**Boundary and validation rules:**
- Equal accrual dates return zero; reversed accrual dates raise `ValueError`.
- A non-zero accrual requires a supported frequency and a non-empty reference-period sequence.
- Invalid, overlapping, out-of-order, or incomplete reference periods are rejected.
- Reference periods must cover every day in `[accrual_start, accrual_end)` exactly once.

#### ACT/360
```
year_fraction = actual_days(d1, d2) / 360.0
```

#### ACT/365 Fixed
```
year_fraction = actual_days(d1, d2) / 365.0
```

#### 30/360 US (QuantLib USA)
```
D1 = min(D1, 30)
If M1 == 2 and is_last_day_of_feb(d1):
    D1 = 30
If D2 == 31 and D1 == 30:
    D2 = 30
If M2 == 2 and is_last_day_of_feb(d2) and M1 == 2 and is_last_day_of_feb(d1):
    D2 = 30
year_fraction = ((Y2 - Y1) * 360 + (M2 - M1) * 30 + (D2 - D1)) / 360.0
```

**Convention mapping:** `THIRTY_360_US` maps to QuantLib's `ql.Thirty360(ql.Thirty360.USA)` (Convention 0).

**February month-end behavior:** D1 is adjusted to 30 whenever it is the last day of February. D2 is adjusted to 30 for February month-end only when D1 is also the last day of February. The D2 February rule is therefore conditional on both dates being February month-end; it is not a general end-date adjustment.

This is the QuantLib USA convention. Do not treat it as interchangeable with ISDA 2006 Section 4.16(f), QuantLib `Thirty360.NASD` (Convention 8), or `Thirty360.BondBasis` (Convention 1).
#### 30E/360 (European)
```
D1 = min(D1, 30)
D2 = min(D2, 30)
year_fraction = ((Y2 - Y1) * 360 + (M2 - M1) * 30 + (D2 - D1)) / 360.0
```

#### 30E/360 ISDA (ISDA 2006 Definitions, Section 4.16(h))

**Accrual-interval semantics:**
- The calculation period is the half-open interval `[d1, d2)`.
- `d1` is the first date included; `d2` is the exclusive end boundary, i.e. the calendar day immediately following the last included date.
- `D2` is therefore the calendar day of `d2` itself.
- `is_termination_date` is true only when `d2` itself is the contractually designated Termination Date. It does not mean that `d2` is one day after a separately supplied maturity date.
- In the BondEngine v1 bond schedule, `maturity_date` is the designated termination date and the final contractual period has `accrual_end_date == maturity_date`. Therefore pass `is_termination_date=True` for that final period; do not add one calendar day to the schedule end date.

**Adjustment Rules (ISDA 2006 §4.16(h)):**

| Component | Adjustment |
|---|---|
| D1 | Set to 30 if the first date is the last day of February or if its day number is 31. No termination exception applies to D1. |
| D2 | Set to 30 if its day number is 31, regardless of termination status; or if it is the last day of February and is not the Termination Date. |
| D2 on Termination Date | If D2 is the last day of February and `d2` is the Termination Date, leave D2 unchanged (28 or 29). |

The Termination Date exception applies only to D2 when D2 is February month-end. It does not suppress a day-31 adjustment.

**Algorithm:**
```
function year_fraction_30e_360_isda(d1, d2, is_termination_date=False):
    if d1 > d2:
        raise ValueError("d1 must be <= d2")
    if d1 == d2:
        return 0.0

    Y1, M1, D1 = d1.year, d1.month, d1.day
    Y2, M2, D2 = d2.year, d2.month, d2.day

    # D1: February month-end OR day 31 -> 30 (no termination exception)
    if (M1 == 2 and is_last_day_of_feb(d1)) or D1 == 31:
        D1 = 30

    # D2: day 31 -> 30 in all cases
    if D2 == 31:
        D2 = 30
    # D2: February month-end -> 30 unless d2 itself is Termination Date
    elif M2 == 2 and is_last_day_of_feb(d2) and not is_termination_date:
        D2 = 30

    return ((Y2 - Y1) * 360 + (M2 - M1) * 30 + (D2 - D1)) / 360.0
```

**Worked boundary cases:**

The intervals below are half-open. The `termination` flag describes whether the end boundary `d2` itself is the Termination Date.

| Accrual interval `[d1,d2)` | `d1` | `d2` | Termination | Adjusted D1 | Adjusted D2 | Numerator | Year fraction | Rule exercised |
|---|---|---|---:|---:|---:|---:|---:|---|
| Jan 31 to Feb 28 | 2025-01-31 | 2025-02-28 | No | 30 | 30 | 30 | 30/360 | D1=31; non-termination D2 Feb-end |
| Jan 31 to Feb 28 | 2025-01-31 | 2025-02-28 | Yes | 30 | 28 | 28 | 28/360 | Termination-date D2 Feb-end exception |
| Feb 1 to Feb 28 | 2025-02-01 | 2025-02-28 | No | 1 | 30 | 29 | 29/360 | Non-termination D2 Feb-end |
| Feb 1 to Feb 28 | 2025-02-01 | 2025-02-28 | Yes | 1 | 28 | 27 | 27/360 | Termination-date D2 Feb-end exception |
| Feb 1 to Feb 29 | 2024-02-01 | 2024-02-29 | No | 1 | 30 | 29 | 29/360 | Leap-year D2 Feb-end |
| Feb 1 to Feb 29 | 2024-02-01 | 2024-02-29 | Yes | 1 | 29 | 28 | 28/360 | Leap-year termination exception |
| Feb 28 to Mar 31 | 2025-02-28 | 2025-03-31 | No | 30 | 30 | 30 | 30/360 | D1 Feb-end; D2=31 |
| Feb 29 to Mar 31 | 2024-02-29 | 2024-03-31 | No | 30 | 30 | 30 | 30/360 | Leap-year D1 Feb-end; D2=31 |
| Mar 31 to May 1 | 2025-03-31 | 2025-05-01 | No | 30 | 1 | 31 | 31/360 | D1=31; D2 is day 1 |
| Jan 30 to Feb 28 | 2025-01-30 | 2025-02-28 | No | 30 | 30 | 30 | 30/360 | Non-termination D2 Feb-end |
| Jan 31 to Mar 31 | 2025-01-31 | 2025-03-31 | Yes | 30 | 30 | 60 | 60/360 | D2=31 adjusted even on Termination Date |
| Jan 31 to Jan 31 | 2025-01-31 | 2025-01-31 | Yes | – | – | 0 | 0 | Empty accrual interval |

**QuantLib Mapping:** Use `ql.Thirty360(ql.Thirty360.ISDA, termination_date)`, passing the bond's contractual Termination Date (maturity date) to the constructor for every coupon period. QuantLib's `Thirty360.Italian` is a different convention and is not a valid substitute. Retain the explicit Section 4.16(h) formula cases above as a separate formula oracle.
---
 
### 1.3 Authoritative Reference and Formula Test Cases
 
Cases with an exact QuantLib convention mapping are configured as numerical comparisons against the pinned QuantLib 1.44 reference runtime; they are not execution-validated until the validation script has been run and reports numeric `PASS` results. ACT/ACT ICMA comparisons use `ActualActual.Bond` with explicit nominal reference-period dates for irregular periods. 30E/360 ISDA uses QuantLib's dedicated `Thirty360.ISDA` day counter constructed with the bond's contractual Termination Date; `Thirty360.Italian` is a different convention and must not be used as a substitute.

The QuantLib ISDA day-counter API explicitly accepts a Termination Date and applies the February month-end exception to that date. This capability is documented in the [QuantLib Thirty360 reference](https://rkapl123.github.io/QLAnnotatedSource/d5/d63/class_quant_lib_1_1_thirty360.html); the release history records the Termination Date constructor support in QuantLib 1.23, so it is available in the pinned 1.44 runtime. See the [QuantLib version history](https://rkapl123.github.io/QLAnnotatedSource/dc/dd1/history.html).
 
| Convention | d1 | d2 | Expected Year Fraction | Notes |
|------------|-----|-----|------------------------|-------|
| ACT_ACT_ISDA | 2025-01-01 | 2026-01-01 | 1.0 | Non-leap year |
| ACT_ACT_ISDA | 2024-01-01 | 2025-01-01 | 1.0 | Leap year (366/366) |
| ACT_ACT_ISDA | 2024-02-28 | 2025-02-28 | 308/366 + 58/365 â‰ˆ 1.0004341642 | Crosses Feb 29 |
| ACT_ACT_ISDA | 2024-12-31 | 2025-01-01 | 1/366 â‰ˆ 0.0027322404 | Year boundary |
| ACT_ACT_ISDA | 2024-01-01 | 2027-01-01 | 3.0 | Multi-year, one leap |
| ACT_ACT_ISDA | 2024-01-01 | 2024-07-01 | 182/366 â‰ˆ 0.4972677596 | Half-year in leap year |
| ACT_ACT_ISDA | 2023-07-01 | 2024-07-01 | 184/365 + 182/366 â‰ˆ 1.0013773486 | Crosses leap year boundary |
| ACT_ACT_ISDA | 2023-12-31 | 2024-01-01 | 1/365 â‰ˆ 0.0027397260 | Year boundary (non-leap to leap) |
| ACT_ACT_ISDA | 2024-12-31 | 2025-01-01 | 1/366 â‰ˆ 0.0027322404 | Year boundary (leap to non-leap) |
| ACT_ACT_ISDA | 2024-01-01 | 2027-01-01 | 3.0 | Multi-year, one leap |
| ACT_ACT_ISDA | 2024-01-01 | 2024-01-01 | 0.0 | Same date |
| ACT_ACT_ICMA | 2025-01-15 | 2025-07-15 | 0.5 | Regular semi-annual; reference period 2025-01-15 to 2025-07-15 (181 days) |
| ACT_ACT_ICMA | 2025-01-15 | 2025-04-15 | 90/(182Ã—2) = 0.2472527473 | Short first; nominal reference period 2024-10-15 to 2025-04-15 (182 days) |
| ACT_ACT_ICMA | 2002-08-15 | 2003-07-15 | 153/(184Ã—2) + 181/(181Ã—2) = 0.9157608696 | Long first; two nominal semi-annual reference periods |
| ACT_ACT_ICMA | 2000-01-30 | 2000-06-30 | 152/(182Ã—2) = 0.4175824176 | Short final; nominal reference period 2000-01-30 to 2000-07-30 |
| ACT_ACT_ICMA | 2025-01-15 | 2025-05-15 | 90/(90Ã—4) + 30/(91Ã—4) = 0.3324175824 | Long final; two nominal quarterly reference periods |
| ACT_360 | 2025-01-01 | 2025-07-01 | 181/360 = 0.502777... | |
| ACT_365_FIXED | 2025-01-01 | 2026-01-01 | 365/365 = 1.0 | |
| THIRTY_360_US | 2025-01-31 | 2025-02-28 | 28/360 = 0.07777... | D1=31→30; D2=28 (no Feb rule for D2 since D1 not Feb-end) |
| THIRTY_360_US | 2024-01-31 | 2024-02-29 | 29/360 = 0.08055... | D1=31→30; D2=29 (no Feb rule for D2 since D1 not Feb-end) |
| THIRTY_360_US | 2025-02-28 | 2025-03-31 | 30/360 = 0.08333... | D1=Feb 28→30; D2=31→30 (D1=30) |
| THIRTY_360_US | 2025-02-28 | 2026-02-28 | 360/360 = 1.0 | Both Feb 28 non-leap→30 |
| THIRTY_360_US | 2024-02-29 | 2025-02-28 | 360/360 = 1.0 | Leap Feb 29→30, non-leap Feb 28→30 |
| THIRTY_360_US | 2025-02-28 | 2025-02-28 | 0.0 | Same date (zero interval) |
| THIRTY_E_360 | 2025-01-31 | 2025-02-28 | 28/360 = 0.07777... | No Feb special handling |
| THIRTY_E_360 | 2024-01-31 | 2024-02-29 | 29/360 = 0.08055... | Feb 29 â†’ 30 (min) |
| THIRTY_E_360_ISDA | 2025-01-31 | 2025-02-28 | 30/360 = 0.08333... | Feb 28 non-leap â†’ 30 (non-term) |
| THIRTY_E_360_ISDA | 2024-01-31 | 2024-02-29 | 30/360 = 0.08333... | Feb 29 leap â†’ 30 |
| THIRTY_E_360_ISDA | 2025-01-31 | 2025-02-28 (termination) | 28/360 = 0.07777... | D2 is Termination Date and February month-end; leave D2=28 |
| THIRTY_E_360_ISDA | 2025-01-31 | 2025-01-31 (maturity) | 0.0 | Same date, zero period |

---

## 2. Coupon Frequencies

| Code | Value | Description | Months Between Coupons |
|------|-------|-------------|------------------------|
| `ANNUAL` | 1 | Once per year | 12 |
| `SEMIANNUAL` | 2 | Twice per year | 6 |
| `QUARTERLY` | 4 | Four times per year | 3 |
| `MONTHLY` | 12 | Twelve times per year | 1 |

**Rule:** Coupon frequency and compounding frequency are **independent** concepts.

---

## 3. Business-Day Conventions

| Code | Name | Rule |
|------|------|------|
| `FOLLOWING` | Following | Move to next business day |
| `MODIFIED_FOLLOWING` | Modified Following | Move to next business day unless it crosses month-end, then move to previous business day |
| `PRECEDING` | Preceding | Move to previous business day |

**Algorithm for Modified Following:**
```
adjusted = following(date)
if adjusted.month != date.month:
    adjusted = preceding(date)
return adjusted
```

---

## 4. Holiday Calendars

### 4.1 Supported Calendar Codes

All built-in calendars use Saturday (5) and Sunday (6) as weekend days. The bundled official datasets have explicit coverage bounds and source-specific definitions:

| Code | Dataset definition | Source | Bundled coverage |
|------|--------------------|--------|------------------|
| `US` | US-dollar fixed-income market full-day close recommendations; early closes are not holidays | SIFMA | 2026–2027 |
| `UK` | England and Wales bank holidays; excludes Scotland and Northern Ireland | GOV.UK | 2026–2028 |
| `TARGET` | Only ECB dates explicitly marked as TARGET closing days | ECB | 2026–2028 |
| `CUSTOM` | Caller-defined holidays and weekend days | Caller | Unbounded unless caller supplies its own policy |

These codes are not generic country calendars. In particular, US is not the NYSE calendar, UK is not a combined calendar for all UK jurisdictions, and TARGET closures are not the same as all ECB public holidays.

### 4.2 Calendar JSON Format

```json
{
  "calendar_code": "US",
  "calendar_name": "United States",
  "weekend_days": [5, 6],
  "holidays": [
    "2026-01-01",
    "2026-01-19",
    "2026-02-16",
    "2026-05-25",
    "2026-06-19",
    "2026-07-03",
    "2026-09-07",
    "2026-10-12",
    "2026-11-11",
    "2026-11-26",
    "2026-12-25"
  ]
}
```

### 4.3 Calendar Architecture

```
Calendar Registry
      |
      v
Holiday Lookup (date -> bool)
      |
      v
Business-Day Validator (is_business_day)
      |
      v
Business-Day Adjustment (apply_convention)
```

**Implementation rule:** Calendar management is separate from business-day adjustment logic. New calendars are added by registering JSON files without modifying pricing code.

### 4.4 Bundled Dataset Coverage and Runtime Contract

The package includes JSON datasets under `src/bondforge/resources/holidays/`. Each dataset records its schema version, calendar code, dataset version, coverage interval, source name, source URL, retrieval date, scope, and sorted ISO holiday dates.

- **US**: SIFMA-recommended full-day closes for US-dollar fixed-income markets, 2026–2027.
- **UK**: England and Wales bank holidays, 2026–2028.
- **TARGET**: ECB calendar entries explicitly marked as TARGET closing days, 2026–2028.
- **CUSTOM**: No bundled dataset; callers provide holiday dates and weekend rules.

Use `official_calendar(code)` to load a bundled dataset. The returned immutable `HolidayCalendar` exposes `valid_from`, `valid_through`, `data_source`, and `data_version`. A business-day query outside the dataset's coverage raises `CalendarDataRangeError`; it does not silently assume that an unlisted date is a business day. This also means a bond schedule using an official calendar must have all adjusted payment dates within that calendar's coverage. Extend the datasets before pricing schedules that cross the supported boundary.

The API can explicitly bootstrap bundled calendars using `BONDFORGE_OFFICIAL_CALENDARS=US,UK,TARGET`. The existing `BONDFORGE_WEEKEND_ONLY_CALENDARS` setting remains separate and weekend-only. Selecting the same code in both settings is rejected. Explicit `create_app(calendars=...)` injection overrides both settings.

**Operational rule:** Holiday files are versioned source snapshots, not self-updating feeds. Review the source before each annual update, record the retrieval date and source scope, update the coverage interval, and add independent date-level regression cases. SIFMA recommendations may change; they are not statutory guarantees. Early-close information is not represented by the boolean business-day API.

---

## 5. Market Data Engine

### 5.1 Scope

The pricing engine supports two pricing modes:

| Mode | Description | Use Case |
|------|-------------|----------|
| `YIELD_BASED` | Single yield input, flat curve | Simple bonds, relative value |
| `CURVE_BASED` | Yield curve / discount factors | Accurate valuation, risk management |

### 5.2 Market Data Input Schema

```python
class MarketDataInput(BaseModel):
    as_of_date: date
    currency: str  # Normalized uppercase registry-supported code (ISO baseline + explicit override)
    discount_curve: DiscountCurveInput
    yield_curves: Dict[str, YieldCurveInput] = Field(default_factory=dict)  # Named curves (e.g., "OIS", "LIBOR")

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency_code(cls, value):
        return normalize_currency_code(value)

    @model_validator(mode="after")
    def validate_currency_support(self):
        DEFAULT_CURRENCY_REGISTRY.get(self.currency)
        return self
    
class DiscountCurveInput(BaseModel):
    curve_type: Literal["ZERO_RATES", "DISCOUNT_FACTORS", "FORWARD_RATES"]
    nodes: List[CurveNode]
    interpolation: InterpolationMethod = InterpolationMethod.LINEAR_ZERO
    day_count: DayCountConvention
    
class CurveNode(BaseModel):
    tenor: str  # e.g., "1M", "3M", "1Y", "5Y", "10Y"
    value: str  # Decimal string
    
class YieldCurveInput(BaseModel):
    curve_type: Literal["ZERO_RATES", "PAR_RATES"]
    nodes: List[CurveNode]
    interpolation: InterpolationMethod
    day_count: DayCountConvention
    compounding: CompoundingFrequency
```

Currency normalization and precision lookup use the same BF-07 registry as bond inputs and price rounding (see `04_pricing_mathematics.md` §1.3). Curve, bond and market-data currencies must match after uppercase normalization. Unsupported codes are rejected; no default precision is inferred.

### 5.3 Interpolation Methods

| Method | Code | Description |
|--------|------|-------------|
| Linear Zero | `LINEAR_ZERO` | Linear interpolation on zero rates |
| Linear Discount | `LINEAR_DF` | Linear interpolation on discount factors |
| Log-Linear DF | `LOG_LINEAR_DF` | Log-linear on discount factors (positive) |
| Cubic Spline | `CUBIC_SPLINE` | C2 continuous on zero rates |
| Flat Forward | `FLAT_FORWARD` | Piecewise constant forward rates |

### 5.4 Discount Factor Generation

```
For CURVE_BASED pricing:
1. Build discount curve from market data
2. For each cash flow date t_i:
   DF(t_i) = interpolate_discount_factor(curve, settlement_date, t_i)
3. Price = Î£ CF_i Ã— DF(t_i)
```

### 5.5 Market Data Validation

- Basic curve validation requires finite, strictly positive discount factors and valid compounding domains; discount factors greater than 1.0 are allowed.
- A non-increasing-DF check is an optional strict shape policy for callers requiring non-negative interval forwards; it is not a default validity rule when negative rates are supported.
- Minimum 2 curve nodes
- All tenors > 0
- As-of date â‰¤ settlement date
- Currency consistency across curves
- No silent extrapolation beyond available nodes

---

## 6. Acceptance Criteria

| ID | Requirement | Test |
|----|-------------|------|
| CONV-01 | All 7 day-count conventions produce correct year fractions | Compare against reference test cases in §1.3 |
| CONV-02 | ACT/ACT ISDA splits at every Jan 1 boundary | Multi-year test cases pass |
| CONV-03 | ACT/ACT ICMA splits half-open accrual periods across complete nominal reference periods, including short/long first and final stubs | BF-03 formula cases and QuantLib ActualActual.Bond comparisons |
| CONV-04 | 30E/360 ISDA applies D1/D2 adjustments and the D2 February Termination Date exception on half-open accrual periods | BF-02 worked cases and formula checks per ISDA 2006 §4.16(h) |
| CONV-05 | Business-day conventions handle month-end correctly | Modified Following test cases |
| CONV-06 | Calendar lookup returns correct holiday status | Known holidays return non-business |
| CONV-07 | CUSTOM calendar accepts user holidays | User holidays marked non-business |
| CONV-08 | Unknown convention code rejected | Validation error |
| CONV-09 | Unknown calendar code rejected | Validation error |
| CONV-10 | Explicit non-negative-forward shape policy rejects increasing discount factors when selected | Increasing-DF curve passes basic validation; strict shape-policy check is exercised separately |
| CONV-11 | Discount factor interpolation produces positive DFs | All DF > 0 |
| CONV-12 | QuantLib cross-validation passes for all conventions | Reference matrix verified |
| CONV-13 | Market-data currency uses the shared precision registry | Lowercase code normalizes; unsupported code rejected |
| CONV-14 | Curve currency matches the bond currency after normalization | Case-only differences match; different normalized currencies reject |