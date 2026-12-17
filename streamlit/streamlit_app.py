"""Observatoire des compétences data : tableau de bord (Streamlit in Snowflake).

Lit les tables finales du projet (MARTS et EVALUATION) dans Snowflake.
Toutes les tables sont petites (moins de 1 000 lignes) : on les charge une fois,
puis on filtre en Python.
"""

import altair as alt
import pandas as pd
import streamlit as st

BASE = "OBSERVATOIRE"
METIERS = ["data engineer", "data analyst", "data scientist", "analytics engineer"]

# Coût réel de l'IA mesuré le 15/12/2026 (vue CORTEX_AI_FUNCTIONS_USAGE_HISTORY,
# 30 offres par modèle, ramené à 1 000 offres). Voir docs/decisions.md.
COUT_IA = pd.DataFrame(
    {
        "modèle": ["claude-haiku-4-5", "claude-sonnet-4-6"],
        "crédits pour 1 000 offres": [0.98, 2.96],
        "≈ dollars pour 1 000 offres": [3, 10],
    }
)
MODELE_CHOISI = "claude-haiku-4-5"

st.set_page_config(page_title="Observatoire des compétences data", layout="wide")
# La connexion à Snowflake : dans Streamlit in Snowflake, elle est fournie automatiquement,
# avec les droits du rôle propriétaire de l'application
session = st.connection("snowflake").session()


@st.cache_data(
    ttl=3600
)  # garde le résultat 1 heure : on ne réinterroge pas Snowflake à chaque clic
def lire(requete: str) -> pd.DataFrame:
    df = session.sql(requete).to_pandas()
    df.columns = [c.lower() for c in df.columns]  # Snowflake renvoie les noms en MAJUSCULES
    return df


offres = lire(f"select * from {BASE}.MARTS.FCT_OFFRES")
competences = lire(
    f"""
    select oc.offre_id, oc.competence, oc.source, c.famille, f.metier
    from {BASE}.MARTS.FCT_OFFRES_COMPETENCES oc
    join {BASE}.MARTS.DIM_COMPETENCES c on c.competence = oc.competence
    join {BASE}.MARTS.FCT_OFFRES f on f.offre_id = oc.offre_id
    """
)
marche = lire(f"select * from {BASE}.MARTS.AGG_MARCHE")
evaluation = lire(f"select * from {BASE}.EVALUATION.EVAL_IA")

# --- En-tête --------------------------------------------------------------------------
st.title("Observatoire des compétences data")
debut = pd.to_datetime(offres["date_creation"]).min()
fin = pd.to_datetime(offres["date_creation"]).max()
st.caption(
    f"{len(offres)} offres d'emploi data publiées en France, "
    f"du {debut:%d/%m/%Y} au {fin:%d/%m/%Y}. Client fictif : TalentData."
)

page_marche, page_competences, page_ia = st.tabs(["Marché", "Compétences", "Qualité de l'IA"])

# --- Page 1 : le marché -------------------------------------------------------------
with page_marche:
    st.subheader("Combien d'offres, pour quels métiers ?")
    par_metier = offres.groupby("metier").size().reset_index(name="nb_offres")
    st.altair_chart(
        alt.Chart(par_metier)
        .mark_bar()
        .encode(
            x=alt.X("nb_offres:Q", title="Nombre d'offres"),
            y=alt.Y("metier:N", sort="-x", title=None),
            tooltip=["metier", "nb_offres"],
        ),
    )

    metier = st.selectbox("Métier", METIERS, key="metier_marche")
    du_metier = offres[offres["metier"] == metier]

    col1, col2, col3 = st.columns(3)
    col1.metric("Offres", len(du_metier))
    col2.metric("Ouvertes aux juniors", f"{(du_metier['niveau'] == 'junior').mean():.0%}")
    col3.metric(
        "Avec télétravail",
        f"{du_metier['teletravail'].isin(['partiel', 'total']).mean():.0%}",
    )

    # Salaire : uniquement les salaires AFFICHÉS (pas ceux estimés par Adzuna), annuels
    avec_salaire = du_metier[
        (~du_metier["salaire_estime_adzuna"].astype(bool))
        & (du_metier["salaire_min"] >= 15000)
        & du_metier["salaire_max"].notna()
    ]
    if len(avec_salaire) > 0:
        milieu = (avec_salaire["salaire_min"] + avec_salaire["salaire_max"]) / 2
        st.metric(
            "Salaire annuel brut médian",
            f"{milieu.median():,.0f} €".replace(",", " "),
            help="Milieu de la fourchette affichée dans l'offre.",
        )
        st.caption(
            f"Calculé sur {len(avec_salaire)} offres sur {len(du_metier)} : "
            "les autres n'affichent pas de salaire."
        )
    else:
        st.info("Aucune offre de ce métier n'affiche de salaire annuel.")

    st.subheader(f"Où recrute-t-on des {metier}s ?")
    par_region = du_metier.groupby("region").size().reset_index(name="nb_offres")
    st.altair_chart(
        alt.Chart(par_region.nlargest(10, "nb_offres"))
        .mark_bar()
        .encode(
            x=alt.X("nb_offres:Q", title="Nombre d'offres"),
            y=alt.Y("region:N", sort="-x", title=None),
            tooltip=["region", "nb_offres"],
        ),
    )

    with st.expander("Détail par région et niveau (table AGG_MARCHE)"):
        st.dataframe(
            marche[marche["metier"] == metier].sort_values("nb_offres", ascending=False),
            hide_index=True,
        )

# --- Page 2 : les compétences -------------------------------------------------------
with page_competences:
    metier_c = st.selectbox("Métier", METIERS, key="metier_competences")
    nb_offres_metier = (offres["metier"] == metier_c).sum()
    du_metier_c = competences[competences["metier"] == metier_c]

    top = (
        du_metier_c.groupby(["competence", "famille"])["offre_id"]
        .nunique()
        .reset_index(name="nb_offres")
        .nlargest(15, "nb_offres")
    )
    top["part_des_offres"] = top["nb_offres"] / nb_offres_metier

    st.subheader(f"Les 15 compétences les plus demandées : {metier_c}")
    st.altair_chart(
        alt.Chart(top)
        .mark_bar()
        .encode(
            x=alt.X("part_des_offres:Q", title="Part des offres", axis=alt.Axis(format="%")),
            y=alt.Y("competence:N", sort="-x", title=None),
            color=alt.Color("famille:N", title="Famille"),
            tooltip=[
                "competence",
                "famille",
                "nb_offres",
                alt.Tooltip("part_des_offres:Q", format=".0%"),
            ],
        ),
    )
    st.caption(
        f"Sur {nb_offres_metier} offres. Compétences trouvées dans l'intitulé et un extrait "
        "de 500 caractères (limite d'Adzuna) : elles sont donc sous-estimées."
    )

    st.subheader("Qui a trouvé ces compétences ?")
    par_source = du_metier_c.groupby("source").size().reset_index(name="nb")
    st.dataframe(par_source, hide_index=True)
    st.caption(
        "dictionnaire = mots-clés seuls, ia = IA seule, les_deux = les deux méthodes d'accord."
    )

# --- Page 3 : la qualité de l'IA ------------------------------------------------------
with page_ia:
    st.subheader("L'IA a-t-elle raison ?")
    st.write(
        "30 offres tirées au hasard ont été annotées à la main, à partir du même extrait "
        "que l'IA. Chaque méthode est comparée à ces annotations."
    )
    st.dataframe(
        evaluation,
        hide_index=True,
        column_config={
            "precision_competences": st.column_config.NumberColumn("précision", format="%.2f"),
            "rappel_competences": st.column_config.NumberColumn("rappel", format="%.2f"),
            "f1_competences": st.column_config.NumberColumn("F1", format="%.2f"),
            "taux_niveau": st.column_config.NumberColumn("niveau juste", format="%.2f"),
            "taux_teletravail": st.column_config.NumberColumn("télétravail juste", format="%.2f"),
        },
    )
    st.markdown(
        "- **Précision** : quand la méthode trouve une compétence, a-t-elle raison ?\n"
        "- **Rappel** : parmi les compétences à trouver, combien en trouve-t-elle ?\n"
        "- **F1** : les deux à la fois."
    )

    st.subheader("Combien ça coûte ?")
    st.dataframe(COUT_IA, hide_index=True)
    st.success(
        f"Modèle retenu : **{MODELE_CHOISI}**, aussi bon sur l'essentiel et 3 fois moins cher."
    )
    st.caption(
        "Limites : 30 offres seulement ; la consigne d'annotation ne tranchait pas entre "
        "compétence et domaine (« machine learning »), ce qui pénalise le modèle le plus "
        "exhaustif."
    )

# --- Source (obligatoire) -------------------------------------------------------------
st.divider()
st.markdown("Données : [The Adzuna API](https://www.adzuna.fr), offres d'emploi en France.")
