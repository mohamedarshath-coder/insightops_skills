# fct_daily_new_vs_returning_revenue

Daily revenue split between new customers (first-ever completed order) and returning
customers (all subsequent orders). One row per `order_date` + `customer_type`.
Feeds the growth team's acquisition vs retention dashboard.

## Business Logic

- **New**: customer's order date equals their MIN completed order date ever
- **Returning**: all subsequent orders for that customer, regardless of time gap
- Cancelled and refunded orders are excluded from all counts and revenue
- `rolling_7d_revenue`: 7-day rolling sum per customer_type (ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)

## Development History

| Date       | Author          | Ticket   | Description                                              |
|------------|-----------------|----------|----------------------------------------------------------|
| 2026-06-05 | Mohamed Arshath | SCRUM-29 | Initial model — new vs returning daily revenue split     |
