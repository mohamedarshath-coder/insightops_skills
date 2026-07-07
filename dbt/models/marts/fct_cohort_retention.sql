{{ config(materialized='table') }}

with customer_orders as (
    select * from {{ ref('int_customer_orders') }}
    where status not in ('cancelled', 'refunded') ---Remove cancelled/refunded order
),

cohorts as (                  --- Find each customer's FIRST ever order month
    select
        customer_id,
        min(date_trunc('month', order_date))                    as cohort_month
    from customer_orders
    group by 1
),

customer_activity as (          --- For every order a customer placed, attach their cohort month
    select
        co.customer_id,
        c.cohort_month,
        date_trunc('month', co.order_date)                      as order_month
    from customer_orders co
    inner join cohorts c using (customer_id)
),

cohort_periods as (               ---Calculate how many months after joining each order happened
    select
        customer_id,
        cohort_month,
        order_month,
        datediff('month', cohort_month, order_month)            as period_number
    from customer_activity
),

cohort_sizes as (                ---Count how many returned at each period
    select
        cohort_month,
        count(distinct customer_id)                             as cohort_size
    from cohorts
    group by 1
),

retention as (                    
    select
        cohort_month,
        period_number,
        count(distinct customer_id)                             as retained_customers
    from cohort_periods
    group by 1, 2
),

final as (              --- divide to get retention rate
    select
        r.cohort_month,
        r.period_number,
        cs.cohort_size,
        r.retained_customers,
        round(
            r.retained_customers / nullif(cs.cohort_size, 0) * 100,
            2
        )                                                       as retention_rate_pct
    from retention r
    inner join cohort_sizes cs using (cohort_month)
)

select * from final
order by cohort_month, period_number
