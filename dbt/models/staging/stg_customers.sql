with source as (
    select * from {{ source('raw_ecommerce', 'customers') }}
),

renamed as (
    select
        customer_id,
        lower(trim(email))                                     as email,
        trim(first_name)                                       as first_name,
        trim(last_name)                                        as last_name,
        first_name || ' ' || last_name                         as full_name,
        lower(trim(coalesce(country, 'unknown')))              as country,
        cast(created_at as timestamp_ntz)                      as created_at,
        cast(_loaded_at as timestamp_ntz)                      as _loaded_at
    from source
)

select * from renamed
