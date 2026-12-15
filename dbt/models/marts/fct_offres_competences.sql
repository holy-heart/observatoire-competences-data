-- Une ligne par couple (offre, compétence) : quelles compétences chaque offre demande.
-- Deux méthodes, combinées :
--   1. dictionnaire : on cherche chaque alias du seed comme mot entier dans l'intitulé + l'extrait
--   2. ia           : les compétences lues par l'IA, ramenées au nom normalisé grâce au seed
-- La colonne source dit qui l'a trouvée : dictionnaire, ia, ou les_deux.

with offres as (

    select
        offre_id,
        lower(intitule || ' ' || coalesce(description_extrait, '')) as texte
    from {{ ref('stg_offres') }}

),

dictionnaire as (

    select alias, competence from {{ ref('ref_competences') }}

),

-- Méthode 1 : recherche des alias dans le texte
par_dictionnaire as (

    select distinct
        offres.offre_id,
        dictionnaire.competence
    from offres
    inner join dictionnaire
        -- "mot entier" : l'alias n'est ni précédé ni suivi d'une lettre ou d'un chiffre
        on regexp_instr(
            offres.texte,
            '(^|[^a-z0-9])' || dictionnaire.alias || '([^a-z0-9]|$)'
        ) > 0

),

-- Méthode 2 : compétences de l'IA. La liste est "dépliée" (une ligne par élément),
-- puis chaque élément est cherché dans le dictionnaire. Ce qui n'y est pas est ignoré.
par_ia as (

    select distinct
        ia.offre_id,
        dictionnaire.competence
    from {{ ref('int_offres_ia') }} as ia,
        lateral flatten(input => ia.competences) as element
    inner join dictionnaire
        on dictionnaire.alias = lower(trim(element.value::varchar))

)

select
    coalesce(d.offre_id, i.offre_id)::varchar       as offre_id,
    coalesce(d.competence, i.competence)::varchar   as competence,
    case
        when d.offre_id is not null and i.offre_id is not null then 'les_deux'
        when d.offre_id is not null then 'dictionnaire'
        else 'ia'
    end::varchar                                    as source
from par_dictionnaire as d
full outer join par_ia as i
    on d.offre_id = i.offre_id
   and d.competence = i.competence
