import streamlit as st

import charts
import data

fuel = st.session_state.get("fuel", "Gazole")
last = data.last_date()
st.title(f"Qu'est-ce qui fait varier le prix ? ({fuel})")

tab_conc, tab_auto, tab_cal = st.tabs(["Concurrence locale", "Autoroute", "Quand les prix changent"])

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
        "**Une station entourée de concurrentes est-elle moins chère ?** "
        "Pour chaque station, on compte les stations vendant le même carburant dans un rayon de 5 km, "
        f"puis on compare leurs prix au **{last:%d/%m/%Y}**. "
        "Stations hors autoroute et hors Île-de-France (marché atypique)."
    )

    if len(par_tranche) >= 2:
        isolee = par_tranche.iloc[0]
        meilleure = par_tranche["mean"].idxmin()
        best = par_tranche.loc[meilleure]
        gain = isolee["mean"] - best["mean"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Stations isolées (aucune concurrente)", data.eur(isolee["mean"]), border=True)
        c1.caption(f"Prix moyen au {last:%d/%m/%Y} de {data.nombre(isolee['count'])} stations")
        c2.metric(f"Stations avec {meilleure} concurrentes", data.eur(best["mean"]),
                  delta=data.cents(-gain), delta_color="inverse", border=True)
        c2.caption(f"Prix moyen au {last:%d/%m/%Y} de {data.nombre(best['count'])} stations")
        c3.metric(f"Différence sur un plein de {data.PLEIN_LITRES} L", data.eur(gain * data.PLEIN_LITRES, 2),
                  border=True)
        c3.caption("Écart entre les deux prix moyens, multiplié par 50 L")

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown(f"**Prix moyen selon le nombre de concurrentes (au {last:%d/%m/%Y})**")
        charts.bars(
            par_tranche.index.tolist(),
            [{"name": "Prix moyen", "data": par_tranche["mean"].round(3).tolist(),
              "color": data.FUEL_COLORS[fuel]}],
            y_min=round(float(par_tranche["mean"].min()) - 0.05, 2),
            key="conc_bars",
        )
    with right:
        st.markdown("**Répartition des prix dans chaque groupe**")
        stats = []
        for t in par_tranche.index:
            p = hors_idf.loc[hors_idf["tranche_concurrence"] == t, "price_eur_l"]
            stats.append([round(float(p.quantile(q)), 3) for q in (0.05, 0.25, 0.5, 0.75, 0.95)])
        charts.boxplot(par_tranche.index.tolist(), stats, key="conc_box", color=data.FUEL_COLORS[fuel])
        st.caption("La boîte contient la moitié des stations du groupe, le trait est le prix du milieu (médiane). "
                   "Les moustaches vont de 5 % à 95 % des stations.")

    plus_cheres = (conc["ecart_vs_concurrents"] > 0.05).mean()
    st.markdown(
        "**À retenir** : plus une station a de concurrentes proches, moins elle est chère… jusqu'à un certain point. "
        "Dans les zones les plus denses (11 concurrentes et plus), le prix remonte : ce sont surtout des "
        "centres-villes, où le terrain coûte cher et où il y a peu de grandes surfaces. "
        f"Par ailleurs, {data.pct(plus_cheres)} des stations sont plus chères de plus de 5 centimes "
        "que la moyenne de leurs voisines."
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
        st.markdown(f"**Prix moyens au {last:%d/%m/%Y}**")
        c1, c2, c3 = st.columns(3)
        c1.metric("Stations hors autoroute", data.eur(pivot["route"].iloc[-1]), border=True)
        c2.metric("Stations d'autoroute", data.eur(pivot["autoroute"].iloc[-1]),
                  delta=f"{data.cents(actuel)} ({data.pct(actuel / pivot['route'].iloc[-1])})",
                  delta_color="inverse", border=True)
        c3.metric(f"Surcoût sur un plein de {data.PLEIN_LITRES} L", data.eur(actuel * data.PLEIN_LITRES, 2),
                  border=True)

        st.markdown("**Prix moyen de chaque jour : autoroute et hors autoroute**")
        long = tr.rename(columns={"road_type": "zone"})
        charts.time_lines(long, "snapshot_date", "prix_moyen", "zone",
                          colors={"route": data.FUEL_COLORS[fuel], "autoroute": "#c92a2a"},
                          height="360px", key="auto_lines")
        st.markdown(
            f"**À retenir** : du {data.first_date():%d/%m/%Y} au {last:%d/%m/%Y}, le carburant a coûté en moyenne "
            f"**{data.cents(surcout.mean())}/L** de plus sur autoroute (selon les jours, entre "
            f"{data.cents(surcout.min())} et {data.cents(surcout.max())}). "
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

    # Nombre de lundis, mardis... dans l'historique, pour ramener les totaux à "un jour type".
    dates = data.national()["snapshot_date"].drop_duplicates()
    nb_jours = dates.dt.dayofweek.add(1).value_counts()

    st.markdown(
        "**Quand les stations modifient-elles leurs prix ?** Chaque fois qu'une station change le prix "
        f"du {fuel}, on note le jour et l'heure. Les chiffres ci-dessous sont des **moyennes pour un jour type**, "
        f"calculées du {data.first_date():%d/%m/%Y} au {last:%d/%m/%Y}, sur toute la France."
    )

    par_jour = ch.groupby(["jour_semaine", "sens"])["nb_changements"].sum().unstack(fill_value=0)
    par_jour = par_jour.div(nb_jours.reindex(par_jour.index), axis=0).round()

    st.markdown("**Nombre moyen de hausses et de baisses selon le jour de la semaine**")
    charts.bars(
        [data.JOURS[j - 1] for j in par_jour.index],
        [
            {"name": "Hausses", "data": par_jour.get("hausse", 0).astype(int).tolist(), "color": "#c92a2a"},
            {"name": "Baisses", "data": par_jour.get("baisse", 0).astype(int).tolist(), "color": "#2b8a3e"},
        ],
        value_formatter=None, key="cal_jours",
    )
    if "hausse" in par_jour and "baisse" in par_jour:
        lundi = par_jour.loc[1] if 1 in par_jour.index else None
        exemple = (f"Exemple : un lundi type, environ {data.nombre(lundi['hausse'])} prix augmentent et "
                   f"{data.nombre(lundi['baisse'])} baissent, toutes stations confondues. ") if lundi is not None else ""
        st.caption(exemple + "Une même station peut changer son prix plusieurs fois.")

    sens = st.segmented_control("Afficher", ["tous", "hausse", "baisse"], default="tous",
                                format_func=lambda s: {"hausse": "Hausses", "baisse": "Baisses",
                                                       "tous": "Hausses et baisses"}[s])
    filtre = ch if sens in (None, "tous") else ch[ch["sens"] == sens]
    grille = filtre.groupby(["jour_semaine", "heure"])["nb_changements"].sum()
    heures = list(range(24))
    points = [[h, j - 1, int(round(grille.get((j, h), 0) / nb_jours.get(j, 1)))]
              for j in range(1, 8) for h in heures]

    st.markdown("**Nombre moyen de changements par jour et par heure**")
    charts.heatmap([f"{h}h" for h in heures], data.JOURS, points, key="cal_heat")
    st.caption(
        "Chaque ligne est un jour de la semaine, chaque colonne une heure. Plus la case est foncée, "
        "plus il y a de changements de prix à ce moment-là. Survoler une case affiche le nombre moyen."
    )

    par_heure = ch.groupby("heure")["nb_changements"].sum()
    part_minuit = par_heure.get(0, 0) / par_heure.sum()
    st.markdown(
        f"**À retenir** : {data.pct(part_minuit)} des changements ont lieu entre minuit et 1h "
        "(mises à jour automatiques, typiques des grandes surfaces), puis le matin entre 7h et 11h, "
        "quand les gérants ajustent leurs prix. Le dimanche, presque rien ne bouge."
    )
