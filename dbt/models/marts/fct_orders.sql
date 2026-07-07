{{
    config(
        materialized='incremental',
        unique_key='order_id',
        incremental_strategy='merge',
        cluster_by=['order_date']
    )
}}

with orders as (
    select * from {{ ref('int_customer_orders') }}
    {% if is_incremental() %}
        where order_date >= (select dateadd(day, -3, max(order_date)) from {{ this }})
    {% endif %}
)

select
    order_id,
    customer_id,
    email,
    full_name,
    country,
    status,
    net_amount,
    item_count,
    order_gross_profit,
    cast(order_date as date)                                  as order_date,
    order_month,
    current_timestamp()                                       as dbt_updated_at
from orders
