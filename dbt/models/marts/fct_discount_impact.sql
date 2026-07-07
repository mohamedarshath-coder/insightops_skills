{{ config(materialized='table') }}

with orders as (
    select
        order_id,
        cast(created_at as date)                                as order_date,
        status,
        total_amount,
        discount_amount
    from {{ ref('stg_orders') }}
    where lower(status) not in ('cancelled', 'refunded')
),

order_items as (
    select
        order_id,
        category                                                as product_category,
        line_total
    from {{ ref('int_order_items_enriched') }}
),

joined as (
    select
        o.order_date,
        oi.product_category,
        o.order_id,
        oi.line_total,
        o.discount_amount,
        o.total_amount,
        case when o.discount_amount > 0 then 1 else 0 end      as is_discounted,
        case
            when o.total_amount > 0
            then o.discount_amount * (oi.line_total / o.total_amount)
            else 0
        end                                                     as line_discount_amount
    from orders o
    inner join order_items oi using (order_id)
),

final as (
    select
        order_date,
        product_category,
        count(distinct case when is_discounted = 1 then order_id end)   as discounted_orders,
        count(distinct case when is_discounted = 0 then order_id end)   as non_discounted_orders,
        count(distinct order_id)                                        as total_orders,
        round(sum(case when is_discounted = 1 then line_total else 0 end), 2)
                                                                        as discounted_revenue,
        round(sum(case when is_discounted = 0 then line_total else 0 end), 2)
                                                                        as non_discounted_revenue,
        round(sum(line_total), 2)                                       as total_revenue,
        round(
            sum(case when is_discounted = 1 then line_total else 0 end)
            / nullif(count(distinct case when is_discounted = 1 then order_id end), 0),
            2
        )                                                               as discounted_aov,
        round(
            sum(case when is_discounted = 0 then line_total else 0 end)
            / nullif(count(distinct case when is_discounted = 0 then order_id end), 0),
            2
        )                                                               as non_discounted_aov,
        round(sum(line_discount_amount), 2)                             as total_discount_amount,
        round(
            sum(line_discount_amount)
            / nullif(sum(line_total + line_discount_amount), 0) * 100,
            2
        )                                                               as discount_rate_pct,
        current_timestamp()                                             as dbt_updated_at
    from joined
    group by 1, 2
)

select * from final
order by order_date, product_category
