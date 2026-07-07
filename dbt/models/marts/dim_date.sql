{{ config(materialized='table') }}

with date_spine as (
    {{ dbt_utils.date_spine(
        datepart='day',
        start_date="cast('2023-01-01' as date)",
        end_date="current_date()"
    ) }}
),

final as (
    select
        cast(date_day as date)                          as date_day,
        date_trunc('week', cast(date_day as date))      as week_start,
        date_trunc('month', cast(date_day as date))     as month_start,
        year(cast(date_day as date))                    as year,
        dayname(cast(date_day as date))                 as day_of_week,
        dayofweek(cast(date_day as date)) in (0, 6)    as is_weekend
    from date_spine
)

select * from final
