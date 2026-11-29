"""
Dashboard FuelWatch France (Streamlit + ECharts).

Lit directement les tables Gold (Parquet) dans Cloudflare R2 avec DuckDB.

    streamlit run dashboard/app.py

Identifiants R2 :
  - en local : fichier .env à la racine du repo
  - sur Streamlit Community Cloud : "Secrets" de l'application (mêmes noms de variables)
"""

import streamlit as st

import data

st.set_page_config(page_title="FuelWatch France", page_icon="⛽", layout="wide")
data.check_config()

pages = st.navigation([
    st.Page("pages/vue_ensemble.py", title="Vue d'ensemble", icon="🏠", default=True),
    st.Page("pages/evolution.py", title="Évolution des prix", icon="📈"),
    st.Page("pages/analyses.py", title="Analyses", icon="🔍"),
    st.Page("pages/stations.py", title="Trouver une station", icon="📍"),
])

with st.sidebar:
    st.selectbox("Carburant", data.FUELS, key="fuel")
    st.caption(
        f"Données au **{data.last_date():%d/%m/%Y}**  \n"
        "Source : [prix-carburants.gouv.fr](https://www.prix-carburants.gouv.fr/rubrique/opendata/)  \n"
        "Mise à jour automatique chaque jour.  \n"
        "Prix non mis à jour depuis plus de 30 jours exclus."
    )
    st.caption("[Code source sur GitHub](https://github.com/nafyssat/fuelwatch-france)")

pages.run()
