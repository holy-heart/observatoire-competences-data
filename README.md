# Analyse des offres d'emploi data en France : quelles compétences le marché demande-t-il ?

![CI](https://github.com/holy-heart/observatoire-competences-data/actions/workflows/ci.yml/badge.svg)

Ce projet récupère chaque jour les **offres d'emploi data** publiées en France (data engineer, data analyst,
data scientist, analytics engineer), les analyse, et en extrait avec l'IA les **compétences demandées**,
le niveau, le salaire et le télétravail. Le résultat est un tableau de bord du marché de l'emploi data.

**Stack :** Python · Snowflake · dbt · Snowflake Cortex (IA) · Airflow 3 · Docker · GitHub Actions (CI/CD) · Streamlit

---

## Le problème

**TalentData** (client fictif) est un organisme de formation qui conçoit des parcours pour devenir data
engineer, data analyst, data scientist ou analytics engineer. Pour savoir **quoi enseigner**, il doit
répondre à trois questions, à partir d'offres réelles plutôt que d'intuitions :

- Quels métiers data recrutent, et où ?
- Quelles compétences sont demandées pour chaque métier ?
- Quels salaires, et quelle place pour les juniors ?

## 4 résultats

Sur **1 090 offres** publiées en France entre le 14/11/2026 et le 16/12/2026 :

1. **Data engineer est le métier le plus recherché** (340 offres), mais seulement **14 %** des offres
   sont ouvertes aux juniors.
2. **SQL, dbt, Python** sont les trois compétences les plus citées dans les offres de data engineer.
3. Le **salaire annuel brut médian** d'un data engineer est de **46 000 €**, calculé sur les 111 offres
   (sur 340) qui affichent un salaire.
4. **Analytics engineer reste un métier rare en France** : environ 60 offres sur la période, contre près
   de 300 pour data engineer.

## Architecture

```mermaid
flowchart LR
    A[API Adzuna] -->|Python : extraction| B[Fichiers JSONL]
    B -->|Python : PUT + COPY INTO| C[(Snowflake<br/>RAW)]
    C -->|dbt| D[STAGING<br/>stg_offres]
    D -->|dbt snapshot| E[SNAPSHOTS<br/>historique SCD2]
    D -->|dbt + Cortex AI_COMPLETE| F[INTERMEDIATE<br/>int_offres_ia]
    D --> G[MARTS<br/>faits, dimensions, agrégats]
    F --> G
    G --> H[Streamlit<br/>tableau de bord]
    I[Airflow 3 dans Docker] -. chaque jour .-> A
    J[GitHub Actions] -. CI : tests à chaque PR<br/>CD : déploiement dbt .-> G
```

Dans Snowflake, les données traversent **6 couches**, des offres brutes jusqu'aux tables lues par le
tableau de bord :

| Couche de données | Contenu |
|---|---|
| **RAW** | les offres brutes, en JSON (colonne VARIANT), avec le nom du fichier et la date de chargement |
| **STAGING** | une ligne par offre, colonnes typées, métier déduit de l'intitulé ; seeds (dictionnaire des compétences, annotations) |
| **SNAPSHOTS** | l'historique des offres modifiées (SCD de type 2) |
| **INTERMEDIATE** | l'extraction par IA, incrémentale |
| **MARTS** | les tables finales : `fct_offres`, `dim_competences`, `fct_offres_competences` (table de liaison), `agg_marche`. Elles combinent STAGING et les réponses de l'IA (INTERMEDIATE) |
| **EVALUATION** | les réponses de deux modèles d'IA et leurs scores face aux annotations |

📖 **[Documentation des données](https://holy-heart.github.io/observatoire-competences-data/)** : chaque table, chaque colonne, et le graphe de lignage interactif (générée par dbt à chaque déploiement).

**Orchestration.** Airflow 3, lancé dans Docker, exécute le pipeline chaque jour, en trois tâches qui
s'enchaînent seulement si la précédente a réussi : **extraire** les offres d'Adzuna → les **charger**
dans Snowflake → **dbt build** (transformations, IA sur les nouvelles offres, tests). Chaque tâche a deux
nouvelles tentatives en cas d'échec, sauf l'extraction, pour ne pas gaspiller le quota de l'API.

![DAG Airflow](docs/images/dag_airflow.png)

## Le tableau de bord

Application Streamlit hébergée dans Snowflake, en 3 pages : le marché, les compétences, la qualité de l'IA.

![Marché](docs/images/marche_1.png)
![Marché : chiffres clés](docs/images/marche_2.png)
![Compétences](docs/images/competences_1.png)
![Qualité de l'IA](docs/images/qualite_ia.png)

## L'IA : méthode et résultats

**Extraction.** Chaque offre (intitulé + extrait) est envoyée à Snowflake Cortex (`AI_COMPLETE`), avec une
**température de 0** (réponses déterministes : la même offre donne toujours la même réponse) et un
**schéma JSON imposé** : compétences, niveau, salaire, télétravail. Le modèle
dbt est **incrémental** : une offre ne passe qu'une seule fois par l'IA. Le nom du modèle est une
variable dbt. Les compétences trouvées sont normalisées par un dictionnaire de 119 alias
(ex. « pyspark » → Spark).

**Évaluation.** 30 offres tirées au hasard ont été annotées à la main, à partir du même extrait que l'IA.
Trois méthodes sont comparées à ces annotations :

| Méthode | Précision | Rappel | F1 compétences | Niveau juste | Coût pour 1 000 offres |
|---|---|---|---|---|---|
| **claude-haiku-4-5** | 0,94 | 0,91 | **0,92** | 28/30 | **~1 crédit (≈ 3 $)** |
| claude-sonnet-4-6 | 0,74 | 0,91 | 0,82 | 29/30 | ~3 crédits (≈ 10 $) |
| Mots-clés (dictionnaire) | 0,91 | 0,97 | 0,94 | — | 0 |

**Choix : claude-haiku-4-5**, aussi bon que Sonnet sur l'essentiel pour 3 fois moins cher
(détail dans [docs/decisions.md](docs/decisions.md)). L'analyse des écarts montre que Sonnet est
pénalisé par une consigne d'annotation qui ne tranchait pas entre compétence et domaine
(« machine learning »). Le score des mots-clés est flatteur, car l'évaluation ne compte que les
compétences du dictionnaire, qui sont aussi les seules que cette méthode peut trouver.

## Qualité et fiabilité

- **35 tests dbt** : unicité, valeurs acceptées, intégrité référentielle, salaire min ≤ max.
- **Contrats dbt** sur les tables finales : colonnes et types garantis.
- **Chargement idempotent** : relancer ne crée aucun doublon (Snowflake mémorise les fichiers chargés).
- **CI à chaque pull request** : ruff, tests Python (API simulée), test d'import du DAG, puis
  `dbt build` dans un **schéma jetable** (`CI_PR_<n>`), supprimé à la fin. Les modèles d'IA sont
  exclus et lus en production grâce à `--defer`, pour ne pas payer l'IA à chaque test.
- **CD après chaque fusion** : reconstruction des tables de production.
- **Aucun secret dans le dépôt** : clés dans `.env` (local) et dans les secrets GitHub (CI/CD).
  Connexion à Snowflake par **clé RSA**, avec un utilisateur de service et un rôle au moindre privilège.

![La CI bloque une PR dont un test échoue](docs/images/ci_rouge.png)

**Sécurité : un rôle Snowflake par usage, avec le minimum de droits** (voir `snowflake/setup.sql`) :
- `ROLE_PIPELINE` (Airflow et CD) : le seul rôle qui écrit en production ;
- `ROLE_CI` (la CI, avec son propre utilisateur et sa propre clé) : lit la production, mais n'écrit que dans son schéma jetable `CI_PR_n`. Une pull request ne peut donc pas modifier la production ;
- `ROLE_LECTURE` (analystes) : lit seulement les tables finales (MARTS).

## Lancer le projet

**Prérequis :** Python 3.12 et [uv](https://docs.astral.sh/uv/), un compte Snowflake, une clé API Adzuna,
Docker Desktop.

```bash
# 1. Installer
uv sync
cp .env.example .env            # puis remplir les variables

# 2. Snowflake : lancer snowflake/setup.sql dans Snowsight (entrepôt, rôle, base, utilisateur de service)

# 3. Extraire et charger
uv run python -m ingestion.extract
uv run python -m ingestion.load

# 4. Transformer
cd dbt
uv run --env-file ../.env dbt build

# 5. Orchestrer avec Airflow (dans Docker)
cd ../airflow
cp .env.example .env            # chemin de la clé privée Snowflake
docker compose build
docker compose up airflow-init
docker compose up -d            # interface sur http://localhost:8080
```

Le tableau de bord (`streamlit/streamlit_app.py`) se crée dans Snowsight, rubrique Streamlit.

## Structure du dépôt

```
ingestion/     extraction Adzuna et chargement Snowflake (Python)
tests/         tests de l'extraction (API simulée)
snowflake/     mise en place de Snowflake (SQL)
dbt/           modèles, tests, seeds, snapshot, macros
airflow/       DAG, Dockerfile, docker-compose
streamlit/     tableau de bord
.github/       CI et CD
docs/          décisions et captures
```

## Limites

- **Quota de l'API Adzuna** (25 appels sans abonnement) : 2 extractions, limitées aux 150 offres les plus
  récentes par métier.
- **Le métier est déduit de l'intitulé par des règles** : les « business analysts » sont volontairement
  exclus des data analysts.
- **La CI ne teste pas la partie IA** (exclue pour le coût).

## Source des données

Données d'offres d'emploi : [The Adzuna API](https://www.adzuna.fr), utilisées dans un cadre personnel
et non commercial, conformément à ses conditions d'utilisation.
