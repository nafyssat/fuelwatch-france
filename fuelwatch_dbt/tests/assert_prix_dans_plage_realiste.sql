-- BLOQUANT : aucun prix hors de [0,50 € ; 4,00 €] ne doit atteindre la couche Gold.
-- Le test échoue s'il renvoie au moins une ligne.
select *
from {{ ref('fct_prix') }}
where price_eur_l < 0.5
   or price_eur_l > 4.0
