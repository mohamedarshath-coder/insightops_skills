{{ config(materialized='table') }}

with orders as (
    select
        customer_id,
        order_date
    from {{ ref('fct_orders') }}
    where status not in ('cancelled', 'refunded')
),

first_orders as (
    select
        customer_id,
        min(order_date)                                         as first_order_date
    from orders
    group by 1
),

cohorts as (
    select
        first_order_date,
        count(distinct customer_id)                             as cohort_size
    from first_orders
    group by 1
),

repeat_counts as (
    select
        fo.first_order_date,
        count(distinct case
            when datediff('day', fo.first_order_date, o.order_date) between 1 and 7
            then o.customer_id
        end)                                                    as repeat_7d,
        count(distinct case
            when datediff('day', fo.first_order_date, o.order_date) between 1 and 30
            then o.customer_id
        end)                                                    as repeat_30d,
        count(distinct case
            when datediff('day', fo.first_order_date, o.order_date) between 1 and 90
            then o.customer_id
        end)                                                    as repeat_90d
    from first_orders fo
    inner join orders o using (customer_id)
    where o.order_date > fo.first_order_date
    group by 1
),

final as (
    select
        c.first_order_date,
        c.cohort_size,
        coalesce(rc.repeat_7d, 0)                               as repeat_7d,
        coalesce(rc.repeat_30d, 0)                              as repeat_30d,
        coalesce(rc.repeat_90d, 0)                              as repeat_90d,
        round(
            coalesce(rc.repeat_7d, 0) / nullif(c.cohort_size, 0) * 100,
            2
        )                                                       as repeat_rate_7d_pct,
        round(
            coalesce(rc.repeat_30d, 0) / nullif(c.cohort_size, 0) * 100,
            2
        )                                                       as repeat_rate_30d_pct,
        round(
            coalesce(rc.repeat_90d, 0) / nullif(c.cohort_size, 0) * 100,
            2
        )                                                       as repeat_rate_90d_pct,
        current_timestamp()                                     as dbt_updated_at
    from cohorts c
    left join repeat_counts rc using (first_order_date)
)

select * from final
order by first_order_date
