"""Accès aux données Gold (Parquet dans Cloudflare R2) via DuckDB."""

import json
import os
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

ASSETS = Path(__file__).parent / "assets"
REQUIRED_SETTINGS = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME")

FUEL_COLORS = {
    "Gazole": "#4C6EF5",
    "E10": "#82C91E",
    "SP95": "#12B886",
    "SP98": "#2B8A3E",
    "E85": "#F59F00",
    "GPLc": "#AE3EC9",
}
FUELS = list(FUEL_COLORS)
JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
PLEIN_LITRES = 50


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

def setting(name):
    """Lit une variable dans l'environnement (.env en local), sinon dans st.secrets (Cloud)."""
    value = os.getenv(name)
    if value:
        return value
    try:
        return st.secrets[name]
    except (KeyError, FileNotFoundError):
        return None


def check_config():
    missing = [name for name in REQUIRED_SETTINGS if not setting(name)]
    if missing:
        st.error(
            "Configuration R2 incomplète. Variables manquantes : "
            + ", ".join(f"`{name}`" for name in missing)
            + "\n\nEn local : fichier `.env`. Sur Streamlit Cloud : *Manage app → Settings → Secrets*."
        )
        st.stop()


@st.cache_resource
def _connect(account_id, key_id, secret):
    # Les identifiants sont des arguments : si les secrets changent,
    # Streamlit crée une nouvelle connexion au lieu de réutiliser l'ancienne.
    con = duckdb.connect()
    con.execute("install httpfs; load httpfs;")
    con.execute(
        "create or replace secret r2 (type r2, key_id ?, secret ?, account_id ?)",
        [key_id, secret, account_id],
    )
    return con


def _connection():
    return _connect(setting("R2_ACCOUNT_ID"), setting("R2_ACCESS_KEY_ID"), setting("R2_SECRET_ACCESS_KEY"))


# --------------------------------------------------
# CHARGEMENT
# --------------------------------------------------

@st.cache_data(ttl=3600, show_spinner="Chargement des données…")
def load(table: str) -> pd.DataFrame:
    path = f"r2://{setting('R2_BUCKET_NAME')}/gold/{table}/data.parquet"
    return _connection().execute(f"select * from read_parquet('{path}')").df()


def national() -> pd.DataFrame:
    return load("agg_prix_national_jour").sort_values("snapshot_date")


def departements() -> pd.DataFrame:
    return load("agg_prix_departement_jour").sort_values("snapshot_date")


def stations() -> pd.DataFrame:
    return load("prix_stations_actuels")


def concurrence() -> pd.DataFrame:
    return load("analyse_concurrence_stations")


def changements() -> pd.DataFrame:
    return load("analyse_changements_prix")


def type_route() -> pd.DataFrame:
    return load("agg_prix_type_route_jour").sort_values("snapshot_date")


@st.cache_data
def france_geojson() -> dict:
    return json.loads((ASSETS / "departements.geojson").read_text(encoding="utf-8"))


# --------------------------------------------------
# FORMATAGE
# --------------------------------------------------

def eur(value, decimals=3):
    """2.0601 -> '2,060 €'"""
    return f"{value:.{decimals}f} €".replace(".", ",")


def nombre(value):
    """9452 -> '9 452'"""
    return f"{int(value):,}".replace(",", " ")


def pct(value):
    """0.123 -> '12,3 %'"""
    return f"{value * 100:.1f} %".replace(".", ",")


def cents(value):
    """0.0482 -> '+4,8 cts'"""
    return f"{value * 100:+.1f} cts".replace(".", ",")


def last_date():
    return national()["snapshot_date"].max()
