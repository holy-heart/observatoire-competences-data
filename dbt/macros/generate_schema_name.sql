{#
  Choisit le schéma Snowflake de chaque modèle.
  - En CI (target "ci") : TOUT va dans un seul schéma jetable, ex. CI_PR_12,
    pour ne jamais toucher aux tables de production.
  - Sinon : on utilise directement le nom demandé (STAGING, MARTS, SNAPSHOTS...),
    au lieu du nom par défaut de dbt ("STAGING_MARTS").
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if target.name == 'ci' or custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
