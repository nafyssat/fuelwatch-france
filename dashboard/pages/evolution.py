import pandas as pd
import streamlit as st

import charts
import data

fuel = st.session_state.get("fuel", "Gazole")
nat = data.national()
dep = data.departements()

st.title(f"Évolution du prix : {fuel}")
st.caption(
    f"Un point par jour, du {data.first_date():%d/%m/%Y} au {data.last_date():%d/%m/%Y}. "
    "Faites glisser la barre sous le graphique pour zoomer sur une période."
)

options = dep[["departement_code", "departement_name"]].drop_duplicates().sort_values("departement_code")
labels = [f"{r.departement_code} – {r.departement_name}" for r in options.itertuples()]

# --------------------------------------------------
# DISTRIBUTION : MOYENNE, MÉDIANE, FOURCHETTE, EXTRÊMES
# --------------------------------------------------

st.subheader("Prix jour par jour")
zone = st.selectbox("Zone", ["France entière"] + labels, key="zone_bande")
if zone == "France entière":
    dist = nat[nat["fuel_type"] == fuel]
else:
    dist = dep[(dep["fuel_type"] == fuel) & (dep["departement_code"] == zone.split(" – ")[0])]

charts.price_band(dist, data.FUEL_COLORS[fuel], key="evol_bande")

dernier = dist.iloc[-1]
haut = dist.loc[dist["prix_moyen"].idxmax()]
bas = dist.loc[dist["prix_moyen"].idxmin()]
ecart_moy_med = (dist["prix_moyen"] - dist["prix_median"]).mean()
st.markdown(
    f"""
**Comment lire ce graphique**
- La **zone colorée** contient 80 % des stations : c'est le prix « normal » ce jour-là.
- La **moyenne** et la **médiane** (prix du milieu) sont proches. La moyenne est en général
  {data.cents(ecart_moy_med)} au-dessus : quelques stations très chères la tirent vers le haut.
- Le **minimum** et le **maximum** sont masqués par défaut (cliquer dans la légende pour les afficher) :
  une seule station suffit à les faire bouger, ils ne représentent pas le prix payé par la plupart des gens.

**À retenir** : prix moyen le plus haut le **{haut['snapshot_date']:%d/%m/%Y}** ({data.eur(haut['prix_moyen'])}),
le plus bas le **{bas['snapshot_date']:%d/%m/%Y}** ({data.eur(bas['prix_moyen'])}).
Au {dernier['snapshot_date']:%d/%m/%Y}, 80 % des stations affichent entre {data.eur(dernier['prix_p10'])}
et {data.eur(dernier['prix_p90'])}.
"""
)

# --------------------------------------------------
# COMPARER DES DÉPARTEMENTS
# --------------------------------------------------

st.subheader("Comparer des départements")
choix = st.multiselect("Départements à comparer avec la moyenne France", labels, max_selections=4,
                       placeholder="Choisir jusqu'à 4 départements")

frames = [nat[nat["fuel_type"] == fuel].assign(zone="France")[["snapshot_date", "prix_moyen", "zone"]]]
for label in choix:
    code = label.split(" – ")[0]
    part = dep[(dep["fuel_type"] == fuel) & (dep["departement_code"] == code)]
    frames.append(part.assign(zone=label.split(" – ")[1])[["snapshot_date", "prix_moyen", "zone"]])
charts.time_lines(pd.concat(frames), "snapshot_date", "prix_moyen", "zone", key="evol_zones")
st.caption("Prix moyen de chaque jour.")
