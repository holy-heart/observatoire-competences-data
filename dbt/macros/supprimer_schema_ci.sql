{#
  Supprime le schéma jetable de la CI une fois les vérifications terminées.
  Usage : dbt run-operation supprimer_schema_ci --target ci
  Sécurité : refuse de s'exécuter hors de la cible "ci".
#}
{% macro supprimer_schema_ci() %}
    {% if target.name != 'ci' %}
        {{ exceptions.raise_compiler_error("supprimer_schema_ci ne s'utilise qu'avec --target ci") }}
    {% endif %}
    {% set requete = "drop schema if exists " ~ target.database ~ "." ~ target.schema ~ " cascade" %}
    {% do run_query(requete) %}
    {{ log("Schéma supprimé : " ~ target.schema, info=True) }}
{% endmacro %}
