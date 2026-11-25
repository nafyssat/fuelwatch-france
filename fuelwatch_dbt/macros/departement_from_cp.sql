{#
    Déduit le code département à partir du code postal.
    - Corse : 200xx-201xx -> 2A, 202xx-206xx -> 2B
    - Outre-mer : 97xxx / 98xxx -> 3 premiers chiffres (971, 972...)
    - Sinon : 2 premiers chiffres
#}
{% macro departement_from_cp(postal_code) %}
    case
        when {{ postal_code }} is null or length({{ postal_code }}) <> 5 then null
        when left({{ postal_code }}, 2) = '20'
            then case when left({{ postal_code }}, 3) in ('200', '201') then '2A' else '2B' end
        when left({{ postal_code }}, 2) in ('97', '98') then left({{ postal_code }}, 3)
        else left({{ postal_code }}, 2)
    end
{% endmacro %}
