-- Une ligne par offre, avec le niveau et le télétravail.
-- Méthode : on prend la réponse de l'IA ; si l'IA ne sait pas (non_precise) ou n'a pas
-- encore traité l'offre, on se rabat sur les règles par mots-clés.

with offres as (

    select
        *,
        lower(intitule || ' ' || coalesce(description_extrait, '')) as texte
    from {{ ref('stg_offres') }}

),

ia as (

    select offre_id, niveau, teletravail
    from {{ ref('int_offres_ia') }}

),

regles as (

    select
        offre_id,
        intitule,
        entreprise,
        metier,
        coalesce(region, 'Non précisée')        as region,
        departement,
        date_creation,
        salaire_min,
        salaire_max,
        salaire_estime_adzuna,
        -- Niveau : on ne regarde que l'intitulé (la description contient trop de faux indices,
        -- ex. "expertise" n'est pas "expert")
        case
            when lower(intitule) like '%stage%' or lower(intitule) like '%stagiaire%'
              or lower(intitule) like '%alternan%' or lower(intitule) like '%apprenti%'
              or lower(intitule) like '%internship%' or lower(intitule) like '%junior%'
              or lower(intitule) like '%débutant%' or lower(intitule) like '%jeune diplômé%'
              or lower(intitule) like '%graduate%'
                then 'junior'
            when lower(intitule) like '%senior%' or lower(intitule) like '%lead%'
              or lower(intitule) like '%principal%' or lower(intitule) like '%sénior%'
                then 'senior'
            when lower(intitule) like '%confirmé%' or lower(intitule) like '%confirme%'
              or lower(intitule) like '%expérimenté%'
                then 'confirme'
            else 'non_precise'
        end                                     as niveau,
        case
            when texte like '%full remote%' or texte like '%100% télétravail%'
              or texte like '%full télétravail%' or texte like '%télétravail total%'
                then 'total'
            when texte like '%télétravail%' or texte like '%teletravail%'
              or texte like '%remote%' or texte like '%hybride%'
                then 'partiel'
            else 'non_precise'
        end                                     as teletravail,
        type_contrat,
        lien
    from offres

)

select
    regles.offre_id,
    regles.intitule,
    regles.entreprise,
    regles.metier,
    regles.region,
    regles.departement,
    regles.date_creation,
    regles.salaire_min,
    regles.salaire_max,
    regles.salaire_estime_adzuna,
    case
        when ia.niveau is null or ia.niveau = 'non_precise' then regles.niveau
        else ia.niveau
    end as niveau,
    case
        when ia.teletravail is null or ia.teletravail = 'non_precise' then regles.teletravail
        else ia.teletravail
    end as teletravail,
    regles.type_contrat,
    regles.lien
from regles
left join ia on ia.offre_id = regles.offre_id
