-- Customer segment breakdown — count, revenue, and avg LTV per segment.
-- Useful for marketing and product team quarterly reviews.

with segment_summary as (
    select
        customer_segment,
        count(customer_id)                  as customer_count,
        sum(lifetime_value)                 as total_ltv,
        avg(lifetime_value)                 as avg_ltv,
        avg(total_orders)                   as avg_orders,
        avg(avg_order_value)                as avg_order_value,
        min(first_order_date)               as earliest_first_order,
        max(last_order_date)                as most_recent_order
    from {{ ref('dim_customers') }}
    group by 1
)

select
    customer_segment,
    customer_count,
    round(total_ltv, 2)                     as total_ltv,
    round(avg_ltv, 2)                       as avg_ltv,
    round(avg_orders, 1)                    as avg_orders,
    round(avg_order_value, 2)               as avg_order_value,
    earliest_first_order,
    most_recent_order
from segment_summary
order by avg_ltv desc
