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

st.set_page_config(page_title="FuelWatch France", layout="wide")
data.check_config()

pages = st.navigation([
    st.Page("pages/vue_ensemble.py", title="Vue d'ensemble", default=True),
    st.Page("pages/evolution.py", title="Évolution d'un carburant"),
    st.Page("pages/analyses.py", title="Analyses"),
    st.Page("pages/stations.py", title="Trouver une station"),
])

with st.sidebar:
    st.selectbox("Carburant", data.FUELS, key="fuel")
    st.caption(
        f"Données mises à jour chaque jour.  \n"
        f"Dernière mise à jour : **{data.last_date():%d/%m/%Y}**  \n"
        f"Historique depuis le {data.first_date():%d/%m/%Y}.  \n\n"
        "Source officielle : [prix-carburants.gouv.fr](https://www.prix-carburants.gouv.fr/rubrique/opendata/), "
        "où chaque station déclare ses prix.  \n\n"
        "Une station qui n'a pas changé son prix depuis plus d'un mois est ignorée : "
        "elle est souvent fermée ou en rupture.  \n\n"
        "[Code source](https://github.com/nafyssat/fuelwatch-france)"
    )

pages.run()
