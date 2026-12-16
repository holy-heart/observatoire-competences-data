# Image Airflow personnalisée pour l'Observatoire
FROM apache/airflow:3.4.1

# 1. Bibliothèques des scripts d'ingestion (extraction Adzuna, chargement Snowflake),
#    installées avec Airflow, en fixant sa version pour qu'aucune mise à jour ne le casse.
COPY requirements.txt /requirements.txt
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /requirements.txt

# 2. dbt dans un environnement virtuel SÉPARÉ : ses dépendances ne peuvent pas entrer en
#    conflit avec celles d'Airflow. Le DAG l'appelle par son chemin complet.
RUN python -m venv /opt/airflow/dbt_venv \
 && /opt/airflow/dbt_venv/bin/pip install --no-cache-dir "dbt-core~=1.12.0" "dbt-snowflake~=1.12.0"
