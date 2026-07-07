{{ config(materialized='table') }}

with customers_base as (
    select
        customer_id,
        last_order_date,
        total_orders,
        lifetime_value
    from {{ ref('dim_customers') }}
    where total_orders > 0
),

recency_calc as (
    select
        customer_id,
        last_order_date,
        total_orders,
        lifetime_value,
        datediff('day', last_order_date, current_date())            as recency_days
    from customers_base
),

scores as (
    select
        customer_id,
        last_order_date,
        recency_days,
        total_orders                                                as frequency,
        lifetime_value                                              as monetary,
        ntile(5) over (order by recency_days desc)                  as recency_score,
        ntile(5) over (order by total_orders asc)                   as frequency_score,
        ntile(5) over (order by lifetime_value asc)                 as monetary_score
    from recency_calc
),

final as (
    select
        customer_id,
        last_order_date,
        recency_days,
        frequency,
        monetary,
        recency_score,
        frequency_score,
        monetary_score,
        recency_score::varchar || '-' || frequency_score::varchar
            || '-' || monetary_score::varchar                       as rfm_score,
        case
            when recency_score >= 4
                and frequency_score >= 4
                and monetary_score >= 4                             then 'Champions'
            when frequency_score >= 4
                and monetary_score >= 3                             then 'Loyal Customers'
            when recency_score >= 3
                and frequency_score <= 2                            then 'Potential Loyalists'
            when recency_score <= 2
                and frequency_score >= 3
                and monetary_score >= 3                             then 'At Risk'
            when recency_score = 5
                and frequency_score = 1                             then 'New Customers'
            when recency_score = 1
                and frequency_score <= 2                            then 'Lost'
            else 'Others'
        end                                                         as segment
    from scores
)

select * from final
order by monetary desc
