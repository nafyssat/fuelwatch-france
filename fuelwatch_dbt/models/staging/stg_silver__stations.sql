with source as (

    select * from {{ source('silver', 'stations') }}

),

renamed as (

    select
        station_id || '-' || snapshot_date::varchar      as station_snapshot_id,
        station_id,
        trim(address)                                    as address,
        upper(trim(city))                                as city,
        postal_code,
        {{ departement_from_cp('postal_code') }}         as departement_code,
        latitude,
        longitude,
        case population_type
            when 'R' then 'route'
            when 'A' then 'autoroute'
        end                                              as road_type,
        snapshot_date
    from source

)

select * from renamed
