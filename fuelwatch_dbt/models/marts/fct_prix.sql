{{
    config(
        materialized='incremental',
        unique_key='price_id',
        incremental_strategy='delete+insert'
    )
}}

-- Une ligne par station, carburant et snapshot.
-- Incrémental : à chaque run, seuls les snapshots plus récents que le dernier
-- déjà chargé sont traités, ce qui construit l'historique jour après jour.

with prices as (

    select * from {{ ref('stg_silver__prices') }}
    where is_price_valid

    {% if is_incremental() %}
    and snapshot_date > (select max(snapshot_date) from {{ this }})
    {% endif %}

),

stations as (

    select station_id, snapshot_date, departement_code
    from {{ ref('stg_silver__stations') }}

)

select
    p.price_id,
    p.station_id,
    p.fuel_id,
    p.fuel_type,
    s.departement_code,
    p.price_eur_l,
    p.price_updated_at,
    date_diff('day', p.price_updated_at::date, p.snapshot_date)                as price_age_days,
    date_diff('day', p.price_updated_at::date, p.snapshot_date)
        > {{ var('stale_price_days') }}                                        as is_stale,
    p.snapshot_date,
    p.ingested_at
from prices p
left join stations s
    on s.station_id = p.station_id and s.snapshot_date = p.snapshot_date
