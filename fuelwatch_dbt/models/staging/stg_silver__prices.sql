with source as (

    select * from {{ source('silver', 'prices') }}

),

renamed as (

    select
        station_id || '-' || fuel_id || '-' || snapshot_date::varchar  as price_id,
        station_id,
        cast(fuel_id as integer)                                       as fuel_id,
        fuel_type,
        price_eur_l,
        price_updated_at,
        snapshot_date,
        ingested_at
    from source
    where price_eur_l is not null

)

select * from renamed
