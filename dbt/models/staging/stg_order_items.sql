with source as (
    select * from {{ source('raw_ecommerce', 'order_items') }}
),

renamed as (
    select
        order_item_id,
        order_id,
        product_id,
        quantity,
        unit_price,
        quantity * unit_price                                  as line_total,
        cast(_loaded_at as timestamp_ntz)                      as _loaded_at
    from source
)

select * from renamed
