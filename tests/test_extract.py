"""Tests de l'extraction : l'API Adzuna est simulée, aucun vrai appel n'est fait."""

import json

import pytest
import requests
import responses

from ingestion.extract import URL, ClientAdzuna, ecrire_jsonl, extraire, nettoyer


def fausse_offre(id_, titre="Data Engineer H/F", predit="0"):
    return {
        "id": id_,
        "title": titre,
        "description": "Python, SQL, Airflow...",
        "created": "2026-12-01T10:00:00Z",
        "company": {"display_name": "ACME"},
        "location": {
            "display_name": "Paris",
            "area": ["France", "Île-de-France", "Paris", "Paris 11e"],
        },
        "salary_min": 45000,
        "salary_max": 55000,
        "salary_is_predicted": predit,
        "contract_type": "permanent",
        "category": {"label": "Emplois Informatique"},
        "redirect_url": "https://www.adzuna.fr/...",
    }


def client_test(max_appels=12):
    return ClientAdzuna("id", "key", max_appels=max_appels, pause=0)


def test_nettoyer_garde_les_bons_champs():
    offre = nettoyer(fausse_offre(1, predit="1"), "data engineer", "2026-12-13")
    assert offre["id"] == "1"
    assert offre["region"] == "Île-de-France"
    assert offre["departement"] == "Paris"
    assert offre["salaire_estime_adzuna"] is True
    assert offre["mot_cle_recherche"] == "data engineer"


@responses.activate
def test_dedoublonne_et_respecte_le_budget():
    # Chaque appel renvoie les 2 mêmes offres : on doit en garder 2, pas plus
    responses.get(URL.format(page=1), json={"results": [fausse_offre(1), fausse_offre(2)]})
    client = client_test(max_appels=4)
    offres = extraire(client, ["data engineer", "data analyst"])
    assert len(offres) == 2
    assert client.nb_appels == 2  # 1 page par mot-clé (page incomplète -> arrêt)


@responses.activate
def test_s_arrete_proprement_quand_le_budget_est_epuise():
    pleine = {"results": [fausse_offre(i) for i in range(50)]}
    for page in range(1, 4):
        responses.get(URL.format(page=page), json=pleine)
    client = client_test(max_appels=2)
    offres = extraire(client, ["data engineer"])  # voudrait 2 pages, budget 2 : OK
    assert client.nb_appels == 2
    assert len(offres) == 50


@responses.activate
def test_reessaie_apres_une_erreur_429():
    responses.get(URL.format(page=1), status=429)
    responses.get(URL.format(page=1), json={"results": [fausse_offre(1)]})
    client = client_test()
    assert len(client.chercher("data engineer", 1)) == 1
    assert client.nb_appels == 2  # l'appel en erreur compte aussi


@responses.activate
def test_cle_invalide_arrete_le_script():
    responses.get(URL.format(page=1), status=401)
    with pytest.raises(requests.HTTPError):
        client_test().chercher("data engineer", 1)


def test_ecrit_un_jsonl(tmp_path):
    offres = {"1": nettoyer(fausse_offre(1), "data engineer", "2026-12-13")}
    chemin = ecrire_jsonl(offres, tmp_path)
    lignes = chemin.read_text(encoding="utf-8").splitlines()
    assert len(lignes) == 1
    assert json.loads(lignes[0])["intitule"] == "Data Engineer H/F"
