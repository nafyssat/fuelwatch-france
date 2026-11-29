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
        -- Hors de [0,50 € ; 4,00 €] : erreur de saisie probable dans la source.
        -- On garde la ligne (traçabilité) mais elle est exclue de la couche Gold.
        price_eur_l between 0.5 and 4.0                                as is_price_valid,
        price_updated_at,
        snapshot_date,
        ingested_at
    from source
    where price_eur_l is not null

)

select * from renamed
