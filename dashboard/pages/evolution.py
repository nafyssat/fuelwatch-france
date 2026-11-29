import pandas as pd
import streamlit as st

import charts
import data

fuel = st.session_state.get("fuel", "Gazole")
nat = data.national()
dep = data.departements()

st.title(f"📈 Évolution du prix du {fuel}")

options = dep[["departement_code", "departement_name"]].drop_duplicates().sort_values("departement_code")
labels = [f"{r.departement_code} – {r.departement_name}" for r in options.itertuples()]

# --------------------------------------------------
# DISTRIBUTION : MOYENNE, MÉDIANE, FOURCHETTE, EXTRÊMES
# --------------------------------------------------

st.subheader("La moyenne raconte-t-elle toute l'histoire ?")
zone = st.selectbox("Zone", ["France entière"] + labels, key="zone_bande")
if zone == "France entière":
    dist = nat[nat["fuel_type"] == fuel]
else:
    dist = dep[(dep["fuel_type"] == fuel) & (dep["departement_code"] == zone.split(" – ")[0])]

charts.price_band(dist, data.FUEL_COLORS[fuel], key="evol_bande")

dernier = dist.iloc[-1]
ecart_moy_med = (dist["prix_moyen"] - dist["prix_median"]).mean()
pic = dist.loc[(dist["prix_max"] - dist["prix_p90"]).idxmax()]
st.caption(
    f"Aujourd'hui, 80 % des stations affichent entre **{data.eur(dernier['prix_p10'])}** et "
    f"**{data.eur(dernier['prix_p90'])}** ; les extrêmes vont de {data.eur(dernier['prix_min'])} à "
    f"{data.eur(dernier['prix_max'])}. "
    f"La moyenne est en général **{data.cents(ecart_moy_med)}** au-dessus de la médiane : quelques "
    f"stations très chères la tirent vers le haut. Le maximum est trompeur : le "
    f"{pic['snapshot_date']:%d/%m}, il dépassait le 90ᵉ percentile de "
    f"{(pic['prix_max'] - pic['prix_p90']) * 100:.0f} centimes "
    "à cause d'une poignée de stations. *Cliquez sur « Minimum » / « Maximum » dans la légende pour les afficher.*"
)

# --------------------------------------------------
# NATIONAL VS DÉPARTEMENT
# --------------------------------------------------

st.subheader("Comparer des départements")
choix = st.multiselect("Départements à comparer avec la France", labels, max_selections=4,
                       placeholder="Choisir jusqu'à 4 départements")

frames = [nat[nat["fuel_type"] == fuel].assign(zone="France")[["snapshot_date", "prix_moyen", "zone"]]]
for label in choix:
    code = label.split(" – ")[0]
    part = dep[(dep["fuel_type"] == fuel) & (dep["departement_code"] == code)]
    frames.append(part.assign(zone=label.split(" – ")[1])[["snapshot_date", "prix_moyen", "zone"]])
charts.time_lines(pd.concat(frames), "snapshot_date", "prix_moyen", "zone", key="evol_zones")

# --------------------------------------------------
# MOIS PAR MOIS
# --------------------------------------------------

serie = nat[nat["fuel_type"] == fuel].set_index("snapshot_date")["prix_moyen"]
mensuel = serie.groupby(serie.index.to_period("M")).mean()
variation = mensuel.diff()

st.subheader("Prix moyen mois par mois")
pire = variation.idxmax()
meilleur = variation.idxmin()
st.caption(
    f"Plus forte hausse : **{pire.strftime('%m/%Y')}** ({data.cents(variation.max())}) · "
    f"plus forte baisse : **{meilleur.strftime('%m/%Y')}** ({data.cents(variation.min())})"
)
charts.bars(
    [p.strftime("%m/%Y") for p in mensuel.index],
    [{"name": "Prix moyen", "data": mensuel.round(3).tolist(), "color": data.FUEL_COLORS[fuel]}],
    y_min=round(float(mensuel.min()) * 0.95, 2),
    key="evol_mensuel",
)

# --------------------------------------------------
# DIESEL VS ESSENCE
# --------------------------------------------------

st.subheader("Diesel ou essence : lequel est le moins cher ?")
pivot = nat.pivot_table(index="snapshot_date", columns="fuel_type", values="prix_moyen")
ecart = (pivot["Gazole"] - pivot["E10"]).rename("ecart").reset_index()
dernier = ecart["ecart"].iloc[-1]
jours_diesel_moins_cher = (ecart["ecart"] < 0).sum()
st.caption(
    f"Écart Gazole − E10 aujourd'hui : **{data.cents(dernier)}**. "
    f"Le gazole a été moins cher que l'E10 pendant **{jours_diesel_moins_cher} jours** sur "
    f"{len(ecart)} cette année : l'avantage historique du diesel a disparu."
)
charts.time_lines(ecart.assign(serie="Gazole − E10"), "snapshot_date", "ecart", "serie",
                  colors={"Gazole − E10": "#4C6EF5"}, area=True, value_formatter=charts.CTS,
                  height="320px", key="evol_ecart")

# --------------------------------------------------
# ÉCARTS ENTRE DÉPARTEMENTS
# --------------------------------------------------

st.subheader("Les écarts entre départements se creusent quand les prix bougent vite")
disp = (
    dep[dep["fuel_type"] == fuel]
    .groupby("snapshot_date")["prix_moyen"].std()
    .rename("dispersion").reset_index()
)
vitesse = serie.diff().abs().rename("vitesse").reset_index()
corr = disp.merge(vitesse, on="snapshot_date")[["dispersion", "vitesse"]].corr().iloc[0, 1]
st.caption(
    "Écart-type des prix moyens départementaux, jour par jour. Lors des hausses ou baisses "
    "brutales, toutes les stations ne répercutent pas les changements au même rythme. "
    f"Corrélation avec l'ampleur de la variation quotidienne nationale : **{corr:.2f}**."
)
charts.time_lines(disp.assign(serie="Dispersion entre départements"), "snapshot_date", "dispersion",
                  "serie", colors={"Dispersion entre départements": "#F59F00"}, area=True,
                  value_formatter=charts.CTS, height="300px", key="evol_dispersion")
