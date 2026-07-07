with order_items as (
    select * from {{ ref('stg_order_items') }}
),

products as (
    select * from {{ ref('stg_products') }}
),

enriched as (
    select
        oi.order_item_id,
        oi.order_id,
        oi.product_id,
        p.product_name,
        p.category,
        p.subcategory,
        oi.quantity,
        oi.unit_price,
        p.unit_cost,
        oi.line_total,
        oi.quantity * p.unit_cost                             as line_cost,
        oi.line_total - (oi.quantity * p.unit_cost)          as line_gross_profit
    from order_items oi
    left join products p using (product_id)
)

select * from enriched
