# fct_repeat_purchase_rate

## Overview

Tracks the rate at which customers return to make a second purchase after their first order, broken down into 7-day, 30-day, and 90-day windows. Each row represents a daily cohort — all customers whose very first completed order fell on that date. Use this model to measure how effectively the business converts one-time buyers into repeat customers over time.

## Grain

One row per `first_order_date` (daily customer cohort).

## Sources

| Upstream Model | Why |
|---|---|
| `fct_orders` | Provides order dates and statuses; cancelled and refunded orders are excluded |

## Key Columns

| Column | Description |
|---|---|
| `first_order_date` | Primary key. The date this cohort placed their first completed order. |
| `cohort_size` | Number of distinct customers in the cohort. |
| `repeat_7d` | Cohort members who placed a 2nd+ order within 7 days. |
| `repeat_30d` | Cohort members who placed a 2nd+ order within 30 days. |
| `repeat_90d` | Cohort members who placed a 2nd+ order within 90 days. |
| `repeat_rate_7d_pct` | repeat_7d / cohort_size × 100. Range 0–100. |
| `repeat_rate_30d_pct` | repeat_30d / cohort_size × 100. Range 0–100. |
| `repeat_rate_90d_pct` | repeat_90d / cohort_size × 100. Range 0–100. |
| `dbt_updated_at` | Row freshness timestamp. |

## Business Logic Notes

- A customer counts as a repeat buyer if they placed **at least one** order in the window — the 3rd, 4th, etc. orders do not add to the count.
- Window boundaries are **inclusive**: a customer who orders exactly 7 days after their first order is counted in `repeat_7d`.
- `repeat_30d >= repeat_7d` and `repeat_90d >= repeat_30d` always hold (each window is a superset of the shorter one).
- Cohorts where `cohort_size = 0` cannot exist by construction (a cohort only exists if at least one customer had a first order on that date).
- Recent cohorts (last 7/30/90 days) will naturally show lower repeat rates — they have not had enough time to complete the window. Interpret with caution.
- Materialized as `table` — cohort windows require full recalculation; incremental is not suitable here.

## Development History

| Date       | Author               | Ticket   | Description              |
|------------|----------------------|----------|--------------------------|
| 2026-06-05 | Mohamed Arshath | SCRUM-30 | Initial model creation   |
