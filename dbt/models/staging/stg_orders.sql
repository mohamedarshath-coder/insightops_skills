with source as (
    select * from {{ source('raw_ecommerce', 'orders') }}
),

renamed as (
    select
        order_id,
        customer_id,
        lower(status)                                           as order_status,
        total_amount,
        coalesce(discount_amount, 0)                           as discount_amount,
        total_amount - coalesce(discount_amount, 0)            as net_amount,
        cast(created_at as timestamp_ntz)                      as created_at,
        cast(updated_at as timestamp_ntz)                      as updated_at,
        cast(_loaded_at as timestamp_ntz)                      as _loaded_at
    from source
)

select * from renamed
