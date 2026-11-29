import streamlit as st

import charts
import data

fuel = st.session_state.get("fuel", "Gazole")
st.title(f"🔍 Qu'est-ce qui fait varier le prix du {fuel} ?")

tab_conc, tab_auto, tab_cal = st.tabs(
    ["🏙️ Concurrence locale", "🛣️ Autoroute", "🗓️ Quand les prix changent"]
)

# --------------------------------------------------
# 1. CONCURRENCE LOCALE
# --------------------------------------------------

with tab_conc:
    conc = data.concurrence()
    conc = conc[(conc["fuel_type"] == fuel) & (conc["road_type"] == "route")]
    hors_idf = conc[~conc["is_ile_de_france"]]

    ordre = ["0 (isolée)", "1-2", "3-5", "6-10", "11+"]
    par_tranche = (
        hors_idf.groupby("tranche_concurrence")["price_eur_l"]
        .agg(["mean", "count"]).reindex(ordre).dropna()
    )

    st.markdown(
        "**Question : une station entourée de concurrentes est-elle moins chère ?** "
        "Pour chaque station, on compte les stations vendant le même carburant dans un rayon de 5 km "
        "(hors autoroutes et hors Île-de-France, dont le marché est atypique)."
    )

    if len(par_tranche) >= 2:
        isolee = par_tranche["mean"].iloc[0]
        meilleure = par_tranche["mean"].idxmin()
        gain = isolee - par_tranche["mean"].min()
        c1, c2, c3 = st.columns(3)
        c1.metric("Station isolée (0 concurrente)", data.eur(isolee), border=True)
        c2.metric(f"Station avec {meilleure} concurrentes", data.eur(par_tranche['mean'].min()),
                  delta=data.cents(-gain), delta_color="inverse", border=True)
        c3.metric(f"Économie sur un plein de {data.PLEIN_LITRES} L", data.eur(gain * data.PLEIN_LITRES, 2),
                  border=True)

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**Prix moyen selon le nombre de concurrentes**")
        charts.bars(
            par_tranche.index.tolist(),
            [{"name": "Prix moyen", "data": par_tranche["mean"].round(3).tolist(),
              "color": data.FUEL_COLORS[fuel]}],
            y_min=round(float(par_tranche["mean"].min()) - 0.05, 2),
            key="conc_bars",
        )
        st.caption("Stations par tranche : " + " · ".join(
            f"{t} : {data.nombre(n)}" for t, n in par_tranche["count"].items()))
    with right:
        st.markdown("**Distribution des prix (boîtes à moustaches)**")
        stats = []
        for t in par_tranche.index:
            p = hors_idf.loc[hors_idf["tranche_concurrence"] == t, "price_eur_l"]
            stats.append([round(float(p.quantile(q)), 3) for q in (0.05, 0.25, 0.5, 0.75, 0.95)])
        charts.boxplot(par_tranche.index.tolist(), stats, key="conc_box", color=data.FUEL_COLORS[fuel])
        st.caption("Boîtes : 25 % – 75 % des stations · trait : médiane · moustaches : 5 % – 95 %.")

    plus_cheres = (conc["ecart_vs_concurrents"] > 0.05).mean()
    st.info(
        f"**Lecture** : plus une station a de concurrentes proches, plus son prix baisse… jusqu'à un certain point. "
        f"Dans les zones les plus denses (11+), le prix remonte : ce sont surtout les centres-villes, "
        f"où le foncier coûte cher et où les grandes surfaces, moins chères, sont rares. "
        f"Par ailleurs, **{data.pct(plus_cheres)} des stations** sont plus chères de plus de 5 centimes "
        f"que la moyenne de leurs voisines."
    )

# --------------------------------------------------
# 2. AUTOROUTE
# --------------------------------------------------

with tab_auto:
    tr = data.type_route()
    tr = tr[tr["fuel_type"] == fuel]
    pivot = tr.pivot_table(index="snapshot_date", columns="road_type", values="prix_moyen").dropna()

    if {"route", "autoroute"} <= set(pivot.columns) and not pivot.empty:
        surcout = (pivot["autoroute"] - pivot["route"]).rename("surcout")
        actuel = surcout.iloc[-1]
        c1, c2, c3 = st.columns(3)
        c1.metric("Prix moyen sur route", data.eur(pivot["route"].iloc[-1]), border=True)
        c2.metric("Prix moyen sur autoroute", data.eur(pivot["autoroute"].iloc[-1]),
                  delta=f"{data.cents(actuel)} ({data.pct(actuel / pivot['route'].iloc[-1])})",
                  delta_color="inverse", border=True)
        c3.metric(f"Surcoût sur un plein de {data.PLEIN_LITRES} L", data.eur(actuel * data.PLEIN_LITRES, 2),
                  border=True)

        st.markdown("**Prix moyen : route vs autoroute**")
        long = tr.rename(columns={"road_type": "zone"})
        charts.time_lines(long, "snapshot_date", "prix_moyen", "zone",
                          colors={"route": data.FUEL_COLORS[fuel], "autoroute": "#e03131"},
                          height="360px", key="auto_lines")

        st.markdown("**Surcoût autoroutier dans le temps**")
        charts.time_lines(surcout.reset_index().assign(serie="Surcoût autoroute"), "snapshot_date",
                          "surcout", "serie", colors={"Surcoût autoroute": "#e03131"}, area=True,
                          value_formatter=charts.CTS, height="280px", key="auto_surcout")
        st.info(
            f"**Lecture** : faire le plein sur autoroute coûte en moyenne **{data.cents(surcout.mean())}/L** "
            f"de plus cette année (entre {data.cents(surcout.min())} et {data.cents(surcout.max())}). "
            "Sortir de l'autoroute pour faire le plein est presque toujours rentable."
        )
    else:
        st.warning(f"Pas assez de stations d'autoroute vendant du {fuel} pour cette analyse.")

# --------------------------------------------------
# 3. CALENDRIER DES CHANGEMENTS
# --------------------------------------------------

with tab_cal:
    ch = data.changements()
    ch = ch[ch["fuel_type"] == fuel]

    sens = st.segmented_control("Type de changement", ["hausse", "baisse", "tous"], default="tous",
                                format_func=lambda s: {"hausse": "📈 Hausses", "baisse": "📉 Baisses",
                                                       "tous": "Tous"}[s])
    filtre = ch if sens in (None, "tous") else ch[ch["sens"] == sens]

    grille = filtre.groupby(["jour_semaine", "heure"])["nb_changements"].sum()
    heures = list(range(24))
    points = [[h, j - 1, int(grille.get((j, h), 0))] for j in range(1, 8) for h in heures]

    st.markdown("**À quelle heure et quel jour les stations changent-elles leurs prix ?**")
    charts.heatmap([f"{h}h" for h in heures], data.JOURS, points, key="cal_heat")

    par_jour = ch.groupby(["jour_semaine", "sens"])["nb_changements"].sum().unstack(fill_value=0)
    st.markdown("**Hausses et baisses selon le jour de la semaine**")
    charts.bars(
        [data.JOURS[j - 1] for j in par_jour.index],
        [
            {"name": "Hausses", "data": par_jour.get("hausse", 0).astype(int).tolist(), "color": "#e03131"},
            {"name": "Baisses", "data": par_jour.get("baisse", 0).astype(int).tolist(), "color": "#2f9e44"},
        ],
        value_formatter=None, key="cal_jours",
    )

    par_heure = ch.groupby("heure")["nb_changements"].sum()
    part_minuit = par_heure.get(0, 0) / par_heure.sum()
    jour_hausse = data.JOURS[par_jour["hausse"].idxmax() - 1] if "hausse" in par_jour else "-"
    jour_baisse = data.JOURS[par_jour["baisse"].idxmax() - 1] if "baisse" in par_jour else "-"
    st.info(
        f"**Lecture** : **{data.pct(part_minuit)}** des changements de prix ont lieu entre minuit et 1h : "
        "ce sont les mises à jour automatiques, typiques des grandes surfaces. "
        f"Les hausses sont les plus fréquentes le **{jour_hausse.lower()}**, "
        f"les baisses le **{jour_baisse.lower()}**. Le dimanche, les prix ne bougent presque pas."
    )
