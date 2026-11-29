"""Construction des graphiques ECharts (options JSON) pour streamlit-echarts."""

from streamlit_echarts import JsCode, Map, st_echarts

from data import france_geojson

# Formatage des valeurs à la française dans les infobulles et les axes
EUR3 = JsCode("function (v) { return v == null ? '-' : v.toFixed(3).replace('.', ',') + ' €'; }")
EUR2 = JsCode("function (v) { return v == null ? '-' : v.toFixed(2).replace('.', ',') + ' €'; }")
CTS = JsCode("function (v) { return v == null ? '-' : (v * 100).toFixed(1).replace('.', ',') + ' cts'; }")

PRICE_SCALE = ["#2f9e44", "#94d82d", "#ffd43b", "#ff922b", "#e03131"]  # vert = pas cher → rouge = cher


def _dates(series):
    return series.astype(str).tolist()


def time_lines(df, x, y, group, colors=None, height="420px", key=None, area=False, value_formatter=EUR3):
    """Courbes temporelles, une par groupe, avec zoom sur la période."""
    series = []
    for name, part in df.groupby(group, sort=False):
        s = {
            "name": name,
            "type": "line",
            "showSymbol": False,
            "smooth": True,
            "data": list(zip(_dates(part[x]), part[y].round(4).tolist())),
            "emphasis": {"focus": "series"},
        }
        if colors and name in colors:
            s["itemStyle"] = {"color": colors[name]}
        if area:
            s["areaStyle"] = {"opacity": 0.15}
        series.append(s)

    options = {
        "tooltip": {"trigger": "axis", "valueFormatter": value_formatter},
        "legend": {"top": 0, "type": "scroll"},
        "grid": {"left": 50, "right": 20, "top": 40, "bottom": 70},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value", "scale": True, "axisLabel": {"formatter": value_formatter}},
        "dataZoom": [{"type": "inside"}, {"type": "slider", "height": 20, "bottom": 15}],
        "series": series,
    }
    st_echarts(options, height=height, key=key)


def price_band(df, color, height="440px", key=None):
    """
    Distribution des prix jour par jour, pour UN carburant :
      - bande ombrée : 80 % des stations (du 10e au 90e percentile)
      - lignes pleines : moyenne et médiane
      - pointillés fins : minimum et maximum
    df doit contenir snapshot_date, prix_min, prix_p10, prix_median, prix_moyen, prix_p90, prix_max.
    """
    dates = _dates(df["snapshot_date"])
    r = lambda col: df[col].round(3).tolist()  # noqa: E731

    band_name = "80 % des stations (P10 – P90)"
    series = [
        # Base invisible de la bande (P10), sur laquelle on empile l'épaisseur P90 − P10.
        {"name": "_p10", "type": "line", "stack": "bande", "symbol": "none",
         "lineStyle": {"opacity": 0}, "data": list(zip(dates, r("prix_p10"))), "tooltip": {"show": False}},
        {"name": band_name, "type": "line", "stack": "bande", "symbol": "none",
         "lineStyle": {"opacity": 0}, "areaStyle": {"color": color, "opacity": 0.18},
         "data": [[d, round(hi - lo, 3), lo, hi] for d, lo, hi in zip(dates, r("prix_p10"), r("prix_p90"))]},
        {"name": "Moyenne", "type": "line", "symbol": "none", "smooth": True,
         "lineStyle": {"width": 2.5, "color": color}, "itemStyle": {"color": color},
         "data": list(zip(dates, r("prix_moyen")))},
        {"name": "Médiane", "type": "line", "symbol": "none", "smooth": True,
         "lineStyle": {"width": 2, "type": "dashed", "color": "#495057"}, "itemStyle": {"color": "#495057"},
         "data": list(zip(dates, r("prix_median")))},
        {"name": "Minimum", "type": "line", "symbol": "none",
         "lineStyle": {"width": 1, "type": "dotted", "color": "#2f9e44"}, "itemStyle": {"color": "#2f9e44"},
         "data": list(zip(dates, r("prix_min")))},
        {"name": "Maximum", "type": "line", "symbol": "none",
         "lineStyle": {"width": 1, "type": "dotted", "color": "#e03131"}, "itemStyle": {"color": "#e03131"},
         "data": list(zip(dates, r("prix_max")))},
    ]
    tooltip = JsCode("""
        function (params) {
            var f = function (v) { return v.toFixed(3).replace('.', ',') + ' €'; };
            var out = params[0].axisValueLabel + '<br/>';
            params.forEach(function (p) {
                if (p.seriesName === '_p10') { return; }
                var v = p.value;
                var txt = v.length > 2 ? f(v[2]) + ' – ' + f(v[3]) : f(v[1]);
                out += p.marker + p.seriesName + ' : <b>' + txt + '</b><br/>';
            });
            return out;
        }
    """)
    options = {
        "tooltip": {"trigger": "axis", "formatter": tooltip},
        "legend": {"top": 0, "data": [band_name, "Moyenne", "Médiane", "Minimum", "Maximum"],
                   # Min et max masqués au départ : un clic dans la légende les affiche.
                   "selected": {"Minimum": False, "Maximum": False}},
        "grid": {"left": 50, "right": 20, "top": 40, "bottom": 70},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value", "scale": True, "axisLabel": {"formatter": EUR3}},
        "dataZoom": [{"type": "inside"}, {"type": "slider", "height": 20, "bottom": 15}],
        "series": series,
    }
    st_echarts(options, height=height, key=key)


def france_map(df, value_col, label_col, title, height="520px", key=None):
    """Carte choroplèthe des départements (code département = propriété 'code' du GeoJSON)."""
    values = df[value_col]
    options = {
        "title": {"text": title, "left": "center", "textStyle": {"fontSize": 14}},
        "tooltip": {
            "trigger": "item",
            "formatter": JsCode(
                "function (p) { return p.data ? p.data.label + '<br/><b>' + "
                "p.value.toFixed(3).replace('.', ',') + ' €</b>' : p.name; }"
            ),
        },
        "visualMap": {
            "min": round(float(values.quantile(0.02)), 3),
            "max": round(float(values.quantile(0.98)), 3),
            "calculable": True,
            "orient": "horizontal",
            "left": "center",
            "bottom": 0,
            "precision": 3,
            "inRange": {"color": PRICE_SCALE},
        },
        "series": [{
            "type": "map",
            "map": "France",
            "nameProperty": "code",
            "roam": True,
            "zoom": 1.15,
            "emphasis": {"label": {"show": False}, "itemStyle": {"areaColor": "#74c0fc"}},
            "data": [
                {"name": r["departement_code"], "value": round(float(r[value_col]), 3), "label": r[label_col]}
                for _, r in df.iterrows()
            ],
        }],
    }
    st_echarts(options, height=height, map=Map("France", france_geojson()), key=key)


def stations_map(df, dept_code=None, height="600px", key=None):
    """Nuage de stations sur le fond de carte des départements, coloré par prix."""
    geo = france_geojson()
    map_name = "France"
    if dept_code:
        geo = {**geo, "features": [f for f in geo["features"] if f["properties"]["code"] == dept_code]}
        map_name = f"dept_{dept_code}"

    prices = df["price_eur_l"]
    options = {
        "tooltip": {
            "trigger": "item",
            "formatter": JsCode(
                "function (p) { return '<b>' + p.value[3] + '</b><br/>' + p.value[4] + '<br/>' + "
                "p.value[2].toFixed(3).replace('.', ',') + ' €/L'; }"
            ),
        },
        "visualMap": {
            "dimension": 2,
            "min": round(float(prices.quantile(0.05)), 3),
            "max": round(float(prices.quantile(0.95)), 3),
            "calculable": True,
            "orient": "horizontal",
            "left": "center",
            "bottom": 0,
            "precision": 3,
            "inRange": {"color": PRICE_SCALE},
        },
        "geo": {
            "map": map_name,
            "roam": True,
            "zoom": 1.1,
            "itemStyle": {"areaColor": "rgba(128,128,128,0.08)", "borderColor": "rgba(128,128,128,0.5)"},
            "emphasis": {"disabled": True},
        },
        "series": [{
            "type": "scatter",
            "coordinateSystem": "geo",
            "symbolSize": 7 if dept_code else 3,
            "large": not dept_code,
            "data": df[["longitude", "latitude", "price_eur_l", "city", "address"]].values.tolist(),
        }],
    }
    st_echarts(options, height=height, map=Map(map_name, geo), key=key)


def bars(categories, series, horizontal=False, height="380px", key=None, value_formatter=EUR3,
         y_min=None, mark_line=None):
    """Barres groupées. series = [{"name": ..., "data": [...], "color": ...}]."""
    cat_axis = {"type": "category", "data": categories}
    val_axis = {"type": "value", "axisLabel": {"formatter": value_formatter}}
    if y_min is not None:
        val_axis["min"] = y_min
    out = []
    for s in series:
        label = {"show": True, "position": "right" if horizontal else "top"}
        if value_formatter is EUR3:
            label["formatter"] = JsCode("function (p) { return p.value.toFixed(3).replace('.', ','); }")
        item = {"name": s["name"], "type": "bar", "data": s["data"], "label": label}
        if s.get("color"):
            item["itemStyle"] = {"color": s["color"], "borderRadius": 4}
        out.append(item)
    if mark_line is not None and out:
        out[0]["markLine"] = {"symbol": "none", "lineStyle": {"type": "dashed"},
                              "label": {"formatter": mark_line[1]}, "data": [{("xAxis" if horizontal else "yAxis"): mark_line[0]}]}
    options = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": value_formatter},
        "legend": {"top": 0} if len(series) > 1 else None,
        "grid": {"left": 10, "right": 40, "top": 40, "bottom": 10, "containLabel": True},
        "xAxis": val_axis if horizontal else cat_axis,
        "yAxis": {**cat_axis, "inverse": True} if horizontal else val_axis,
        "series": out,
    }
    st_echarts({k: v for k, v in options.items() if v is not None}, height=height, key=key)


def heatmap(x_labels, y_labels, data, height="380px", key=None, name="Changements"):
    """Carte de chaleur. data = [[x_index, y_index, valeur], ...]."""
    values = [d[2] for d in data] or [0]
    options = {
        "tooltip": {"position": "top"},
        "grid": {"left": 80, "right": 20, "top": 10, "bottom": 70},
        "xAxis": {"type": "category", "data": x_labels, "splitArea": {"show": True}},
        "yAxis": {"type": "category", "data": y_labels, "splitArea": {"show": True}, "inverse": True},
        "visualMap": {
            "min": 0, "max": max(values), "calculable": True,
            "orient": "horizontal", "left": "center", "bottom": 0,
            "inRange": {"color": ["#f1f3f5", "#74c0fc", "#1c7ed6", "#0b3d91"]},
        },
        "series": [{"name": name, "type": "heatmap", "data": data,
                    "emphasis": {"itemStyle": {"shadowBlur": 10, "shadowColor": "rgba(0,0,0,0.4)"}}}],
    }
    st_echarts(options, height=height, key=key)


def boxplot(categories, stats, height="380px", key=None, color="#4C6EF5"):
    """Boîtes à moustaches. stats = [[min, q1, médiane, q3, max], ...] par catégorie."""
    options = {
        "tooltip": {"trigger": "item"},
        "grid": {"left": 60, "right": 20, "top": 20, "bottom": 40},
        "xAxis": {"type": "category", "data": categories, "name": "Concurrents à moins de 5 km",
                  "nameLocation": "middle", "nameGap": 28},
        "yAxis": {"type": "value", "scale": True, "axisLabel": {"formatter": EUR3}},
        "series": [{"type": "boxplot", "data": stats, "itemStyle": {"color": color, "borderColor": "#868e96"}}],
    }
    st_echarts(options, height=height, key=key)
