{{ config(materialized='table') }}

with completed_orders as (
    select
        o.order_id,
        o.customer_id,
        date(o.created_at)                                      as order_date,
        oi.line_total
    from {{ ref('stg_order_items') }} oi
    inner join {{ ref('stg_orders') }} o using (order_id)
    where o.status not in ('cancelled', 'refunded')
),

first_order_dates as (
    select
        customer_id,
        min(order_date)                                         as first_order_date
    from completed_orders
    group by customer_id
),

order_classified as (
    select
        co.order_id,
        co.customer_id,
        co.order_date,
        co.line_total,
        case
            when co.order_date = fo.first_order_date then 'new'
            else 'returning'
        end                                                     as customer_type
    from completed_orders co
    inner join first_order_dates fo using (customer_id)
),

daily_agg as (
    select
        order_date,
        customer_type,
        count(distinct order_id)                                as order_count,
        count(distinct customer_id)                             as customer_count,
        sum(line_total)                                         as total_revenue,
        round(
            sum(line_total) / nullif(count(distinct order_id), 0),
            2
        )                                                       as avg_order_value
    from order_classified
    group by order_date, customer_type
),

final as (
    select
        order_date,
        customer_type,
        order_count,
        customer_count,
        total_revenue,
        avg_order_value,
        coalesce(
            sum(total_revenue) over (
                partition by customer_type
                order by order_date
                rows between 6 preceding and current row
            ),
            0
        )                                                       as rolling_7d_revenue
    from daily_agg
)

select * from final
