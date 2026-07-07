# fct_product_performance_scorecard

Multi-dimensional product performance scoring model that ranks every active product
across revenue, growth, return rate, and cross-sell affinity, then combines them into
a single composite score (0–100) and a letter-grade performance tier (A–D).

## Composite Scoring Formula

| Dimension      | Weight | Direction         | Source                   |
|----------------|--------|-------------------|--------------------------|
| Revenue rank   | 40 %   | Higher = better   | `stg_order_items` (90d)  |
| Growth rank    | 30 %   | Higher = better   | 28d vs prior 28d window  |
| Return rank    | 20 %   | Lower = better (inverted) | `fct_product_return_rate` |
| Affinity rank  | 10 %   | Higher = better   | `fct_product_affinity`   |

Products with no prior-4-week revenue receive a neutral growth rank of 50.

## Performance Tiers

| Tier | Composite Score |
|------|-----------------|
| A    | ≥ 75            |
| B    | ≥ 50            |
| C    | ≥ 25            |
| D    | < 25            |

## Development History

| Date       | Author          | Ticket   | Description                                      |
|------------|-----------------|----------|--------------------------------------------------|
| 2026-06-05 | Mohamed Arshath | SCRUM-28 | Initial model — composite scoring, 4 dimensions  |
