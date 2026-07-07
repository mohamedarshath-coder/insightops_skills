{{ config(materialized='table') }}

with orders as (
    select * from {{ ref('int_customer_orders') }}
    where status not in ('cancelled', 'refunded')
),

order_items as (
    select * from {{ ref('int_order_items_enriched') }}
),

daily_orders as (
    select
        cast(order_date as date)                                as order_date,
        count(distinct order_id)                                as order_count,
        count(distinct customer_id)                             as customer_count,
        sum(net_amount)                                         as total_revenue
    from orders
    group by 1
),

daily_units as (
    select
        cast(o.order_date as date)                              as order_date,
        sum(oi.quantity)                                        as total_units_sold
    from order_items oi
    inner join orders o using (order_id)
    group by 1
),

joined as (
    select
        do.order_date,
        do.total_revenue,
        do.order_count,
        do.customer_count,
        do.total_revenue / nullif(do.order_count, 0)           as avg_order_value,
        du.total_units_sold
    from daily_orders do
    left join daily_units du using (order_date)
)

select
    *,
    current_timestamp() as dbt_updated_at
from joined
