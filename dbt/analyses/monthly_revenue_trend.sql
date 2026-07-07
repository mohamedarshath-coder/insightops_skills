-- Monthly revenue trend with MoM growth rate.
-- Run via: dbt compile --select monthly_revenue_trend
-- Then execute the compiled SQL in Snowflake for ad-hoc analysis.

with monthly as (
    select
        order_month,
        count(distinct order_id)            as order_count,
        count(distinct customer_id)         as unique_customers,
        sum(net_amount)                     as total_revenue,
        avg(net_amount)                     as avg_order_value
    from {{ ref('fct_orders') }}
    where status not in ('cancelled', 'refunded')
    group by 1
),

with_growth as (
    select
        order_month,
        order_count,
        unique_customers,
        total_revenue,
        avg_order_value,
        lag(total_revenue) over (order by order_month)      as prev_month_revenue,
        round(
            (total_revenue - lag(total_revenue) over (order by order_month))
            / nullif(lag(total_revenue) over (order by order_month), 0) * 100,
            2
        )                                                   as mom_growth_pct
    from monthly
)

select * from with_growth
order by order_month desc
