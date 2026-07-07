{{
    config(materialized='table')
}}

with products as (
    select * from {{ ref('stg_products') }}
),

sales_history as (
    select
        product_id,
        count(distinct order_id)                              as orders_containing_product,
        sum(quantity)                                         as total_units_sold,
        sum(line_total)                                       as total_revenue,
        sum(line_gross_profit)                                as total_gross_profit,
        avg(unit_price)                                       as avg_selling_price
    from {{ ref('int_order_items_enriched') }}
    group by 1
),

final as (
    select
        p.product_id,
        p.product_name,
        p.category,
        p.subcategory,
        p.unit_cost,
        p.unit_price,
        p.gross_margin,
        p.margin_pct,
        p.is_active,
        coalesce(sh.orders_containing_product, 0)            as orders_containing_product,
        coalesce(sh.total_units_sold, 0)                     as total_units_sold,
        coalesce(sh.total_revenue, 0)                        as total_revenue,
        coalesce(sh.total_gross_profit, 0)                   as total_gross_profit,
        sh.avg_selling_price,
        current_timestamp()                                   as dbt_updated_at
    from products p
    left join sales_history sh using (product_id)
)

select * from final
