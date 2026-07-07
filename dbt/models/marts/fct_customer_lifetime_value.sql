{{ config(materialized='table') }}

with source as (
    select *
    from {{ ref('int_customer_orders') }}
    where customer_id is not null                           -- exclude guest checkouts
),

metrics as (
    select
        customer_id,
        sum(case when status != 'cancelled'
            then net_amount else 0 end)                     as total_revenue,
        count(distinct case when status != 'cancelled'
            then order_id end)                              as total_orders,
        datediff('day', min(order_date), current_date())    as tenure_days,
        datediff('day', max(order_date), current_date())    as recency_days
    from source
    group by customer_id
),

final as (
    select
        customer_id,
        total_revenue,
        total_orders,
        round(
            total_revenue / nullif(total_orders, 0),
            2
        )                                                   as aov,
        tenure_days,
        recency_days,
        round(
            total_orders / nullif(tenure_days / 30.0, 0),
            4
        )                                                   as purchase_freq,
        case
            when total_orders = 1       then 'New'
            when total_revenue > 500    then 'High'
            when total_revenue >= 100   then 'Mid'
            else                             'Low'
        end                                                 as ltv_segment,
        case
            when total_orders >= 10     then 'champion'
            when total_orders >= 5      then 'loyal'
            when total_orders >= 2      then 'potential'
            when total_orders = 1       then 'new'
            else                             'prospect'
        end                                                 as customer_segment
    from metrics
    where total_orders > 0                                  -- exclude customers with all-cancelled orders
)

select
    *,
    current_timestamp() as dbt_updated_at
from final
