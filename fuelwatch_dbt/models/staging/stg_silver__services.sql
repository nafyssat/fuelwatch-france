with source as (

    select * from {{ source('silver', 'services') }}

),

renamed as (

    select
        station_id || '-' || service_name || '-' || snapshot_date::varchar  as station_service_id,
        station_id,
        trim(service_name)                                                  as service_name,
        snapshot_date
    from source

)

select * from renamed
