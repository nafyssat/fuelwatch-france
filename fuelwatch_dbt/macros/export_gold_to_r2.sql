{#
    Exporte chaque modèle du dossier marts/ en Parquet dans R2 :
        r2://<bucket>/gold/<modele>/data.parquet

    Appelée en on-run-end (voir dbt_project.yml), uniquement sur la target prod,
    pour que la couche Gold survive au runner éphémère de GitHub Actions et
    qu'un dashboard puisse la lire directement depuis R2.
#}
{% macro export_gold_to_r2() %}

    {% if not execute or target.name != 'prod' %}
        {{ return('') }}
    {% endif %}

    {% set bucket = env_var('R2_BUCKET_NAME') %}

    {% for node in graph.nodes.values()
        if node.resource_type == 'model' and 'marts' in node.fqn %}

        {% set relation = api.Relation.create(
            database=node.database, schema=node.schema, identifier=node.alias
        ) %}
        {% set path = 'r2://' ~ bucket ~ '/gold/' ~ node.name ~ '/data.parquet' %}

        {% do log('Export Gold -> ' ~ path, info=true) %}
        {% do run_query("copy " ~ relation ~ " to '" ~ path ~ "' (format parquet)") %}

    {% endfor %}

{% endmacro %}
