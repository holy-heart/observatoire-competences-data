{#
  Appelle l'IA de Snowflake (AI_COMPLETE) sur une offre et renvoie un objet JSON
  au format imposé : competences, niveau, salaire_min, salaire_max, teletravail.

  modele      : expression SQL qui donne le nom du modèle (ex. 'claude-haiku-4-5')
  intitule    : colonne de l'intitulé
  description : colonne de l'extrait de description
#}
{% macro extraire_offre_ia(modele, intitule, description) %}
ai_complete(
    model => {{ modele }},
    prompt => $$Tu analyses une offre d'emploi du domaine data (France).
Lis l'intitulé ET le texte ci-dessous (le texte est souvent coupé) et extrais :
- competences : les technologies et outils demandés (langages, logiciels, plateformes cloud,
  bases de données, frameworks), chacun en minuscules et sous son nom le plus court
  (ex. "python", "sql", "power bi", "aws", "databricks"). Pas de tâches ni de qualités
  (pas de "collecte de données", "rigueur"...). N'invente rien : seulement ce qui est écrit.
- niveau : junior (stage, alternance, débutant, junior, 0 à 2 ans), confirme (confirmé, 3 à 5 ans),
  senior (senior, lead, 6 ans et plus), ou non_precise si ni l'intitulé ni le texte ne le disent.
- salaire_min et salaire_max : salaire ANNUEL BRUT en euros, seulement s'il est écrit.
  S'il n'est pas écrit, n'inclus pas ces champs.
- teletravail : aucun, partiel, total, ou non_precise si rien n'en parle.

Intitulé : $$ || coalesce({{ intitule }}, '') || $$
Texte : $$ || coalesce({{ description }}, ''),
    model_parameters => {'temperature': 0, 'max_tokens': 500},
    response_format => {
        'type': 'json',
        'schema': {
            'type': 'object',
            'properties': {
                'competences': {'type': 'array', 'items': {'type': 'string'}},
                'niveau': {'type': 'string', 'enum': ['junior', 'confirme', 'senior', 'non_precise']},
                'salaire_min': {'type': 'number'},
                'salaire_max': {'type': 'number'},
                'teletravail': {'type': 'string', 'enum': ['aucun', 'partiel', 'total', 'non_precise']}
            },
            'required': ['competences', 'niveau', 'teletravail']
        }
    }
)
{% endmacro %}
