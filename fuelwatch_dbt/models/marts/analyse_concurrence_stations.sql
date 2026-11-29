-- Concurrence locale : pour chaque station et carburant (dernier snapshot),
-- combien de stations vendent le même carburant à moins de 5 km, et à quel prix.
-- Sert à mesurer l'effet de la densité de stations sur le prix.

{% set rayon_km = 5 %}

with prix as (

    select
        station_id, fuel_id, fuel_type, price_eur_l,
        latitude, longitude, road_type,
        departement_code, departement_name, region_name
    from {{ ref('prix_stations_actuels') }}
    where latitude is not null and longitude is not null

),

voisins as (

    select
        a.station_id,
        a.fuel_id,
        count(b.station_id)           as nb_concurrents,
        avg(b.price_eur_l)            as prix_moyen_concurrents
    from prix a
    left join prix b
        on  b.fuel_id = a.fuel_id
        and b.station_id <> a.station_id
        -- pré-filtre rapide (≈ 5,5 km) avant le calcul exact de distance
        and abs(b.latitude - a.latitude) < 0.05
        and abs(b.longitude - a.longitude) < 0.07
        and {{ distance_km('a.latitude', 'a.longitude', 'b.latitude', 'b.longitude') }} <= {{ rayon_km }}
    group by a.station_id, a.fuel_id

)

select
    p.station_id || '-' || p.fuel_id                               as station_fuel_id,
    p.station_id,
    p.fuel_id,
    p.fuel_type,
    p.price_eur_l,
    p.road_type,
    p.departement_code,
    p.departement_name,
    p.region_name,
    p.region_name = 'Île-de-France'                                as is_ile_de_france,
    v.nb_concurrents                                               as nb_concurrents_5km,
    case
        when v.nb_concurrents = 0  then '0 (isolée)'
        when v.nb_concurrents <= 2 then '1-2'
        when v.nb_concurrents <= 5 then '3-5'
        when v.nb_concurrents <= 10 then '6-10'
        else '11+'
    end                                                            as tranche_concurrence,
    round(v.prix_moyen_concurrents, 3)                             as prix_moyen_concurrents,
    round(p.price_eur_l - v.prix_moyen_concurrents, 3)             as ecart_vs_concurrents
from prix p
join voisins v
    on v.station_id = p.station_id and v.fuel_id = p.fuel_id
