with source as (
    select * from {{ source('raw_ecommerce', 'products') }}
),

renamed as (
    select
        product_id,
        trim(product_name)                                     as product_name,
        lower(trim(coalesce(category, 'uncategorized')))       as category,
        lower(trim(coalesce(subcategory, 'uncategorized')))    as subcategory,
        unit_cost,
        unit_price,
        unit_price - unit_cost                                 as gross_margin,
        iff(unit_cost > 0, (unit_price - unit_cost) / unit_cost * 100, null) as margin_pct,
        is_active::boolean                                     as is_active,
        cast(_loaded_at as timestamp_ntz)                      as _loaded_at
    from source
)

select * from renamed
