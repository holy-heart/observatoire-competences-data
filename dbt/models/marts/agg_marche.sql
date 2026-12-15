-- Indicateurs de marché par métier, région et niveau.
-- Le salaire médian n'utilise QUE les salaires affichés dans les offres (pas ceux estimés par Adzuna),
-- et seulement des montants annuels plausibles (>= 15 000 €, pour écarter les taux journaliers).

with offres as (

    select
        *,
        case
            when not salaire_estime_adzuna
             and salaire_min >= 15000
             and salaire_max is not null
            then (salaire_min + salaire_max) / 2
        end as salaire_affiche
    from {{ ref('fct_offres') }}

),

par_groupe as (

    select
        metier,
        region,
        niveau,
        count(*)                                               as nb_offres,
        count(salaire_affiche)                                 as nb_salaires_affiches,
        median(salaire_affiche)                                as salaire_median,
        avg(iff(teletravail in ('partiel', 'total'), 1, 0))    as part_teletravail
    from offres
    group by metier, region, niveau

)

select
    metier::varchar                                            as metier,
    region::varchar                                            as region,
    niveau::varchar                                            as niveau,
    nb_offres::integer                                         as nb_offres,
    nb_salaires_affiches::integer                              as nb_salaires_affiches,
    salaire_median::float                                      as salaire_median,
    part_teletravail::float                                    as part_teletravail,
    -- part des offres juniors dans le même métier et la même région
    (sum(iff(niveau = 'junior', nb_offres, 0)) over (partition by metier, region)
        / sum(nb_offres) over (partition by metier, region))::float as part_junior_metier_region
from par_groupe
