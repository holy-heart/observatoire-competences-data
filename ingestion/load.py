"""Chargement des fichiers JSONL de data/raw/ dans Snowflake (table RAW.OFFRES_RAW).

Lancement :  uv run python -m ingestion.load

Idempotent : relancer ne crée aucun doublon, car
  - PUT ne renvoie pas un fichier déjà présent dans le stage (OVERWRITE = FALSE) ;
  - COPY INTO se souvient des fichiers déjà chargés et les ignore.
"""

import os
from pathlib import Path

import snowflake.connector
from dotenv import load_dotenv

DOSSIER_RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

CREER_TABLE = """
CREATE TABLE IF NOT EXISTS RAW.OFFRES_RAW (
    DONNEES          VARIANT,        -- l'offre complète, en JSON
    NOM_FICHIER      STRING,         -- fichier d'origine (traçabilité)
    DATE_CHARGEMENT  TIMESTAMP_LTZ   -- quand la ligne est arrivée
)
"""

# Le stage est une "zone de dépôt" interne à Snowflake où l'on pose les fichiers avant de les lire
CREER_STAGE = "CREATE STAGE IF NOT EXISTS RAW.STG_OFFRES FILE_FORMAT = (TYPE = JSON)"

COPIER = """
COPY INTO RAW.OFFRES_RAW (DONNEES, NOM_FICHIER, DATE_CHARGEMENT)
FROM (
    SELECT $1, METADATA$FILENAME, CURRENT_TIMESTAMP()
    FROM @RAW.STG_OFFRES
)
FILE_FORMAT = (TYPE = JSON)
"""


def connexion():
    load_dotenv()
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        authenticator="SNOWFLAKE_JWT",  # connexion par clé RSA, pas de mot de passe
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        enable_server_session_keep_alive_auto_detection=False,  # évite un warning du connecteur
    )


def main():
    fichiers = sorted(DOSSIER_RAW.glob("*.jsonl"))
    if not fichiers:
        raise SystemExit(f"Aucun fichier .jsonl dans {DOSSIER_RAW}")

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(CREER_TABLE)
        cur.execute(CREER_STAGE)

        for fichier in fichiers:
            # PUT envoie le fichier de ton PC vers le stage (compressé en .gz)
            cur.execute(
                f"PUT 'file://{fichier.as_posix()}' @RAW.STG_OFFRES "
                "AUTO_COMPRESS = TRUE OVERWRITE = FALSE"
            )
            statut = cur.fetchone()[6]  # UPLOADED ou SKIPPED
            print(f"PUT  {fichier.name} : {statut}")

        cur.execute(COPIER)
        for ligne in cur.fetchall():
            # (fichier, statut, ...) ou "Copy executed with 0 files processed."
            print("COPY", ligne[0], ":", ligne[1] if len(ligne) > 1 else "")

        cur.execute("SELECT COUNT(*) FROM RAW.OFFRES_RAW")
        print(f"\nLignes dans RAW.OFFRES_RAW : {cur.fetchone()[0]}")


if __name__ == "__main__":
    main()
