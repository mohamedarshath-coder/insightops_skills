# fct_customer_lifetime_value

## Overview

Customer lifetime value mart. One row per customer with purchase frequency, AOV,
tenure, recency, and dual segmentation (LTV tier + order-count segment).
Spec source: [LTV Model Design Spec](https://docs.google.com/document/d/1TLhSTrCmLVOA8l3EuP7qZb6_cI8wCNqcUNpng6cHHgU/edit).

## Grain

One row per `customer_id`.

## Sources

| Model | Role |
|-------|------|
| `int_customer_orders` | One row per order with customer attributes and status |

## Key Columns

| Column | Description |
|--------|-------------|
| `customer_id` | Unique customer identifier |
| `total_revenue` | Sum of `net_amount` excluding cancelled orders (refunded kept) |
| `total_orders` | Count of distinct non-cancelled orders |
| `aov` | Average order value — `total_revenue / total_orders` |
| `tenure_days` | Days from first order to today |
| `recency_days` | Days from last order to today |
| `purchase_freq` | Orders per 30 days — `total_orders / (tenure_days / 30)` |
| `ltv_segment` | Revenue-based tier: New, High (>500), Mid (100–500), Low (<100) |
| `customer_segment` | Order-count tier: champion, loyal, potential, new, prospect |

## Business Logic Notes

- Refunded orders are included in revenue counts — only `cancelled` status is excluded.
- Guest checkouts (`customer_id IS NULL`) are excluded before aggregation.
- Customers whose every order is cancelled are excluded via `WHERE total_orders > 0`.
- `ltv_segment` priority: `New` (exactly 1 order) overrides revenue-based tiers.
- Source column is `net_amount` — the Google Drive spec referenced `order_total_usd`
  which does not exist in `int_customer_orders`; engineer confirmed `net_amount` is correct.

## Development History

| Ticket | Date | Contributor | Summary |
|--------|------|-------------|---------|
| SCRUM-27 | 2026-06-05 | Mohamed Arshath | Full rewrite — added tenure_days, recency_days, purchase_freq, ltv_segment per LTV Design Spec; refund exclusion changed to cancelled-only; ltv_segment added alongside customer_segment |
