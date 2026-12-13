"""Extraction des offres data publiées en France via l'API Adzuna.

Lancement :  uv run python -m ingestion.extract
Résultat   :  data/raw/offres_AAAAMMJJ_HHMMSS.jsonl (une offre par ligne)
"""

import json
import os
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

URL = "https://api.adzuna.com/v1/api/jobs/fr/search/{page}"
MOTS_CLES = ["data engineer", "data analyst", "data scientist", "analytics engineer"]
OFFRES_PAR_PAGE = 50  # maximum autorisé par Adzuna
DOSSIER_RAW = Path(__file__).resolve().parent.parent / "data" / "raw"


class BudgetEpuise(Exception):
    """Le nombre maximum d'appels autorisés est atteint."""


class ClientAdzuna:
    """Appelle l'API en comptant chaque appel, sans jamais dépasser le budget."""

    def __init__(self, app_id, app_key, max_appels, pause=2.5, max_tentatives=3):
        self.app_id = app_id
        self.app_key = app_key
        self.max_appels = max_appels
        self.pause = pause  # secondes entre deux appels, pour rester poli avec l'API
        self.max_tentatives = max_tentatives
        self.nb_appels = 0

    def chercher(self, mot_cle, page):
        params = {
            "app_id": self.app_id,
            "app_key": self.app_key,
            "results_per_page": OFFRES_PAR_PAGE,
            "title_only": mot_cle,  # cherche uniquement dans l'intitulé
            "max_days_old": 30,  # offres des 30 derniers jours
            "sort_by": "date",  # les plus récentes d'abord
        }
        for tentative in range(1, self.max_tentatives + 1):
            if self.nb_appels >= self.max_appels:
                raise BudgetEpuise(f"budget de {self.max_appels} appels atteint")
            self.nb_appels += 1
            reponse = requests.get(URL.format(page=page), params=params, timeout=30)

            # 429 = trop d'appels trop vite ; 5xx = panne côté Adzuna -> on attend et on réessaie
            if reponse.status_code == 429 or reponse.status_code >= 500:
                attente = self.pause * 2**tentative
                print(f"  erreur {reponse.status_code}, nouvel essai dans {attente:.0f} s")
                time.sleep(attente)
                continue

            reponse.raise_for_status()  # toute autre erreur (401 clé fausse...) arrête le script
            time.sleep(self.pause)
            return reponse.json()["results"]

        raise RuntimeError(f"Adzuna ne répond pas ({mot_cle}, page {page})")


def nettoyer(offre, mot_cle, date_extraction):
    """Ne garde que les champs utiles d'une offre brute."""
    lieu = offre.get("location") or {}
    hierarchie = lieu.get("area") or []  # ex. ["France", "Île-de-France", "Paris", "Paris 11e"]
    return {
        "id": str(offre["id"]),
        "intitule": offre.get("title"),
        "description_extrait": offre.get("description"),
        "date_creation": offre.get("created"),
        "entreprise": (offre.get("company") or {}).get("display_name"),
        "lieu": lieu.get("display_name"),
        "lieu_hierarchie": hierarchie,
        "region": hierarchie[1] if len(hierarchie) > 1 else None,
        "departement": hierarchie[2] if len(hierarchie) > 2 else None,
        "ville": hierarchie[3] if len(hierarchie) > 3 else None,
        "salaire_min": offre.get("salary_min"),
        "salaire_max": offre.get("salary_max"),
        "salaire_estime_adzuna": str(offre.get("salary_is_predicted")) == "1",
        "type_contrat": offre.get("contract_type"),
        "temps_travail": offre.get("contract_time"),
        "categorie": (offre.get("category") or {}).get("label"),
        "lien": offre.get("redirect_url"),
        "mot_cle_recherche": mot_cle,
        "date_extraction": date_extraction,
    }


def extraire(client, mots_cles=MOTS_CLES):
    """Récupère les offres de chaque métier. Renvoie un dict {id: offre} (donc sans doublon)."""
    date_extraction = datetime.now(UTC).isoformat(timespec="seconds")
    pages_par_mot_cle = max(1, client.max_appels // len(mots_cles))  # budget partagé équitablement
    offres = {}
    try:
        for mot_cle in mots_cles:
            for page in range(1, pages_par_mot_cle + 1):
                resultats = client.chercher(mot_cle, page)
                for brute in resultats:
                    # setdefault : si l'offre est déjà là (trouvée par un autre mot-clé), on ne l'écrase pas
                    offres.setdefault(str(brute["id"]), nettoyer(brute, mot_cle, date_extraction))
                print(f"{mot_cle} - page {page} : {len(resultats)} offres")
                if len(resultats) < OFFRES_PAR_PAGE:
                    break  # page incomplète = plus rien après
    except BudgetEpuise as e:
        print(f"Arrêt propre : {e}. On garde ce qui a été récupéré.")
    return offres


def ecrire_jsonl(offres, dossier=DOSSIER_RAW):
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"offres_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    with chemin.open("w", encoding="utf-8") as f:
        for offre in offres.values():
            f.write(json.dumps(offre, ensure_ascii=False) + "\n")
    return chemin


def main():
    load_dotenv()  # lit le fichier .env
    client = ClientAdzuna(
        app_id=os.environ["ADZUNA_APP_ID"],
        app_key=os.environ["ADZUNA_APP_KEY"],
        max_appels=int(os.getenv("ADZUNA_MAX_APPELS", "12")),
    )
    offres = extraire(client)
    chemin = ecrire_jsonl(offres)

    print(f"\nFichier écrit : {chemin}")
    print(f"Appels API utilisés : {client.nb_appels}")
    print(f"Offres uniques : {len(offres)}")
    for mot_cle, n in Counter(o["mot_cle_recherche"] for o in offres.values()).most_common():
        print(f"  {mot_cle:<20} {n}")


if __name__ == "__main__":
    main()
