-- Extraction par IA : une ligne par offre, avec ce que l'IA a lu dans le texte.
-- INCRÉMENTAL : à chaque lancement, seules les offres jamais traitées passent par l'IA
-- (les autres sont déjà dans la table et n'y repassent jamais -> on ne paie qu'une fois).

{{ config(
    materialized = 'incremental',
    unique_key = 'offre_id',
    tags = ['ia']
) }}

with a_traiter as (

    select offre_id, intitule, description_extrait
    from {{ ref('stg_offres') }}

    {% if is_incremental() %}
    -- {{ this }} = la table int_offres_ia telle qu'elle existe déjà dans Snowflake
    where offre_id not in (select offre_id from {{ this }})
    {% endif %}

),

reponses as (

    select
        offre_id,
        '{{ var("modele_ia") }}' as modele_ia,
        {{ extraire_offre_ia("'" ~ var("modele_ia") ~ "'", "intitule", "description_extrait") }} as reponse
    from a_traiter

)

select
    offre_id,
    modele_ia,
    reponse,                                         -- la réponse brute, gardée pour vérification
    reponse:competences::array          as competences,
    reponse:niveau::varchar             as niveau,
    reponse:salaire_min::number(10, 0)  as salaire_min,
    reponse:salaire_max::number(10, 0)  as salaire_max,
    reponse:teletravail::varchar        as teletravail,
    current_timestamp()                 as date_traitement
from reponses
