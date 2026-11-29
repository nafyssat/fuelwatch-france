-- Quand les stations changent-elles leurs prix ?
-- Un "changement" = un prix différent du précédent pour la même station et le même carburant
-- (les simples re-confirmations d'un prix identique sont ignorées).
-- Agrégé par jour de la semaine, heure et sens (hausse / baisse).

with publications as (

    select distinct station_id, fuel_id, fuel_type, price_updated_at, price_eur_l
    from {{ ref('fct_prix') }}

),

avec_precedent as (

    select
        *,
        lag(price_eur_l) over (
            partition by station_id, fuel_id order by price_updated_at
        ) as prix_precedent
    from publications

),

changements as (

    select
        fuel_type,
        price_updated_at,
        case when price_eur_l > prix_precedent then 'hausse' else 'baisse' end  as sens,
        price_eur_l - prix_precedent                                            as variation
    from avec_precedent
    where prix_precedent is not null
      and price_eur_l <> prix_precedent

)

select
    fuel_type || '-' || isodow(price_updated_at) || '-' || hour(price_updated_at) || '-' || sens
                                            as agg_id,
    fuel_type,
    isodow(price_updated_at)                as jour_semaine,      -- 1 = lundi ... 7 = dimanche
    dayname(price_updated_at)               as jour_nom,
    hour(price_updated_at)                  as heure,
    sens,
    count(*)                                as nb_changements,
    round(avg(variation), 4)                as variation_moyenne
from changements
group by all
