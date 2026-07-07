{{ config(materialized='table', query_tag='SCRUM-32') }}

with order_items as (
    select
        order_id,
        product_id,
        product_name,
        category,
        quantity,
        line_total
    from {{ ref('int_order_items_enriched') }}
),

orders as (
    select
        order_id,
        status
    from {{ ref('stg_orders') }}
),

product_orders as (
    select
        oi.product_id,
        oi.product_name,
        oi.category,
        oi.order_id,
        oi.quantity,
        oi.line_total,
        o.status
    from order_items oi
    inner join orders o using (order_id)
),

aggregated as (
    select
        product_id,
        product_name,
        category,
        count(distinct case when status not in ('cancelled', 'refunded')
            then order_id end)                                                      as total_orders,
        sum(case when status not in ('cancelled', 'refunded')
            then quantity else 0 end)                                               as total_units_sold,
        count(distinct case when status in ('refunded', 'cancelled')
            then order_id end)                                                      as returned_orders,
        sum(case when status in ('refunded', 'cancelled')
            then quantity else 0 end)                                               as returned_units,
        round(
            sum(case when status in ('refunded', 'cancelled')
                then line_total else 0 end),
            2
        )                                                                           as revenue_lost_to_returns,
        round(
            count(distinct case when status in ('refunded', 'cancelled')
                then order_id end)
            / nullif(count(distinct order_id), 0) * 100,
            2
        )                                                                           as return_rate_pct,
        current_timestamp()                                                         as dbt_updated_at
    from product_orders
    group by 1, 2, 3
)

select * from aggregated
where total_orders > 0
order by return_rate_pct desc
