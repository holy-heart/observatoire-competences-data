-- =====================================================================
-- Mise en place Snowflake : à lancer UNE fois dans Snowsight (ACCOUNTADMIN)
-- Remplacer <CLE_PUBLIQUE> par le contenu de rsa_key.pub (sans les lignes -----)
-- =====================================================================
USE ROLE ACCOUNTADMIN;

-- 1. Entrepôt de calcul : le plus petit, en veille après 60 s d'inactivité
CREATE WAREHOUSE IF NOT EXISTS WH_OBSERVATOIRE
  WAREHOUSE_SIZE = 'XSMALL'
  AUTO_SUSPEND = 60
  AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE;

-- 2. Garde-fou budgétaire : alerte à 80 %, arrêt à 100 % (10 crédits / mois)
--    NB : ne couvre que l'entrepôt, pas les appels IA Cortex (facturés à part)
CREATE OR REPLACE RESOURCE MONITOR RM_OBSERVATOIRE
  WITH CREDIT_QUOTA = 10
  FREQUENCY = MONTHLY
  START_TIMESTAMP = IMMEDIATELY
  TRIGGERS
    ON 80 PERCENT DO NOTIFY
    ON 100 PERCENT DO SUSPEND
    ON 110 PERCENT DO SUSPEND_IMMEDIATE;

ALTER WAREHOUSE WH_OBSERVATOIRE SET RESOURCE_MONITOR = RM_OBSERVATOIRE;

-- 3. Rôle du pipeline (utilisé par le script de chargement, dbt, Airflow et la CI)
CREATE ROLE IF NOT EXISTS ROLE_PIPELINE;
GRANT ROLE ROLE_PIPELINE TO ROLE SYSADMIN;  -- pour que toi (admin) voies ses objets
GRANT USAGE ON WAREHOUSE WH_OBSERVATOIRE TO ROLE ROLE_PIPELINE;
GRANT DATABASE ROLE SNOWFLAKE.CORTEX_USER TO ROLE ROLE_PIPELINE;  -- droit d'utiliser l'IA

-- 4. Base de données, possédée par le rôle du pipeline
--    -> il peut y créer des schémas (dbt et la CI en ont besoin)
CREATE DATABASE IF NOT EXISTS OBSERVATOIRE;
GRANT OWNERSHIP ON DATABASE OBSERVATOIRE TO ROLE ROLE_PIPELINE COPY CURRENT GRANTS;

USE ROLE ROLE_PIPELINE;
CREATE SCHEMA IF NOT EXISTS OBSERVATOIRE.RAW;
CREATE SCHEMA IF NOT EXISTS OBSERVATOIRE.MARTS;
USE ROLE ACCOUNTADMIN;

-- 5. Utilisateur de service : pas de mot de passe, connexion par clé RSA uniquement
CREATE USER IF NOT EXISTS SVC_OBSERVATOIRE
  TYPE = SERVICE
  DEFAULT_ROLE = ROLE_PIPELINE
  DEFAULT_WAREHOUSE = WH_OBSERVATOIRE
  DEFAULT_NAMESPACE = OBSERVATOIRE.RAW
  RSA_PUBLIC_KEY = '<CLE_PUBLIQUE>';

GRANT ROLE ROLE_PIPELINE TO USER SVC_OBSERVATOIRE;

-- 6. Vérifications
SHOW SCHEMAS IN DATABASE OBSERVATOIRE;
DESC USER SVC_OBSERVATOIRE;  -- RSA_PUBLIC_KEY_FP doit être rempli
SELECT CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME() AS identifiant_compte;
