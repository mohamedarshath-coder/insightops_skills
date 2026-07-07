{{ config(materialized='table') }}

with completed_order_items as (
    select
        oi.order_id,
        oi.product_id,
        oi.product_name
    from {{ ref('int_order_items_enriched') }} oi
    inner join {{ ref('stg_orders') }} o using (order_id)
    where o.status not in ('cancelled', 'refunded')
),

customer_order_items as (
    select
        o.customer_id,
        oi.product_id,
        oi.product_name
    from completed_order_items oi
    inner join {{ ref('fct_orders') }} o using (order_id)
),

distinct_customer_products as (
    select distinct
        customer_id,
        product_id,
        product_name
    from customer_order_items
),

product_pairs as (
    select
        a.product_id                                            as product_a_id,
        a.product_name                                         as product_a_name,
        b.product_id                                           as product_b_id,
        b.product_name                                         as product_b_name,
        count(distinct a.customer_id)                          as customers_bought_both
    from distinct_customer_products a
    inner join distinct_customer_products b
        on  a.customer_id = b.customer_id
        and a.product_id  < b.product_id
    group by 1, 2, 3, 4
),

product_customer_counts as (
    select
        product_id,
        count(distinct customer_id)                            as total_customers
    from distinct_customer_products
    group by 1
),

with_either as (
    select
        pp.product_a_id,
        pp.product_a_name,
        pp.product_b_id,
        pp.product_b_name,
        pp.customers_bought_both,
        pca.total_customers + pcb.total_customers
            - pp.customers_bought_both                         as customers_bought_either
    from product_pairs pp
    inner join product_customer_counts pca
        on pp.product_a_id = pca.product_id
    inner join product_customer_counts pcb
        on pp.product_b_id = pcb.product_id
    where pp.customers_bought_both >= 10
),

final as (
    select
        product_a_id,
        product_a_name,
        product_b_id,
        product_b_name,
        customers_bought_both,
        customers_bought_either,
        round(
            customers_bought_both
            / nullif(customers_bought_either, 0) * 100,
            2
        )                                                       as affinity_score
    from with_either
)

select
    *,
    current_timestamp() as dbt_updated_at
from final
order by affinity_score desc
