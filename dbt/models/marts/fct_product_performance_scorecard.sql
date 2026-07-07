{{ config(materialized='table') }}

with products as (
    select product_id, product_name, category
    from {{ ref('stg_products') }}
),

product_revenue as (
    select
        oi.product_id,
        sum(oi.line_total)                                          as total_revenue
    from {{ ref('stg_order_items') }} oi
    inner join {{ ref('stg_orders') }} o using (order_id)
    where o.status not in ('cancelled', 'refunded')
      and o.created_at >= dateadd('day', -90, current_date())
    group by 1
),

revenue_last_4w as (
    select
        oi.product_id,
        sum(oi.line_total)                                          as revenue_last_4w
    from {{ ref('stg_order_items') }} oi
    inner join {{ ref('stg_orders') }} o using (order_id)
    where o.status not in ('cancelled', 'refunded')
      and o.created_at >= dateadd('day', -28, current_date())
    group by 1
),

revenue_prior_4w as (
    select
        oi.product_id,
        sum(oi.line_total)                                          as revenue_prior_4w
    from {{ ref('stg_order_items') }} oi
    inner join {{ ref('stg_orders') }} o using (order_id)
    where o.status not in ('cancelled', 'refunded')
      and o.created_at >= dateadd('day', -56, current_date())
      and o.created_at < dateadd('day', -28, current_date())
    group by 1
),

return_rates as (
    select product_id, return_rate_pct
    from {{ ref('fct_product_return_rate') }}
),

affinity_counts as (
    select product_id, count(*)                                     as affinity_pair_count
    from (
        select product_a_id                                         as product_id
        from {{ ref('fct_product_affinity') }}
        union all
        select product_b_id                                         as product_id
        from {{ ref('fct_product_affinity') }}
    )
    group by 1
),

combined as (
    select
        p.product_id,
        p.product_name,
        p.category,
        coalesce(pr.total_revenue, 0)                               as total_revenue,
        coalesce(l4.revenue_last_4w, 0)                             as revenue_last_4w,
        coalesce(p4.revenue_prior_4w, 0)                            as revenue_prior_4w,
        coalesce(rr.return_rate_pct, 0)                             as return_rate_pct,
        coalesce(ac.affinity_pair_count, 0)                         as affinity_pair_count
    from products p
    left join product_revenue pr   using (product_id)
    left join revenue_last_4w l4   using (product_id)
    left join revenue_prior_4w p4  using (product_id)
    left join return_rates rr      using (product_id)
    left join affinity_counts ac   using (product_id)
    where coalesce(pr.total_revenue, 0) > 0                         -- exclude zero-order products
),

with_growth as (
    select
        *,
        case
            when revenue_prior_4w = 0 then null                     -- null signals neutral; overridden in ranked CTE
            else round(
                (revenue_last_4w - revenue_prior_4w)
                / nullif(revenue_prior_4w, 0) * 100,
                2
            )
        end                                                         as revenue_growth_rate
    from combined
),

ranked as (
    select
        *,
        round(
            percent_rank() over (order by total_revenue) * 100,
            2
        )                                                           as revenue_rank,
        round(
            percent_rank() over (
                order by coalesce(revenue_growth_rate, 0)
            ) * 100,
            2
        )                                                           as _raw_growth_rank,
        round(
            percent_rank() over (order by return_rate_pct) * 100,
            2
        )                                                           as return_rank,
        round(
            percent_rank() over (order by affinity_pair_count) * 100,
            2
        )                                                           as affinity_rank
    from with_growth
),

final as (
    select
        product_id,
        product_name,
        category,
        total_revenue,
        revenue_rank,
        revenue_growth_rate,
        case
            when revenue_prior_4w = 0 then 50.0                     -- neutral rank per spec
            else _raw_growth_rank
        end                                                         as growth_rank,
        return_rate_pct,
        return_rank,
        affinity_pair_count,
        affinity_rank
    from ranked
),

scored as (
    select
        *,
        round(
            (revenue_rank          * 0.40)
            + (growth_rank         * 0.30)
            + ((100 - return_rank) * 0.20)
            + (affinity_rank       * 0.10),
            2
        )                                                           as composite_score
    from final
),

tiered as (
    select
        *,
        case
            when composite_score >= 75  then 'A'
            when composite_score >= 50  then 'B'
            when composite_score >= 25  then 'C'
            else                             'D'
        end                                                         as performance_tier
    from scored
)

select * from tiered
