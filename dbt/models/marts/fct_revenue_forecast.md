# fct_revenue_forecast

## Overview

Weekly revenue forecast by product category, built on a 4-week rolling average of actual sales combined with a week-over-week growth trend. Used by the Revenue Analytics team to set weekly targets and flag categories trending toward decline.

## Grain

One row per `category` × `week_start_date`.

## Sources

| Upstream Model | Why |
|---|---|
| `int_order_items_enriched` | Provides category, line totals per item |
| `fct_orders` | Filters to valid (non-cancelled, non-refunded) orders |

## Key Columns

| Column | Description |
|---|---|
| `category` | Product category name |
| `week_start_date` | Monday of the week (date-truncated) |
| `actual_revenue` | Sum of line totals for that category and week |
| `rolling_avg_revenue` | 4-week rolling average of actual revenue |
| `prev_week_revenue` | Prior week's actual revenue (for WoW comparison) |
| `wow_growth_rate` | Week-over-week growth rate: `(actual - prev) / prev` |
| `avg_wow_growth_rate` | 4-week rolling average of WoW growth rate |
| `next_week_forecast` | Forecast: `rolling_avg * (1 + avg_wow_growth_rate)` |
| `forecast_confidence` | `High` (WoW ≤ 5%), `Medium` (≤ 15%), `Low` (> 15%) |
| `dbt_updated_at` | Row freshness timestamp |

## Business Logic Notes

- Rolling window is configurable via the dbt var `revenue_forecast_rolling_weeks` (default: 4). Changing this in `dbt_project.yml` adjusts both the revenue average and the WoW growth rate window simultaneously.
- `next_week_forecast` is floor-clamped to 0 via `greatest(..., 0)` — revenue cannot be negative.
- Categories with fewer than 4 weeks of history will have `null` WoW values for early rows; the forecast degrades gracefully to the raw rolling average.
- Cancelled and refunded orders are excluded from `actual_revenue` via the join to `fct_orders`.

## Development History

| Ticket | Date | Contributor | Summary |
|--------|------|-------------|---------|
| SCRUM-26 | 2026-06-05 | Mohamed Arshath | Initial model: 4-week rolling average + WoW growth forecast by category |
