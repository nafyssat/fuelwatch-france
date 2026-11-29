-- Une ligne par station : on garde la version du dernier snapshot connu.

with stations as (

    select *
    from {{ ref('stg_silver__stations') }}
    qualify row_number() over (partition by station_id order by snapshot_date desc) = 1

),

services as (

    select
        station_id,
        snapshot_date,
        count(*)                                         as nb_services,
        list(service_name order by service_name)         as services
    from {{ ref('stg_silver__services') }}
    group by all

),

automates as (

    select
        station_id,
        snapshot_date,
        bool_or(has_automate_24_24)                      as has_automate_24_24
    from {{ ref('stg_silver__opening_hours') }}
    group by all

),

departements as (

    select * from {{ ref('departements') }}

)

select
    s.station_id,
    s.address,
    s.city,
    s.postal_code,
    s.departement_code,
    d.departement_name,
    d.region_name,
    s.latitude,
    s.longitude,
    s.road_type,
    coalesce(sv.nb_services, 0)                          as nb_services,
    coalesce(sv.services, [])                            as services,
    coalesce(a.has_automate_24_24, false)                as has_automate_24_24,
    s.snapshot_date                                      as last_seen_date,
    s.snapshot_date = (select max(snapshot_date) from {{ ref('stg_silver__stations') }})
                                                         as is_active
from stations s
left join services sv
    on sv.station_id = s.station_id and sv.snapshot_date = s.snapshot_date
left join automates a
    on a.station_id = s.station_id and a.snapshot_date = s.snapshot_date
left join departements d
    on d.departement_code = s.departement_code
