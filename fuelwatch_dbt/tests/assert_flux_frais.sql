{{ config(severity='warn') }}

-- Le flux officiel est parfois figé : le snapshot du 2026-11-20, par exemple,
-- ne contenait aucun prix plus récent que le 2026-11-19 01:19.
-- Ce test signale (sans bloquer le pipeline) les snapshots qui ne contiennent
-- AUCUN prix publié le jour même : des milliers de stations mettent à jour leurs
-- prix chaque nuit, donc leur absence indique un flux figé.
select
    snapshot_date,
    max(price_updated_at) as dernier_prix_publie
from {{ ref('stg_silver__prices') }}
group by snapshot_date
having max(price_updated_at) < snapshot_date::timestamp
