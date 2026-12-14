-- Une ligne par offre : on lit le JSON brut, on type les colonnes,
-- et on ne garde que la version la plus récente de chaque offre.

with source as (

    select * from {{ source('raw', 'offres_raw') }}

),

colonnes as (

    select
        donnees:id::varchar                                         as offre_id,
        donnees:intitule::varchar                                   as intitule,
        donnees:description_extrait::varchar                        as description_extrait,
        try_to_timestamp_ntz(donnees:date_creation::varchar)        as date_creation,
        donnees:entreprise::varchar                                 as entreprise,
        donnees:region::varchar                                     as region,
        donnees:departement::varchar                                as departement,
        donnees:ville::varchar                                      as ville,
        donnees:salaire_min::number(10, 0)                          as salaire_min,
        donnees:salaire_max::number(10, 0)                          as salaire_max,
        donnees:salaire_estime_adzuna::boolean                      as salaire_estime_adzuna,
        donnees:type_contrat::varchar                               as type_contrat,
        donnees:temps_travail::varchar                              as temps_travail,
        donnees:categorie::varchar                                  as categorie,
        donnees:lien::varchar                                       as lien,
        donnees:mot_cle_recherche::varchar                          as mot_cle_recherche,
        try_to_timestamp_ntz(donnees:date_extraction::varchar)      as date_extraction,
        nom_fichier,
        date_chargement
    from source

),

derniere_version as (

    select *
    from colonnes
    qualify row_number() over (
        partition by offre_id
        order by date_extraction desc, date_chargement desc
    ) = 1

)

select
    *,
    -- Métier déduit de l'intitulé, par règles simples (l'ordre compte)
    case
        when lower(intitule) like '%data center%'                          then 'autre'
        when lower(intitule) like '%analytics engineer%'                   then 'analytics engineer'
        when lower(intitule) like '%ingénieur data%'
          or lower(intitule) like '%ingenieur data%'
          or regexp_like(lower(intitule), '.*data[ a-z&/-]{0,20}engineer.*') then 'data engineer'
        when lower(intitule) like '%data scien%'                           then 'data scientist'
        when lower(intitule) like '%analyste data%'
          or (lower(intitule) not like '%business analy%'
              and regexp_like(lower(intitule), '.*data[ a-z&/-]{0,20}analy[sz]t.*')) then 'data analyst'
        else 'autre'
    end as metier
from derniere_version
