# fct_product_return_rate

## Overview

Measures product return rates by product and category. Each row represents one product and shows
how many completed orders it appeared in, how many were returned or refunded, the resulting return
rate percentage, and the gross revenue lost to those returns. Use this model to identify high-return
products driving customer dissatisfaction and margin erosion.

## Grain

One row per `product_id`.

## Sources

| Upstream Model | Why |
|---|---|
| `stg_orders` | Provides order status — used to classify orders as completed vs returned |
| `int_order_items_enriched` | Provides product_id, product_name, category, quantity, and line_total per order line |

## Key Columns

| Column | Description |
|---|---|
| `product_id` | Primary key. Unique product identifier. |
| `product_name` | Product display name. |
| `category` | Product category. |
| `total_orders` | Count of distinct completed (non-cancelled, non-refunded) orders. |
| `total_units_sold` | Total quantity of units sold in completed orders. |
| `returned_orders` | Count of distinct orders with status refunded or cancelled. |
| `returned_units` | Total quantity of units in returned/cancelled orders. |
| `revenue_lost_to_returns` | Sum of line_total for all refunded or cancelled orders. |
| `return_rate_pct` | returned_orders / all_orders × 100. Range 0–100. Denominator includes completed + returned orders. |
| `dbt_updated_at` | Row freshness timestamp. |

## Business Logic Notes

- **Completed orders** (sold): `status NOT IN ('cancelled', 'refunded')` — pending, confirmed, shipped, and delivered all count as sold.
- **Returned orders**: `status IN ('refunded', 'cancelled')` — both statuses are treated as returns.
- `return_rate_pct` denominator is **all orders** (completed + cancelled/refunded), ensuring the rate always stays within 0–100. Formula: `returned_orders / count(distinct order_id) * 100`.
- `revenue_lost_to_returns` uses `line_total` from `int_order_items_enriched` — the pre-discount revenue for returned line items.
- Products with zero completed orders are excluded (`WHERE total_orders > 0`).
- Results are ordered by `return_rate_pct DESC` to surface highest-return products first.
- No PII columns — this model contains only product and category data.

## Development History

| Date       | Author               | Ticket   | Description                                              |
|------------|----------------------|----------|----------------------------------------------------------|
| 2026-06-09 | mohamedarshath-coder | SCRUM-32 | Fix sold/returned logic, add revenue_lost_to_returns, query_tag, dbt_updated_at |
