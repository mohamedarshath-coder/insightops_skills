# fct_customer_purchase_frequency

## Overview

Measures how often customers buy, broken down by customer and calendar month.
Each row represents one customer in one month and shows how many orders they placed,
how much they spent, their overall purchase cadence, and a running order count.
Use this model to identify high-frequency buyers, detect drop-off in purchase behaviour,
and power loyalty and retention campaign targeting.

## Grain

One row per `customer_id` + `month`.
Only months where the customer placed at least one qualifying order are included.

## Sources

| Upstream Model | Why |
|---|---|
| `int_customer_orders` | Provides customer_id, order_id, order_date, order_month, net_amount, and status per order — already joins stg_orders + stg_customers |

## Key Columns

| Column | Description |
|---|---|
| `customer_id` | Composite primary key (part 1). Links to personal data. Tagged PII. |
| `month` | Composite primary key (part 2). First day of the calendar month (DATE). |
| `orders_in_month` | Count of distinct qualifying orders placed in this month. Always ≥ 1. |
| `total_spend_in_month` | Sum of net_amount (post-discount) for all qualifying orders in this month. |
| `is_active` | Always true — rows only exist for active months. |
| `avg_days_between_orders` | Customer-level average gap in days between consecutive orders across all time. Null if customer has only ever placed 1 order. |
| `cumulative_orders` | Running total of orders placed by this customer up to and including this month. |
| `dbt_updated_at` | Row freshness timestamp. |

## Business Logic Notes

- **Qualifying orders:** `status NOT IN ('cancelled', 'refunded')` — pending, confirmed, shipped, and delivered all count.
- **`total_spend_in_month`** uses `net_amount` (order total minus discount) — the actual customer spend.
- **`avg_days_between_orders`** is a customer-level attribute, not a monthly metric. It is computed once per customer using `LAG()` over all their orders and joined onto all monthly rows for that customer. It is the same value across all months for a given customer.
- **`cumulative_orders`** uses a window function: `SUM(orders_in_month) OVER (PARTITION BY customer_id ORDER BY month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`.
- **Inactive months excluded** — if a customer placed no orders in a given month, that month does not appear. This keeps the table focused on purchase activity only.
- **`customer_id` is PII-tagged** — it directly links to personal data (email, name) in `stg_customers`.

## Development History

| Date       | Author               | Ticket   | Description              |
|------------|----------------------|----------|--------------------------|
| 2026-06-09 | mohamedarshath-coder | SCRUM-33 | Initial model creation   |
