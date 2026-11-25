-- Les coordonnées des stations doivent tomber dans l'emprise de la France métropolitaine.
-- (À élargir si le flux inclut un jour l'outre-mer.)
select *
from {{ ref('stg_silver__stations') }}
where latitude  not between 41.0 and 51.5
   or longitude not between -5.5 and 10.0
