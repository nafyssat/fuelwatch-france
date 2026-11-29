-- Prix national par carburant et jour (hors prix périmés),
-- avec l'évolution par rapport au snapshot précédent.

with daily as (

    select
        snapshot_date,
        fuel_id,
        fuel_type,
        count(distinct station_id)              as nb_stations,
        round(avg(price_eur_l), 3)              as prix_moyen,
        round(median(price_eur_l), 3)           as prix_median,
        round(quantile_cont(price_eur_l, 0.1), 3) as prix_p10,
        round(quantile_cont(price_eur_l, 0.9), 3) as prix_p90,
        min(price_eur_l)                        as prix_min,
        max(price_eur_l)                        as prix_max
    from {{ ref('fct_prix') }}
    where not is_stale
    group by all

)

select
    snapshot_date || '-' || fuel_id                                                 as agg_id,
    *,
    round(
        prix_moyen - lag(prix_moyen) over (partition by fuel_id order by snapshot_date),
        3
    )                                                                               as variation_vs_veille
from daily
