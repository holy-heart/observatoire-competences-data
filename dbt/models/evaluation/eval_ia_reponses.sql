-- Rejoue l'extraction par IA sur les 30 offres annotées, avec CHAQUE modèle à comparer
-- (liste dans la variable dbt modeles_eval).
-- Incrémental : un couple (offre, modèle) déjà traité ne repasse jamais par l'IA.

{{ config(
    materialized = 'incremental',
    unique_key = ['offre_id', 'modele'],
    tags = ['ia'],
    query_tag = 'eval_ia'
) }}

with offres as (

    select s.offre_id, s.intitule, s.description_extrait
    from {{ ref('stg_offres') }} as s
    inner join {{ ref('annotations_ia') }} as a on a.offre_id = s.offre_id

)

{% for modele in var('modeles_eval') %}
, reponses_{{ loop.index }} as (

    select
        offre_id,
        '{{ modele }}' as modele,
        {{ extraire_offre_ia("'" ~ modele ~ "'", "intitule", "description_extrait") }} as reponse
    from offres
    {% if is_incremental() %}
    where offre_id not in (select offre_id from {{ this }} where modele = '{{ modele }}')
    {% endif %}

)
{% endfor %}

select
    offre_id,
    modele,
    reponse,
    current_timestamp() as date_traitement
from (
    {% for modele in var('modeles_eval') %}
    select * from reponses_{{ loop.index }}
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
)
