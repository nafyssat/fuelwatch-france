-- Prix moyen par jour, carburant et type de route (route / autoroute),
-- pour mesurer le surcoût autoroutier dans le temps. Prix périmés exclus.

select
    p.snapshot_date || '-' || p.fuel_id || '-' || s.road_type   as agg_id,
    p.snapshot_date,
    p.fuel_id,
    p.fuel_type,
    s.road_type,
    count(distinct p.station_id)                                as nb_stations,
    round(avg(p.price_eur_l), 3)                                as prix_moyen
from {{ ref('fct_prix') }} p
join {{ ref('dim_stations') }} s
    on s.station_id = p.station_id
where not p.is_stale
  and s.road_type is not null
group by all
