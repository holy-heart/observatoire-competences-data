-- Évaluation de l'IA face aux annotations humaines (vérité terrain), une ligne par méthode :
--   - chaque modèle d'IA de la variable modeles_eval
--   - la méthode "mots-clés" (dictionnaire) de l'étape 3, pour comparaison (compétences seulement)
-- Compétences : précision, rappel et F1, après normalisation par le dictionnaire (des deux côtés).
-- Niveau et télétravail : taux de bonnes réponses.

{{ config(tags = ['ia']) }}

with annotations as (

    select * from {{ ref('annotations_ia') }}

),

dictionnaire as (

    select alias, competence from {{ ref('ref_competences') }}

),

reponses as (

    select * from {{ ref('eval_ia_reponses') }}

),

-- Ce qu'il fallait trouver : les compétences annotées, normalisées
attendues as (

    select distinct a.offre_id, d.competence
    from annotations as a,
        lateral flatten(input => split(coalesce(a.competences, ''), '|')) as element
    inner join dictionnaire as d on d.alias = lower(trim(element.value::varchar))

),

-- Ce que chaque méthode a trouvé, normalisé de la même façon
trouvees as (

    select distinct r.modele as methode, r.offre_id, d.competence
    from reponses as r,
        lateral flatten(input => r.reponse:competences) as element
    inner join dictionnaire as d on d.alias = lower(trim(element.value::varchar))

    union all

    select distinct 'mots-clés (dictionnaire)' as methode, oc.offre_id, oc.competence
    from {{ ref('fct_offres_competences') }} as oc
    where oc.source in ('dictionnaire', 'les_deux')
      and oc.offre_id in (select offre_id from annotations)

),

methodes as (

    select distinct modele as methode from reponses
    union all
    select 'mots-clés (dictionnaire)'

),

-- Pour chaque méthode : combien trouvées, et combien de celles-ci sont justes
score_competences as (

    select
        m.methode,
        count(t.competence)                                    as nb_trouvees,
        count(case when a.competence is not null then 1 end)   as nb_justes
    from methodes as m
    left join trouvees as t on t.methode = m.methode
    left join attendues as a
        on a.offre_id = t.offre_id
       and a.competence = t.competence
    group by m.methode

),

score_champs as (

    select
        r.modele                                                         as methode,
        avg(iff(r.reponse:niveau::varchar = a.niveau, 1, 0))             as taux_niveau,
        avg(iff(r.reponse:teletravail::varchar = a.teletravail, 1, 0))   as taux_teletravail
    from reponses as r
    inner join annotations as a on a.offre_id = r.offre_id
    group by r.modele

)

select
    s.methode,
    (select count(*) from attendues)                         as nb_attendues,
    s.nb_trouvees,
    s.nb_justes,
    -- précision : parmi ce que la méthode a trouvé, la part qui est juste
    round(div0(s.nb_justes, s.nb_trouvees), 3)                as precision_competences,
    -- rappel : parmi ce qu'il fallait trouver, la part que la méthode a trouvée
    round(div0(s.nb_justes, (select count(*) from attendues)), 3) as rappel_competences,
    -- F1 : moyenne "harmonique" des deux, pénalise une méthode forte d'un côté et nulle de l'autre
    round(div0(2 * precision_competences * rappel_competences,
               precision_competences + rappel_competences), 3) as f1_competences,
    round(c.taux_niveau, 3)                                   as taux_niveau,
    round(c.taux_teletravail, 3)                              as taux_teletravail
from score_competences as s
left join score_champs as c on c.methode = s.methode
order by f1_competences desc
