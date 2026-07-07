{{ config(materialized='table') }}

with orders as (
    select * from {{ ref('int_customer_orders') }}
    where status not in ('cancelled', 'refunded')
),

weekly as (
    select
        date_trunc('week', cast(order_date as date))             as week_start_date,
        count(distinct order_id)                                 as order_count,
        count(distinct customer_id)                              as customer_count,
        sum(net_amount)                                          as total_revenue
    from orders
    group by 1
),

with_wow as (
    select
        week_start_date,
        total_revenue,
        order_count,
        customer_count,
        total_revenue / nullif(order_count, 0)                  as avg_order_value,
        lag(total_revenue) over (order by week_start_date)      as prev_week_revenue,
        round(
            (total_revenue - lag(total_revenue) over (order by week_start_date))
            / nullif(lag(total_revenue) over (order by week_start_date), 0) * 100,
            2
        )                                                        as wow_revenue_change_pct
    from weekly
)

select * from with_wow
