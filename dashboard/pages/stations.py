import numpy as np
import pandas as pd
import pydeck as pdk
import requests
import streamlit as st

import data

fuel = st.session_state.get("fuel", "Gazole")
last = data.last_date()
GEO_API = "https://geo.api.gouv.fr/communes"

st.title(f"Trouver une station ({fuel})")
st.caption(
    f"Prix relevés le {last:%d/%m/%Y} (dernière mise à jour des données). Chaque station fixe elle-même "
    "la date de ses changements de prix : la colonne « Prix fixé le » indique quand. "
    "Une station qui n'a pas changé son prix depuis plus d'un mois n'est pas affichée : "
    "elle est souvent fermée ou en rupture."
)


@st.cache_data(ttl=86400, show_spinner=False)
def chercher_communes(texte: str) -> list[dict]:
    """Ville ou code postal -> communes avec leurs coordonnées (API officielle geo.api.gouv.fr)."""
    texte = texte.strip()
    params = {"fields": "nom,centre,codesPostaux,population", "format": "json"}
    if texte.isdigit() and len(texte) == 5:
        params["codePostal"] = texte
    else:
        params.update({"nom": texte, "boost": "population", "limit": 8})
    try:
        r = requests.get(GEO_API, params=params, timeout=5)
        r.raise_for_status()
        return [c for c in r.json() if c.get("centre")]
    except requests.RequestException:
        return []


def distance_km(lat, lon, lats, lons):
    lat, lon, lats, lons = map(np.radians, (lat, lon, lats, lons))
    a = np.sin((lats - lat) / 2) ** 2 + np.cos(lat) * np.cos(lats) * np.sin((lons - lon) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


# --------------------------------------------------
# RECHERCHE
# --------------------------------------------------

c1, c2, c3 = st.columns([3, 1, 1])
texte = c1.text_input("Ville ou code postal", placeholder="ex. Bordeaux, 69003, Rennes")
rayon = c2.selectbox("Rayon", [5, 10, 20, 30], index=1, format_func=lambda r: f"{r} km")
sans_autoroute = c3.toggle("Sans autoroute", value=True)

if not texte:
    st.info("Saisissez une ville ou un code postal pour voir les stations les moins chères autour.")
    st.stop()

communes = chercher_communes(texte)
if not communes:
    st.warning("Aucune commune trouvée. Vérifiez l'orthographe ou essayez un code postal.")
    st.stop()

if len(communes) > 1:
    noms = [f"{c['nom']} ({', '.join(c['codesPostaux'][:2])}{'…' if len(c['codesPostaux']) > 2 else ''})"
            for c in communes]
    commune = communes[st.selectbox("Plusieurs communes correspondent", range(len(communes)),
                                    format_func=lambda i: noms[i])]
else:
    commune = communes[0]

lon0, lat0 = commune["centre"]["coordinates"]

# --------------------------------------------------
# STATIONS DANS LE RAYON
# --------------------------------------------------

df = data.stations()
df = df[df["fuel_type"] == fuel].copy()
if sans_autoroute:
    df = df[df["road_type"] != "autoroute"]
df["distance_km"] = distance_km(lat0, lon0, df["latitude"].to_numpy(), df["longitude"].to_numpy())
df = df[df["distance_km"] <= rayon].sort_values("price_eur_l")

if df.empty:
    st.warning(f"Aucune station vendant du {fuel} à moins de {rayon} km de {commune['nom']}.")
    st.stop()

moins_chere = df.iloc[0]
lien = (f"https://www.google.com/maps/dir/?api=1&destination="
        f"{moins_chere['latitude']:.6f},{moins_chere['longitude']:.6f}")

with st.container(border=True):
    st.markdown(
        f"**Station la moins chère à moins de {rayon} km de {commune['nom']}**  \n"
        f"### {data.eur(moins_chere['price_eur_l'])} / L\n"
        f"{moins_chere['address']}, {moins_chere['postal_code']} {moins_chere['city']} "
        f"· à {str(round(moins_chere['distance_km'], 1)).replace('.', ',')} km  \n"
        f"Prix fixé par la station le {moins_chere['price_updated_at']:%d/%m/%Y à %H:%M} · "
        f"[Itinéraire]({lien})"
    )
    st.caption("Le flux officiel ne donne pas le nom ni l'enseigne des stations, seulement leur adresse.")

m1, m2, m3 = st.columns(3)
m1.metric(f"Stations à moins de {rayon} km", data.nombre(len(df)), border=True)
m2.metric("Prix moyen dans ce rayon", data.eur(df["price_eur_l"].mean()), border=True)
m3.metric(f"Économie sur un plein de {data.PLEIN_LITRES} L",
          data.eur((df["price_eur_l"].mean() - moins_chere["price_eur_l"]) * data.PLEIN_LITRES, 2),
          border=True)
m3.caption("En choisissant la moins chère plutôt qu'une station au prix moyen.")

# --------------------------------------------------
# CARTE (fond OpenStreetMap / Carto)
# --------------------------------------------------

lo, hi = df["price_eur_l"].quantile([0.05, 0.95])
t = ((df["price_eur_l"] - lo) / max(hi - lo, 1e-6)).clip(0, 1)
# vert (pas cher) -> jaune -> rouge (cher)
df["r"] = np.where(t < 0.5, 47 + (255 - 47) * t * 2, 255).astype(int)
df["g"] = np.where(t < 0.5, 158 + (212 - 158) * t * 2, 212 - (212 - 49) * (t - 0.5) * 2).astype(int)
df["b"] = np.where(t < 0.5, 68 - 9 * t * 2, 59 - 10 * (t - 0.5) * 2).astype(int)
df["prix_txt"] = df["price_eur_l"].map(lambda p: f"{p:.3f}".replace(".", ","))
df["dist_txt"] = df["distance_km"].map(lambda d: f"{d:.1f}".replace(".", ","))

zoom = {5: 12, 10: 11, 20: 10, 30: 9.3}[rayon]
layers = [
    pdk.Layer(
        "ScatterplotLayer", df,
        get_position=["longitude", "latitude"], get_fill_color=["r", "g", "b", 230],
        get_line_color=[60, 60, 60], line_width_min_pixels=1, stroked=True,
        get_radius=120, radius_min_pixels=6, radius_max_pixels=14, pickable=True,
    ),
    pdk.Layer(
        "ScatterplotLayer", pd.DataFrame({"lon": [lon0], "lat": [lat0]}),
        get_position=["lon", "lat"], get_fill_color=[30, 30, 30, 40], get_line_color=[30, 30, 30],
        stroked=True, line_width_min_pixels=1, get_radius=rayon * 1000, pickable=False,
    ),
]
st.pydeck_chart(
    pdk.Deck(
        layers=layers,
        initial_view_state=pdk.ViewState(latitude=lat0, longitude=lon0, zoom=zoom),
        map_style="light",
        tooltip={"html": "<b>{prix_txt} €/L</b><br/>{address}<br/>{postal_code} {city}<br/>à {dist_txt} km",
                 "style": {"fontSize": "13px"}},
    ),
    height=480,
)
st.markdown(
    f"""
<div style="display:flex;align-items:center;gap:10px;font-size:0.9em;">
  <span>{data.eur(lo)}</span>
  <div style="width:220px;height:12px;border-radius:6px;
       background:linear-gradient(to right,#2f9e44,#ffd43b,#ff3131);"></div>
  <span>{data.eur(hi)}</span>
  <span style="opacity:0.7;">· Couleur = prix au litre dans ce rayon (vert : moins cher, rouge : plus cher).
  Le cercle gris indique le rayon de recherche. Survoler un point affiche l'adresse.</span>
</div>
""",
    unsafe_allow_html=True,
)

# --------------------------------------------------
# LISTE
# --------------------------------------------------

df["itineraire"] = (
    "https://www.google.com/maps/dir/?api=1&destination="
    + df["latitude"].round(6).astype(str) + "," + df["longitude"].round(6).astype(str)
)
st.markdown(f"**Stations autour de {commune['nom']}, de la moins chère à la plus chère**")
st.dataframe(
    df[["price_eur_l", "distance_km", "address", "postal_code", "city", "has_automate_24_24",
        "price_updated_at", "itineraire"]].head(30),
    hide_index=True, width="stretch",
    column_config={
        "price_eur_l": st.column_config.NumberColumn("€/L", format="%.3f"),
        "distance_km": st.column_config.NumberColumn("Distance", format="%.1f km"),
        "address": "Adresse", "postal_code": "CP", "city": "Ville",
        "has_automate_24_24": st.column_config.CheckboxColumn("24/24"),
        "price_updated_at": st.column_config.DatetimeColumn("Prix fixé le", format="DD/MM/YYYY HH:mm"),
        "itineraire": st.column_config.LinkColumn("Itinéraire", display_text="Ouvrir"),
    },
)
