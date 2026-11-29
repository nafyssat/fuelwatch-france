{#
    Exporte chaque modèle du dossier marts/ en Parquet dans R2 :
        r2://<bucket>/gold/<modele>/data.parquet

    Appelée en on-run-end (voir dbt_project.yml), uniquement sur la target prod,
    pour que la couche Gold survive au runner éphémère de GitHub Actions et
    qu'un dashboard puisse la lire directement depuis R2.

    Sécurité : si un modèle ou un test bloquant a échoué pendant le run, RIEN
    n'est exporté. La couche Gold publiée reste celle de la veille, cohérente,
    plutôt qu'un mélange de tables à jour et de tables manquantes.
#}
{% macro export_gold_to_r2(results) %}

    {% if not execute or target.name != 'prod' or flags.WHICH not in ['build', 'run'] %}
        {{ return('') }}
    {% endif %}

    {% set failures = results | selectattr('status', 'in', ['error', 'fail']) | list %}
    {% if failures %}
        {{ exceptions.raise_compiler_error(
            failures | length ~ " échec(s) pendant le run : export Gold vers R2 annulé."
        ) }}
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
