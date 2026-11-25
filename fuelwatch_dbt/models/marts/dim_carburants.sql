select
    fuel_id,
    fuel_type,
    fuel_label,
    fuel_family
from {{ ref('carburants') }}
