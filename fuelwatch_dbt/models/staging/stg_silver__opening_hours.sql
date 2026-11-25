with source as (

    select * from {{ source('silver', 'opening_hours') }}

),

renamed as (

    select
        station_id,
        cast(day_id as integer)                     as day_of_week,   -- 1 = lundi ... 7 = dimanche
        day_name,
        is_closed,
        try_cast(opening_time as time)              as opening_time,
        try_cast(closing_time as time)              as closing_time,
        coalesce(automate_24_24 = '1', false)       as has_automate_24_24,
        snapshot_date
    from source

)

select * from renamed
