{{ config(materialized='table') }}

with completed_orders as (
    select
        customer_id,
        order_date
    from {{ ref('fct_orders') }}
    where status not in ('cancelled', 'refunded')
),

order_gaps as (
    select
        customer_id,
        datediff(
            'day',
            lag(order_date) over (partition by customer_id order by order_date),
            order_date
        )                                                               as gap_days,
        row_number() over (partition by customer_id order by order_date) as order_seq,
        count(*) over (partition by customer_id)                        as total_orders
    from completed_orders
),

eligible_gaps as (
    select
        customer_id,
        gap_days,
        order_seq - 1                                                   as gap_seq,
        total_orders,
        total_orders - 1                                                as total_gaps
    from order_gaps
    where gap_days is not null
      and total_orders >= 3
),

gaps_with_half as (
    select
        *,
        case
            when gap_seq <= floor(total_gaps / 2.0) then 'first'
            else                                          'second'
        end                                                             as half
    from eligible_gaps
),

half_avg_gaps as (
    select
        customer_id,
        max(total_orders)                                               as total_orders,
        round(avg(case when half = 'first'  then gap_days end), 1)     as early_avg_gap_days,
        round(avg(case when half = 'second' then gap_days end), 1)     as recent_avg_gap_days
    from gaps_with_half
    group by 1
),

with_velocity as (
    select
        customer_id,
        total_orders,
        early_avg_gap_days,
        recent_avg_gap_days,
        round(early_avg_gap_days - recent_avg_gap_days, 1)             as velocity_score
    from half_avg_gaps
    where early_avg_gap_days is not null
      and recent_avg_gap_days is not null
),

with_percentile as (
    select
        *,
        ntile(100) over (order by velocity_score desc)                  as velocity_percentile
    from with_velocity
),

with_tier as (
    select
        *,
        case
            when velocity_score >= 10  then 'Accelerating'
            when velocity_score >= -10 then 'Stable'
            when velocity_score >= -30 then 'Decelerating'
            else                            'Stalling'
        end                                                             as velocity_tier
    from with_percentile
),

final as (
    select
        wt.customer_id,
        wt.total_orders,
        wt.early_avg_gap_days,
        wt.recent_avg_gap_days,
        wt.velocity_score,
        wt.velocity_percentile,
        wt.velocity_tier,
        coalesce(cr.risk_tier, 'Unknown')                              as risk_tier
    from with_tier wt
    left join {{ ref('fct_customer_churn_risk') }} cr using (customer_id)
)

select * from final
order by velocity_score desc
