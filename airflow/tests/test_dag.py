"""Vérifie que le DAG s'importe sans erreur et qu'il a la bonne forme."""

import importlib.util
from pathlib import Path

FICHIER_DAG = Path(__file__).resolve().parent.parent / "dags" / "observatoire_quotidien.py"


def charger_dag():
    spec = importlib.util.spec_from_file_location("observatoire_quotidien", FICHIER_DAG)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # lève une erreur si le fichier ne s'importe pas
    return module.dag


def test_le_dag_s_importe():
    dag = charger_dag()
    assert dag.dag_id == "observatoire_quotidien"


def test_les_trois_taches_dans_l_ordre():
    dag = charger_dag()
    assert set(dag.task_ids) == {"extraire", "charger", "dbt_build"}
    assert dag.get_task("extraire").downstream_task_ids == {"charger"}
    assert dag.get_task("charger").downstream_task_ids == {"dbt_build"}


def test_planification():
    dag = charger_dag()
    assert dag.catchup is False
    assert dag.get_task("charger").retries == 2
    assert dag.get_task("extraire").retries == 0  # protège le quota Adzuna
