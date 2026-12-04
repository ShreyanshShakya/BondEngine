# BondForge – Bond Instrument Specification

**Version:** 1.2.1  
**Status:** Instrument specification defined; BF-07 currency registry integration specified; schema and pricing runtime validation pending. See [validation status](09_validation_status.md).  
**Phase:** 1 – Financial Specification Hardening and Validation

---

## 1. Supported Instrument Types

| Type | Identifier | Description |
|------|------------|-------------|
| Fixed-rate coupon bond | `FIXED_RATE` | Pays periodic coupon interest and principal at maturity |
| Zero-coupon bond | `ZERO_COUPON` | Pays principal only at maturity |

**Note:** Additional instrument types (floaters, inflation-linked, callable/puttable) are explicitly deferred to future phases.

---

## 2. Bond Parameters

### 2.1 Required Parameters (All Instruments)

| Parameter | Type | Description | Constraints |
|-----------|------|-------------|-------------|
| `bond_id` | String | Unique identifier | Non-empty, max 64 chars |
| `face_value` | Decimal | Principal amount | > 0 |
| `coupon_rate` | Decimal | Annual coupon rate (decimal) | ≥ 0 |
| `issue_date` | Date | Bond issuance date | < maturity_date |
| `maturity_date` | Date | Final principal repayment date | > issue_date |
| `coupon_frequency` | Integer | Coupons per year | ∈ {1, 2, 4, 12} |
| `day_count` | Enum | Day-count convention | See `02_financial_conventions.md` |
| `business_day_convention` | Enum | Payment date adjustment | See `02_financial_conventions.md` |
| `calendar` | String | Holiday calendar code | See `02_financial_conventions.md` |
| `currency` | String | Registry-supported currency code | Three ASCII letters; ISO 4217 current currency by default or an explicitly configured JSON-overlay code; case-insensitive input normalized to uppercase (§04 §1.3) |

### 2.2 Optional Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `first_coupon_date` | Date | None | First coupon date (overrides regular schedule) |
| `last_coupon_date` | Date | None | Last coupon date (overrides regular schedule) |
| `end_of_month_rule` | Boolean | False | Apply end-of-month adjustment |
| `stub_convention` | Enum | `SHORT_FIRST` | Stub period handling: `SHORT_FIRST`, `LONG_FIRST`, `SHORT_LAST`, `LONG_LAST` |
| `ex_coupon_days` | Integer | 0 | Days before coupon when ex-coupon applies |
| `ex_coupon_convention` | Enum | `CALENDAR_DAYS` | Ex-coupon convention: `CALENDAR_DAYS`, `BUSINESS_DAYS`, `MARKET_SPECIFIC` |
| `generation_mode` | Enum | `BACKWARD` | Schedule generation: `BACKWARD`, `FORWARD` |

### 2.3 Instrument-Specific Rules

| Parameter | Fixed-Rate | Zero-Coupon |
|-----------|------------|-------------|
| `coupon_rate` | > 0 | Must be 0 |
| `coupon_frequency` | Required | Ignored for pricing (validated as enum) |
| `first_coupon_date` | Optional | Not applicable |
| `last_coupon_date` | Optional | Not applicable |
| `ex_coupon_days` | Optional | Not applicable |

---

## 3. Cross-References

| Concept | Specification Document |
|---------|------------------------|
| Day-count conventions | `02_financial_conventions.md` |
| Business-day conventions | `02_financial_conventions.md` |
| Holiday calendars | `02_financial_conventions.md` |
| Coupon schedule generation | `03_schedule_specification.md` |
| Pricing formulas | `04_pricing_mathematics.md` |
| Analytics | `05_analytics_specification.md` |
| Market data / curves | `08_market_data_specification.md` |

---

## 4. Acceptance Criteria

| ID | Requirement | Test |
|----|-------------|------|
| BOND-01 | Fixed-rate bond requires coupon_rate > 0 | Validation error if ≤ 0 |
| BOND-02 | Zero-coupon bond requires coupon_rate = 0 | Validation error if ≠ 0 |
| BOND-03 | Face value must be positive | Validation error if ≤ 0 |
| BOND-04 | Maturity date after issue date | Validation error if not |
| BOND-05 | Coupon frequency ∈ {1,2,4,12} | Validation error otherwise |
| BOND-06 | Unknown day-count convention rejected | Validation error |
| BOND-07 | Unknown calendar code rejected | Validation error |
| BOND-08 | First/last coupon dates mutually consistent | Validation error if first ≥ last |
| BOND-09 | Settlement date validation in pricing | Not before issue, not after maturity |
| BOND-10 | Currency precision respected in output | Use the shared registry: USD→2dp, JPY→0dp, KWD→3dp; ROUND_HALF_UP |
| BOND-11 | Currency code is normalized consistently | `" usd "` is stored as `"USD"` before registry lookup |
| BOND-12 | Unknown or unconfigured currency rejected | Validation error; no implicit 2-decimal fallback |

---

## 5. Example Instruments

### 5.1 Fixed-Rate Bond

```json
{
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
  "currency": "USD",
  "ex_coupon_days": 7,
  "ex_coupon_convention": "CALENDAR_DAYS",
  "generation_mode": "BACKWARD"
}
```

### 5.2 Zero-Coupon Bond

```json
{
  "bond_id": "ZCB_2028",
  "instrument_type": "ZERO_COUPON",
  "face_value": "1000.00",
  "coupon_rate": "0.0",
  "issue_date": "2026-01-15",
  "maturity_date": "2028-01-15",
  "coupon_frequency": 1,
  "day_count": "ACT_ACT_ISDA",
  "business_day_convention": "FOLLOWING",
  "calendar": "US",
  "currency": "USD"
}
```

### 5.3 Bond with Stub Periods

```json
{
  "bond_id": "STUB_BOND_2029",
  "instrument_type": "FIXED_RATE",
  "face_value": "1000.00",
  "coupon_rate": "0.06",
  "issue_date": "2026-03-15",
  "maturity_date": "2029-09-15",
  "coupon_frequency": 2,
  "day_count": "ACT_ACT_ICMA",
  "business_day_convention": "MODIFIED_FOLLOWING",
  "calendar": "US",
  "currency": "USD",
  "first_coupon_date": "2026-09-15",
  "last_coupon_date": "2029-03-15",
  "stub_convention": "SHORT_FIRST",
  "ex_coupon_days": 5,
  "ex_coupon_convention": "CALENDAR_DAYS",
  "generation_mode": "BACKWARD"
}
```