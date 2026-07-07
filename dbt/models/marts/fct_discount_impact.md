# fct_discount_impact

## Overview

Measures the impact of promotional discounts on order volume, revenue, and average order value,
broken down by date and product category. Each row compares discounted vs non-discounted orders
for a given day and category. Use this model to evaluate whether promotions drive incremental
revenue or erode margin.

## Grain

One row per `order_date` + `product_category`.

## Sources

| Upstream Model | Why |
|---|---|
| `stg_orders` | Provides order dates, statuses, total_amount and discount_amount; cancelled and refunded orders are excluded |
| `int_order_items_enriched` | Provides product category per order line item |

## Key Columns

| Column | Description |
|---|---|
| `order_date` | Composite PK part 1. Date the order was placed. |
| `product_category` | Composite PK part 2. Product category from order line items. |
| `discounted_orders` | Count of distinct orders that had a discount applied. |
| `non_discounted_orders` | Count of distinct orders with no discount. |
| `total_orders` | Total distinct orders for this date + category. |
| `discounted_revenue` | Sum of line_total for discounted orders. |
| `non_discounted_revenue` | Sum of line_total for non-discounted orders. |
| `total_revenue` | Total line_total for all orders. |
| `discounted_aov` | Average order value for discounted orders (discounted_revenue / discounted_orders). |
| `non_discounted_aov` | Average order value for non-discounted orders. |
| `total_discount_amount` | Total discount value given, attributed proportionally by category. |
| `discount_rate_pct` | total_discount_amount / gross_revenue × 100. Range 0–100. |
| `dbt_updated_at` | Row freshness timestamp. |

## Business Logic Notes

- An order is **discounted** if `discount_amount > 0` at the order level (from `stg_orders`).
- Discount is attributed **proportionally** across categories: each category receives
  `discount_amount × (line_total / order_total_amount)`. This ensures discount totals reconcile
  correctly and `discount_rate_pct` stays within 0–100 for every category.
- One order can contribute to **multiple category rows** if it contains items from different
  categories (e.g., Electronics + Clothing). It will be counted in `discounted_orders` /
  `non_discounted_orders` for each category independently.
- `discounted_aov` and `non_discounted_aov` use `NULLIF` to avoid division-by-zero on days
  where a category has no discounted (or no non-discounted) orders.
- `discount_rate_pct` is computed as `discount / gross_revenue` where
  `gross_revenue = line_total + line_discount_amount` (i.e., pre-discount revenue).
- Cancelled and refunded orders are excluded from all metrics.

## Development History

| Date       | Author          | Ticket   | Description                              |
|------------|-----------------|----------|------------------------------------------|
| 2026-06-05 | Mohamed Arshath | SCRUM-31 | Initial model creation                   |
