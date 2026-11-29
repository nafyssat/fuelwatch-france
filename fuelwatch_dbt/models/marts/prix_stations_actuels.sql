-- Prix en vigueur dans chaque station active, au dernier snapshot (prix périmés exclus).
-- Petite table pensée pour le dashboard : carte et classement des stations.

with dernier_snapshot as (

    select max(snapshot_date) as snapshot_date from {{ ref('fct_prix') }}

)

select
    p.station_id || '-' || p.fuel_id                as station_fuel_id,
    p.snapshot_date,
    p.station_id,
    s.address,
    s.city,
    s.postal_code,
    s.departement_code,
    s.departement_name,
    s.region_name,
    s.latitude,
    s.longitude,
    s.road_type,
    s.has_automate_24_24,
    p.fuel_id,
    p.fuel_type,
    p.price_eur_l,
    p.price_updated_at
from {{ ref('fct_prix') }} p
join dernier_snapshot d
    on p.snapshot_date = d.snapshot_date
join {{ ref('dim_stations') }} s
    on s.station_id = p.station_id
where not p.is_stale
