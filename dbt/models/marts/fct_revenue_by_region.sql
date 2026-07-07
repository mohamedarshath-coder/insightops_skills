{{ config(materialized='table') }}

with customer_orders as (
    select * from {{ ref('int_customer_orders') }}
    where status not in ('cancelled', 'refunded')
),

revenue_by_region as (
    select
        country                             as region,
        sum(net_amount)                     as total_revenue,
        count(order_id)                     as order_count,
        avg(net_amount)                     as avg_order_value
    from customer_orders
    group by 1
)

select * from revenue_by_region
