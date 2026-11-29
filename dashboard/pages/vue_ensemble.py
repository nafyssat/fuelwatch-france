import pandas as pd
import streamlit as st

import charts
import data

fuel = st.session_state.get("fuel", "Gazole")
nat = data.national()
dep = data.departements()
last = data.last_date()

st.title("Prix des carburants en France")
st.markdown(
    f"Prix relevés **chaque jour** dans {data.nombre(data.stations()['station_id'].nunique())} "
    f"stations-service. **Dernière mise à jour : {last:%d/%m/%Y}.**"
)

# --------------------------------------------------
# PRIX DU JOUR, PAR CARBURANT
# --------------------------------------------------

st.subheader(f"Prix moyen national au {last:%d/%m/%Y}")
st.caption("Variation sur les 7 derniers jours. La courbe montre l'évolution du prix moyen sur les 60 derniers jours.")

cols = st.columns(3) + st.columns(3)  # 2 lignes de 3 : les prix ne sont jamais tronqués
for col, f in zip(cols, data.FUELS):
    serie = nat[nat["fuel_type"] == f].set_index("snapshot_date")["prix_moyen"]
    if serie.empty:
        continue
    past = serie[serie.index <= serie.index.max() - pd.Timedelta(days=7)]
    delta = serie.iloc[-1] - past.iloc[-1] if not past.empty else None
    stable = delta is not None and abs(delta) < 0.0005
    col.metric(
        f,
        data.eur(serie.iloc[-1]),
        delta="stable" if stable else (data.cents(delta) if delta is not None else None),
        delta_color="off" if stable else "inverse",
        delta_arrow="off" if stable else "auto",
        chart_data=serie.tail(60).tolist(),
        chart_type="line",
        border=True,
    )

# --------------------------------------------------
# DÉPARTEMENTS, SUR LA PÉRIODE CHOISIE
# --------------------------------------------------

st.subheader(f"{fuel} : prix par département")
periode = st.segmented_control("Période", list(data.PERIODES), default="30 derniers jours")
periode = periode or "30 derniers jours"
texte_periode = data.periode_label(periode)
par_dep = data.departements_periode(fuel, periode)

left, right = st.columns([3, 2], gap="large")

with left:
    charts.france_map(par_dep, "prix_moyen", "departement_name",
                      f"Prix moyen {texte_periode}", key=f"map_dep_{periode}")

with right:
    cheap = par_dep.nsmallest(1, "prix_moyen").iloc[0]
    exp = par_dep.nlargest(1, "prix_moyen").iloc[0]
    nat_periode = nat[(nat["fuel_type"] == fuel)
                      & (nat["snapshot_date"] > last - pd.Timedelta(days=max(data.PERIODES[periode], 1)))]
    st.markdown(f"**Prix moyens {texte_periode}**")
    st.markdown(
        f"""
- Moyenne France : **{data.eur(nat_periode['prix_moyen'].mean())}** le litre.
- Département le moins cher : **{cheap['departement_name']}** ({data.eur(cheap['prix_moyen'])}).
- Le plus cher : **{exp['departement_name']}** ({data.eur(exp['prix_moyen'])}),
  soit **{data.eur((exp['prix_moyen'] - cheap['prix_moyen']) * data.PLEIN_LITRES, 2)}** de plus
  sur un plein de {data.PLEIN_LITRES} L.
"""
    )

    t1, t2 = st.columns(2)
    for col, titre, df in (
        (t1, "Les moins chers", par_dep.nsmallest(5, "prix_moyen")),
        (t2, "Les plus chers", par_dep.nlargest(5, "prix_moyen")),
    ):
        col.markdown(f"**{titre}**")
        col.dataframe(
            df[["departement_name", "prix_moyen"]],
            hide_index=True, width="stretch",
            column_config={
                "departement_name": "Département",
                "prix_moyen": st.column_config.NumberColumn("€/L", format="%.3f"),
            },
        )

    # L'écart entre stations se mesure sur un jour donné : on prend le dernier.
    today = dep[(dep["snapshot_date"] == last) & (dep["fuel_type"] == fuel)].copy()
    today["ecart"] = today["prix_max"] - today["prix_min"]
    spread = today.nlargest(1, "ecart").iloc[0]
    st.markdown(
        f"Au {last:%d/%m/%Y}, c'est dans le département **{spread['departement_name']}** que les prix "
        f"varient le plus d'une station à l'autre : jusqu'à **{data.eur(spread['ecart'])}/L** d'écart, "
        f"soit **{data.eur(spread['ecart'] * data.PLEIN_LITRES, 2)}** sur un plein."
    )
