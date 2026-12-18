"""DAG quotidien de l'Observatoire des compétences data.

Chaque jour à 5 h (heure de Paris) : extraire les offres Adzuna -> les charger dans
Snowflake -> lancer dbt build (staging, snapshot, IA incrémentale, marts, tests).
"""

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PROJET = "/opt/airflow/projet"  # le code du projet, monté depuis le PC (voir docker-compose.yaml)
DBT = "/opt/airflow/dbt_venv/bin/dbt"  # dbt, installé dans son propre environnement virtuel

with DAG(
    dag_id="observatoire_quotidien",
    description="Adzuna -> Snowflake -> dbt build",
    schedule="0 14 * * *",  # tous les jours à 14 h 00
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Paris"),
    catchup=False,  # ne pas rattraper les jours passés depuis start_date
    default_args={
        "retries": 2,  # 2 nouvelles tentatives en cas d'échec...
        "retry_delay": pendulum.duration(minutes=5),  # ...espacées de 5 minutes
    },
    tags=["observatoire"],
) as dag:
    extraire = BashOperator(
        task_id="extraire",
        bash_command=f"cd {PROJET} && python -m ingestion.extract",
        # Exception : AUCUNE nouvelle tentative ici. Le quota Adzuna est limité, et une
        # extraction relancée referait tous ses appels. Mieux vaut échouer et regarder.
        retries=0,
    )

    charger = BashOperator(
        task_id="charger",
        bash_command=f"cd {PROJET} && python -m ingestion.load",
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"cd {PROJET}/dbt && {DBT} build --profiles-dir .",
    )

    # L'ordre : chaque tâche attend que la précédente ait réussi
    extraire >> charger >> dbt_build
