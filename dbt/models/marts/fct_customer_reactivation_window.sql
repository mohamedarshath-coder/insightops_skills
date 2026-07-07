{{ config(materialized='table') }}

with completed_orders as (
    select
        customer_id,
        order_id,
        order_date
    from {{ ref('fct_orders') }}
    where status not in ('cancelled', 'refunded')
),

order_gaps as (
    select
        customer_id,
        order_date,
        datediff(
            'day',
            lag(order_date) over (partition by customer_id order by order_date),
            order_date
        )                                                               as days_since_prev_order,
        count(*) over (partition by customer_id)                        as total_orders
    from completed_orders
),

eligible_customers as (
    select * from order_gaps
    where total_orders >= 2
),

avg_gap as (
    select
        customer_id,
        round(avg(days_since_prev_order), 1)                            as avg_days_between_orders
    from eligible_customers
    where days_since_prev_order is not null
    group by 1
),

customer_summary as (
    select
        customer_id,
        max(order_date)                                                 as last_order_date,
        max(total_orders)                                               as total_orders,
        datediff('day', max(order_date), current_date())                as days_since_last_order
    from eligible_customers
    group by 1
),

with_window as (
    select
        cs.customer_id,
        cs.last_order_date,
        cs.total_orders,
        cs.days_since_last_order,
        ag.avg_days_between_orders,
        round(ag.avg_days_between_orders * 1.5, 1)                     as reactivation_window,
        case
            when cs.days_since_last_order > round(ag.avg_days_between_orders * 1.5, 1)
            then true
            else false
        end                                                             as is_lapsed
    from customer_summary cs
    inner join avg_gap ag using (customer_id)
),

with_urgency as (
    select
        *,
        case
            when is_lapsed then
                round(
                    least(
                        (days_since_last_order - reactivation_window)
                        / greatest(reactivation_window, 1) * 100,
                        100
                    ),
                    1
                )
            else 0
        end                                                             as urgency_score
    from with_window
),

with_priority as (
    select
        *,
        case
            when urgency_score >= 70 then 'Immediate'
            when urgency_score >= 40 then 'Soon'
            else                          'Monitor'
        end                                                             as reactivation_priority
    from with_urgency
),

final as (
    select
        wp.customer_id,
        wp.last_order_date,
        wp.days_since_last_order,
        wp.avg_days_between_orders,
        wp.reactivation_window,
        wp.is_lapsed,
        wp.urgency_score,
        wp.reactivation_priority,
        coalesce(cr.risk_tier, 'Unknown')                              as risk_tier
    from with_priority wp
    left join {{ ref('fct_customer_churn_risk') }} cr using (customer_id)
)

select * from final
order by urgency_score desc
