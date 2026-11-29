-- Prix par département, carburant et jour (hors prix périmés).

with prix as (

    select * from {{ ref('fct_prix') }}
    where not is_stale

),

departements as (

    select * from {{ ref('departements') }}

)

select
    p.snapshot_date || '-' || p.departement_code || '-' || p.fuel_id   as agg_id,
    p.snapshot_date,
    p.departement_code,
    d.departement_name,
    d.region_name,
    p.fuel_id,
    p.fuel_type,
    count(distinct p.station_id)                                        as nb_stations,
    round(avg(p.price_eur_l), 3)                                        as prix_moyen,
    round(median(p.price_eur_l), 3)                                     as prix_median,
    round(quantile_cont(p.price_eur_l, 0.1), 3)                         as prix_p10,
    round(quantile_cont(p.price_eur_l, 0.9), 3)                         as prix_p90,
    min(p.price_eur_l)                                                  as prix_min,
    max(p.price_eur_l)                                                  as prix_max
from prix p
left join departements d
    on d.departement_code = p.departement_code
group by all
