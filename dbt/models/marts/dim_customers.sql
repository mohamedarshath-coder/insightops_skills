{{
    config(
        materialized='table'
    )
}}

with customers as (
    select * from {{ ref('stg_customers') }}
),

order_history as (
    select
        customer_id,
        count(*)                                              as total_orders,
        sum(net_amount)                                       as lifetime_value,
        min(order_date)                                       as first_order_date,
        max(order_date)                                       as last_order_date,
        avg(net_amount)                                       as avg_order_value,
        datediff('day', min(order_date), max(order_date))    as customer_tenure_days
    from {{ ref('fct_orders') }}
    where status not in ('cancelled', 'refunded')
    group by 1
),

final as (
    select
        c.customer_id,
        c.email,
        c.first_name,
        c.last_name,
        c.full_name,
        c.country,
        c.created_at,
        coalesce(oh.total_orders, 0)                         as total_orders,
        coalesce(oh.lifetime_value, 0)                       as lifetime_value,
        oh.first_order_date,
        oh.last_order_date,
        oh.avg_order_value,
        oh.customer_tenure_days,
        case
            when oh.total_orders >= 10 then 'champion'
            when oh.total_orders >= 5  then 'loyal'
            when oh.total_orders >= 2  then 'potential'
            when oh.total_orders = 1   then 'new'
            else 'prospect'
        end                                                   as customer_segment,
        current_timestamp()                                   as dbt_updated_at
    from customers c
    left join order_history oh using (customer_id)
)

select * from final
