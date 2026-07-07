{{ config(materialized='table') }}

with order_items as (
    select * from {{ ref('int_order_items_enriched') }}
),

orders as (
    select order_id
    from {{ ref('stg_orders') }}
    where status not in ('cancelled', 'refunded')
),

valid_items as (
    select oi.*
    from order_items oi
    inner join orders o using (order_id)
),

category_performance as (
    select
        category,
        sum(line_total)                                         as total_revenue,
        count(distinct order_id)                                as order_count,
        sum(quantity)                                           as units_sold,
        sum(line_total) / nullif(count(distinct order_id), 0)  as avg_order_value,
        avg(unit_price)                                         as avg_unit_price
    from valid_items
    group by 1
)

select * from category_performance
