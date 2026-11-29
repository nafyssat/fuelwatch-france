{{ config(severity='warn') }}

-- SURVEILLANCE : prix aberrants présents dans la source officielle.
-- Ils sont exclus de la couche Gold (is_price_valid = false) ; ce test les
-- signale sans bloquer le pipeline.
-- Exemple connu : station 33127004, E85 à 0,458 € du 05 au 08/03/2026.
select station_id, fuel_type, price_eur_l, snapshot_date
from {{ ref('stg_silver__prices') }}
where not is_price_valid
