{{ config(materialized='table') }}

with completed_orders as (
    select
        customer_id,
        order_id,
        order_date,
        net_amount
    from {{ ref('fct_orders') }}
    where status not in ('cancelled', 'refunded')
),

order_gaps as (
    select
        customer_id,
        order_date,
        net_amount,
        datediff(
            'day',
            lag(order_date) over (partition by customer_id order by order_date),
            order_date
        )                                                               as days_since_prev_order,
        row_number() over (partition by customer_id order by order_date) as order_seq,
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

order_halves as (
    select
        customer_id,
        net_amount,
        case
            when order_seq <= total_orders / 2.0 then 'first'
            else 'second'
        end                                                             as half
    from eligible_customers
),

half_metrics as (
    select
        customer_id,
        count(case when half = 'first'  then 1 end)                     as orders_first_half,
        count(case when half = 'second' then 1 end)                     as orders_second_half,
        round(avg(case when half = 'first'  then net_amount end), 2)    as avg_order_value_first_half,
        round(avg(case when half = 'second' then net_amount end), 2)    as avg_order_value_second_half
    from order_halves
    group by 1
),

customer_summary as (
    select
        customer_id,
        max(order_date)                                                 as last_order_date,
        max(total_orders)                                               as total_orders,
        datediff('day', max(order_date), current_date())                as recency_days
    from eligible_customers
    group by 1
),

signals as (
    select
        cs.customer_id,
        cs.last_order_date,
        cs.total_orders,
        cs.recency_days,
        ag.avg_days_between_orders,
        round(cs.recency_days / greatest(ag.avg_days_between_orders, 1), 2) as recency_gap_ratio,
        hm.orders_first_half,
        hm.orders_second_half,
        round(hm.orders_second_half / nullif(hm.orders_first_half, 0), 2) as frequency_trend,
        hm.avg_order_value_first_half,
        hm.avg_order_value_second_half,
        round(
            hm.avg_order_value_second_half / nullif(hm.avg_order_value_first_half, 0),
            2
        )                                                               as spend_trend
    from customer_summary cs
    inner join avg_gap ag       using (customer_id)
    inner join half_metrics hm  using (customer_id)
),

with_score as (
    select
        *,
        round(
            least(recency_gap_ratio / 3.0, 1.0) * 40
            + greatest(1.0 - coalesce(frequency_trend, 1.0), 0) * 30
            + greatest(1.0 - coalesce(spend_trend, 1.0), 0) * 30,
            1
        )                                                               as churn_risk_score
    from signals
),

final as (
    select
        *,
        case
            when churn_risk_score >= 70 then 'High Risk'
            when churn_risk_score >= 40 then 'Medium Risk'
            else                             'Low Risk'
        end                                                             as risk_tier
    from with_score
)

select
    *,
    current_timestamp() as dbt_updated_at
from final
order by churn_risk_score desc
