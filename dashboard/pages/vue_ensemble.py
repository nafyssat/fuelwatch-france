import pandas as pd
import streamlit as st

import charts
import data

fuel = st.session_state.get("fuel", "Gazole")
nat = data.national()
dep = data.departements()
last = data.last_date()

st.title("⛽ Prix des carburants en France")
st.caption(
    f"Suivi quotidien de {data.nombre(data.stations()['station_id'].nunique())} stations-service · "
    f"historique depuis le {nat['snapshot_date'].min():%d/%m/%Y}"
)

# --------------------------------------------------
# PRIX DU JOUR, PAR CARBURANT
# --------------------------------------------------

cols = st.columns(len(data.FUELS))
for col, f in zip(cols, data.FUELS):
    serie = nat[nat["fuel_type"] == f].set_index("snapshot_date")["prix_moyen"]
    if serie.empty:
        continue
    past = serie[serie.index <= serie.index.max() - pd.Timedelta(days=7)]
    delta = serie.iloc[-1] - past.iloc[-1] if not past.empty else None
    col.metric(
        f,
        data.eur(serie.iloc[-1]),
        delta=data.cents(delta) + " sur 7 j" if delta is not None else None,
        delta_color="inverse",
        chart_data=serie.tail(60).tolist(),
        chart_type="area",
        border=True,
    )

# --------------------------------------------------
# CARTE + CHIFFRES CLÉS DU CARBURANT CHOISI
# --------------------------------------------------

today = dep[(dep["snapshot_date"] == last) & (dep["fuel_type"] == fuel)].copy()
nat_today = nat[(nat["snapshot_date"] == last) & (nat["fuel_type"] == fuel)].iloc[0]

left, right = st.columns([3, 2], gap="large")

with left:
    charts.france_map(today, "prix_moyen", "departement_name",
                      f"{fuel} : prix moyen par département", key="map_dep")

with right:
    st.subheader(f"{fuel} — ce qu'il faut retenir")
    cheap = today.nsmallest(1, "prix_moyen").iloc[0]
    exp = today.nlargest(1, "prix_moyen").iloc[0]
    gap = exp["prix_moyen"] - cheap["prix_moyen"]
    today["ecart_interne"] = today["prix_max"] - today["prix_min"]
    spread = today.nlargest(1, "ecart_interne").iloc[0]

    st.markdown(
        f"""
- **Moyenne nationale : {data.eur(nat_today['prix_moyen'])}** le litre
  ({data.nombre(nat_today['nb_stations'])} stations).
- **Département le moins cher : {cheap['departement_name']}** ({data.eur(cheap['prix_moyen'])}).
- **Le plus cher : {exp['departement_name']}** ({data.eur(exp['prix_moyen'])}),
  soit **{data.eur(gap * data.PLEIN_LITRES, 2)} de plus** sur un plein de {data.PLEIN_LITRES} L.
- **Comparer les stations rapporte** : dans le département **{spread['departement_name']}**,
  l'écart entre la station la moins chère et la plus chère atteint
  **{data.eur(spread['ecart_interne'], 3)}/L**, soit **{data.eur(spread['ecart_interne'] * data.PLEIN_LITRES, 2)}**
  sur un plein.
"""
    )

    st.markdown("**Départements les moins chers**")
    st.dataframe(
        today.nsmallest(5, "prix_moyen")[["departement_name", "prix_moyen", "nb_stations"]],
        hide_index=True, width="stretch",
        column_config={
            "departement_name": "Département",
            "prix_moyen": st.column_config.NumberColumn("Prix moyen (€/L)", format="%.3f"),
            "nb_stations": "Stations",
        },
    )

# --------------------------------------------------
# TOUS LES CARBURANTS DEPUIS JANVIER
# --------------------------------------------------

st.subheader("Évolution depuis le début de l'année")
charts.time_lines(nat, "snapshot_date", "prix_moyen", "fuel_type",
                  colors=data.FUEL_COLORS, key="lines_all")
