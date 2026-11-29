import streamlit as st

import charts
import data

fuel = st.session_state.get("fuel", "Gazole")
st.title(f"📍 Trouver une station pas chère ({fuel})")

st_df = data.stations()
st_df = st_df[st_df["fuel_type"] == fuel]

options = st_df[["departement_code", "departement_name"]].drop_duplicates().sort_values("departement_code")
labels = [f"{r.departement_code} – {r.departement_name}" for r in options.itertuples()]
c1, c2, c3 = st.columns([2, 1, 1])
choix = c1.selectbox("Département", labels, index=labels.index("75 – Paris") if "75 – Paris" in labels else 0)
sans_autoroute = c2.toggle("Exclure les autoroutes", value=True)
auto_24 = c3.toggle("Automate 24/24 uniquement", value=False)

code = choix.split(" – ")[0]
df = st_df[st_df["departement_code"] == code]
if sans_autoroute:
    df = df[df["road_type"] != "autoroute"]
if auto_24:
    df = df[df["has_automate_24_24"]]

if df.empty:
    st.warning("Aucune station ne correspond à ces critères.")
    st.stop()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Stations", data.nombre(len(df)), border=True)
m2.metric("Moins chère", data.eur(df["price_eur_l"].min()), border=True)
m3.metric("Moyenne", data.eur(df["price_eur_l"].mean()), border=True)
m4.metric(f"Économie max. sur {data.PLEIN_LITRES} L",
          data.eur((df["price_eur_l"].max() - df["price_eur_l"].min()) * data.PLEIN_LITRES, 2), border=True)

left, right = st.columns([3, 2], gap="large")
with left:
    charts.stations_map(df, dept_code=code, key=f"stations_map_{code}")
with right:
    st.markdown("**Les 15 stations les moins chères**")
    st.dataframe(
        df.nsmallest(15, "price_eur_l")[["price_eur_l", "city", "address", "has_automate_24_24", "price_updated_at"]],
        hide_index=True, width="stretch", height=560,
        column_config={
            "price_eur_l": st.column_config.NumberColumn("€/L", format="%.3f"),
            "city": "Ville", "address": "Adresse",
            "has_automate_24_24": st.column_config.CheckboxColumn("24/24"),
            "price_updated_at": st.column_config.DatetimeColumn("Mis à jour", format="DD/MM HH:mm"),
        },
    )
