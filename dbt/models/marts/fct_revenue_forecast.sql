{{ config(materialized='table') }}

with order_items as (
    select * from {{ ref('int_order_items_enriched') }}
),

orders as (
    select
        order_id,
        order_date
    from {{ ref('fct_orders') }}
    where status not in ('cancelled', 'refunded')
),

valid_items as (
    select
        oi.category,
        date_trunc('week', o.order_date)                            as week_start_date,
        oi.line_total
    from order_items oi
    inner join orders o using (order_id)
),

weekly_category as (
    select
        category,
        week_start_date,
        round(sum(line_total), 2)                                   as actual_revenue
    from valid_items
    group by 1, 2
),

with_lag as (
    select
        category,
        week_start_date,
        actual_revenue,
        lag(actual_revenue) over (
            partition by category order by week_start_date
        )                                                           as prev_week_revenue,
        round(
            avg(actual_revenue) over (
                partition by category
                order by week_start_date
                rows between 3 preceding and current row
            ),
            2
        )                                                           as rolling_avg_revenue
    from weekly_category
),

with_wow as (
    select
        *,
        round(
            (actual_revenue - prev_week_revenue)
            / nullif(prev_week_revenue, 0),
            4
        )                                                           as wow_growth_rate
    from with_lag
),

with_avg_wow as (
    select
        *,
        round(
            avg(wow_growth_rate) over (
                partition by category
                order by week_start_date
                rows between 3 preceding and current row
            ),
            4
        )                                                           as avg_wow_growth_rate
    from with_wow
),

with_forecast as (
    select
        *,
        round(
            greatest(
                rolling_avg_revenue * (1 + coalesce(avg_wow_growth_rate, 0)),
                0
            ),
            2
        )                                                           as next_week_forecast,
        case
            when abs(coalesce(avg_wow_growth_rate, 0)) <= 0.05 then 'High'
            when abs(coalesce(avg_wow_growth_rate, 0)) <= 0.15 then 'Medium'
            else                                                     'Low'
        end                                                         as forecast_confidence
    from with_avg_wow
)

select
    category,
    week_start_date,
    actual_revenue,
    rolling_avg_revenue,
    prev_week_revenue,
    wow_growth_rate,
    avg_wow_growth_rate,
    next_week_forecast,
    forecast_confidence,
    current_timestamp() as dbt_updated_at
from with_forecast
order by category, week_start_date
