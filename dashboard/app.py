"""
Dashboard FuelWatch France (Streamlit).

Lit directement les tables Gold (Parquet) dans Cloudflare R2 avec DuckDB.

    streamlit run dashboard/app.py

Identifiants R2 :
  - en local : fichier .env à la racine du repo
  - sur Streamlit Community Cloud : "Secrets" de l'application (même noms de variables)
"""

import os

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="FuelWatch France", page_icon="⛽", layout="wide")

FUEL_COLORS = {
    "Gazole": "#4C6EF5",
    "SP95": "#12B886",
    "SP98": "#2B8A3E",
    "E10": "#82C91E",
    "E85": "#F59F00",
    "GPLc": "#AE3EC9",
}


# --------------------------------------------------
# CONNEXION ET CHARGEMENT DES DONNÉES
# --------------------------------------------------

def _setting(name):
    """Lit une variable dans l'environnement, sinon dans st.secrets."""
    value = os.getenv(name)
    if value:
        return value
    try:
        return st.secrets[name]
    except (KeyError, FileNotFoundError):
        return None


@st.cache_resource
def get_connection():
    con = duckdb.connect()
    con.execute("install httpfs; load httpfs;")
    con.execute(
        "create or replace secret r2 (type r2, key_id ?, secret ?, account_id ?)",
        [_setting("R2_ACCESS_KEY_ID"), _setting("R2_SECRET_ACCESS_KEY"), _setting("R2_ACCOUNT_ID")],
    )
    return con


def gold(table):
    return f"read_parquet('r2://{_setting('R2_BUCKET_NAME')}/gold/{table}/data.parquet')"


@st.cache_data(ttl=3600, show_spinner="Chargement des données…")
def load(query):
    return get_connection().execute(query).df()


# --------------------------------------------------
# DONNÉES
# --------------------------------------------------

national = load(f"select * from {gold('agg_prix_national_jour')} order by snapshot_date")
departements = load(f"select * from {gold('agg_prix_departement_jour')} order by snapshot_date")
stations = load(f"select * from {gold('prix_stations_actuels')}")

last_date = national["snapshot_date"].max()
fuels = [f for f in FUEL_COLORS if f in set(national["fuel_type"])]


# --------------------------------------------------
# FILTRES
# --------------------------------------------------

st.sidebar.title("⛽ FuelWatch France")
fuel = st.sidebar.selectbox("Carburant", fuels, index=fuels.index("Gazole") if "Gazole" in fuels else 0)

dept_options = (
    departements[["departement_code", "departement_name"]]
    .drop_duplicates()
    .sort_values("departement_code")
)
dept_labels = ["Toute la France"] + [
    f"{r.departement_code} – {r.departement_name}" for r in dept_options.itertuples()
]
dept_choice = st.sidebar.selectbox("Département", dept_labels)
dept_code = None if dept_choice == "Toute la France" else dept_choice.split(" – ")[0]

st.sidebar.caption(
    f"Données au **{last_date:%d/%m/%Y}**  \n"
    "Source : [prix-carburants.gouv.fr](https://www.prix-carburants.gouv.fr/rubrique/opendata/)  \n"
    "Prix non mis à jour depuis plus de 30 jours exclus."
)


# --------------------------------------------------
# INDICATEURS
# --------------------------------------------------

if dept_code:
    serie = departements[(departements["departement_code"] == dept_code) & (departements["fuel_type"] == fuel)]
    zone = dept_choice.split(" – ")[1]
else:
    serie = national[national["fuel_type"] == fuel]
    zone = "France"

serie = serie.set_index("snapshot_date")["prix_moyen"].sort_index()


def variation(days):
    past = serie[serie.index <= serie.index.max() - pd.Timedelta(days=days)]
    if past.empty:
        return None
    return serie.iloc[-1] - past.iloc[-1]


st.title(f"Prix du {fuel} — {zone}")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Prix moyen (€/L)", f"{serie.iloc[-1]:.3f}")
for col, days, label in ((c2, 7, "sur 7 jours"), (c3, 30, "sur 30 jours")):
    delta = variation(days)
    col.metric(
        f"Évolution {label}",
        f"{delta:+.3f} €" if delta is not None else "—",
        delta=f"{delta / (serie.iloc[-1] - delta):+.1%}" if delta is not None else None,
        delta_color="inverse",
    )
nb = stations[(stations["fuel_type"] == fuel) & ((stations["departement_code"] == dept_code) if dept_code else True)]
c4.metric("Stations", f"{nb['station_id'].nunique():,}".replace(",", " "))


# --------------------------------------------------
# ONGLETS
# --------------------------------------------------

tab_evol, tab_dept, tab_stations = st.tabs(["📈 Évolution", "🗺️ Départements", "📍 Stations"])

with tab_evol:
    if dept_code:
        compare = (
            serie.rename(zone).to_frame()
            .join(national[national["fuel_type"] == fuel].set_index("snapshot_date")["prix_moyen"].rename("France"))
            .reset_index()
            .melt(id_vars="snapshot_date", var_name="zone", value_name="prix_moyen")
        )
        fig = px.line(compare, x="snapshot_date", y="prix_moyen", color="zone",
                      labels={"snapshot_date": "", "prix_moyen": "€/L", "zone": ""})
    else:
        selected = st.multiselect("Carburants", fuels, default=fuels)
        data = national[national["fuel_type"].isin(selected)]
        fig = px.line(data, x="snapshot_date", y="prix_moyen", color="fuel_type",
                      color_discrete_map=FUEL_COLORS,
                      labels={"snapshot_date": "", "prix_moyen": "Prix moyen (€/L)", "fuel_type": ""})
    fig.update_layout(hovermode="x unified", height=450, legend=dict(orientation="h", y=1.08))
    st.plotly_chart(fig, use_container_width=True)

with tab_dept:
    latest = departements[(departements["snapshot_date"] == last_date) & (departements["fuel_type"] == fuel)]
    latest = latest.sort_values("prix_moyen")
    nat = national[(national["snapshot_date"] == last_date) & (national["fuel_type"] == fuel)]["prix_moyen"].iloc[0]

    left, right = st.columns(2)
    for col, title, df in (
        (left, "10 départements les moins chers", latest.head(10)),
        (right, "10 départements les plus chers", latest.tail(10).iloc[::-1]),
    ):
        col.subheader(title)
        fig = px.bar(df, x="prix_moyen", y="departement_name", orientation="h",
                     text="prix_moyen", labels={"prix_moyen": "€/L", "departement_name": ""})
        fig.add_vline(x=nat, line_dash="dot", annotation_text="moyenne France")
        fig.update_traces(texttemplate="%{text:.3f}", marker_color=FUEL_COLORS[fuel])
        fig.update_layout(yaxis=dict(autorange="reversed"), height=420,
                          xaxis=dict(range=[latest["prix_moyen"].min() * 0.97, latest["prix_moyen"].max() * 1.01]))
        col.plotly_chart(fig, use_container_width=True)

    with st.expander("Tous les départements"):
        st.dataframe(
            latest[["departement_code", "departement_name", "region_name", "nb_stations",
                    "prix_moyen", "prix_median", "prix_min", "prix_max"]],
            hide_index=True, use_container_width=True,
        )

with tab_stations:
    df = stations[stations["fuel_type"] == fuel]
    if dept_code:
        df = df[df["departement_code"] == dept_code]

    fig = px.scatter_map(
        df, lat="latitude", lon="longitude", color="price_eur_l",
        color_continuous_scale="RdYlGn_r", range_color=df["price_eur_l"].quantile([0.05, 0.95]).tolist(),
        hover_name="city", hover_data={"address": True, "price_eur_l": ":.3f", "latitude": False, "longitude": False},
        labels={"price_eur_l": "€/L"}, zoom=8 if dept_code else 4.6, height=600, map_style="carto-positron",
        # Centre explicite : la carte est construite dans un onglet caché, Plotly ne peut pas le deviner.
        center={"lat": df["latitude"].mean(), "lon": df["longitude"].mean()},
    )
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Les 20 stations les moins chères")
    st.dataframe(
        df.nsmallest(20, "price_eur_l")[
            ["price_eur_l", "city", "address", "postal_code", "road_type", "has_automate_24_24", "price_updated_at"]
        ],
        hide_index=True, use_container_width=True,
        column_config={
            "price_eur_l": st.column_config.NumberColumn("Prix (€/L)", format="%.3f"),
            "city": "Ville", "address": "Adresse", "postal_code": "CP", "road_type": "Type",
            "has_automate_24_24": st.column_config.CheckboxColumn("Automate 24/24"),
            "price_updated_at": st.column_config.DatetimeColumn("Mis à jour", format="DD/MM HH:mm"),
        },
    )
