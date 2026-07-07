{{ config(materialized='table', query_tag='SCRUM-33') }}

with orders as (
    select
        customer_id,
        order_id,
        cast(date_trunc('month', order_date) as date)           as month,
        order_date,
        net_amount
    from {{ ref('int_customer_orders') }}
    where status not in ('cancelled', 'refunded')
),

monthly_agg as (
    select
        customer_id,
        month,
        count(distinct order_id)                                as orders_in_month,
        round(sum(net_amount), 2)                               as total_spend_in_month,
        true                                                    as is_active
    from orders
    group by 1, 2
),

order_gaps as (
    select
        customer_id,
        datediff(
            'day',
            lag(order_date) over (partition by customer_id order by order_date),
            order_date
        )                                                       as days_since_prev_order
    from orders
),

avg_gap_per_customer as (
    select
        customer_id,
        round(avg(days_since_prev_order), 1)                    as avg_days_between_orders
    from order_gaps
    where days_since_prev_order is not null
    group by 1
),

final as (
    select
        m.customer_id,
        m.month,
        m.orders_in_month,
        m.total_spend_in_month,
        m.is_active,
        g.avg_days_between_orders,
        sum(m.orders_in_month) over (
            partition by m.customer_id
            order by m.month
            rows between unbounded preceding and current row
        )                                                       as cumulative_orders,
        current_timestamp()                                     as dbt_updated_at
    from monthly_agg m
    left join avg_gap_per_customer g using (customer_id)
)

select * from final
order by customer_id, month
