-- Un prix au litre hors de [0,50 € ; 4,00 €] est très probablement une erreur de saisie.
-- Le test échoue s'il renvoie au moins une ligne.
select *
from {{ ref('stg_silver__prices') }}
where price_eur_l < 0.5
   or price_eur_l > 4.0
