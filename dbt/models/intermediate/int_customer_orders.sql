with orders as (
    select * from {{ ref('stg_orders') }}
),

customers as (
    select * from {{ ref('stg_customers') }}
),

order_items as (
    select * from {{ ref('int_order_items_enriched') }}
),

order_aggregates as (
    select
        order_id,
        count(*)                                            
          as item_count,
        sum(line_total)                                       as items_total,
        sum(line_gross_profit)                                as order_gross_profit
    from order_items
    group by 1
),

joined as (
    select
        o.order_id,
        o.customer_id,
        c.email,
        c.full_name,
        c.country,
        o.order_status as status,
        o.net_amount,
        oa.item_count,
        oa.order_gross_profit,
        o.created_at                                          as order_date,
        date_trunc('month', o.created_at)                    as order_month
    from orders o
    left join customers c using (customer_id)
    left join order_aggregates oa using (order_id)
)

select * from joined
