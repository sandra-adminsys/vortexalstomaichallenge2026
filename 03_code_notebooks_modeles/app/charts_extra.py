"""Graphiques supplementaires (numerotes, #1 a #25) : constructeurs plotly utilises par app/charts.py et par la galerie tests/viz_options.py.

OPTIONS = liste de (numero, titre, description, fonction). Les donnees sont chargees a l'import (data/features, data/processed, data/results).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from app import charts as C
from src import config

GREEN, DARK, BLUE, PINK, LIGHT = "#02a65a", "#3e5959", "#0078a8", "#e92c76", "#9bd9bb"
SC = C.BLUES
OPTIONS = []     # (numero, titre, description, figure)


def option(title, desc):
    def deco(fn):
        OPTIONS.append((len(OPTIONS) + 1, title, desc, fn))
        return fn
    return deco


def prep():
    seg = C.load()
    ok = C._bins(seg)
    ok["day"] = np.where(ok.trip.str.startswith("S"), "samedi", "vendredi")
    return seg, ok


SEG, OK = prep()
V = "vrms_s1"


@option("Courbe médiane + bande", "Profil habituel de la ligne, les tronçons critical en croix. Lecture la plus rapide.")
def o1():
    return C.figure_vrms_along_line(SEG)


@option("Carte de chaleur passage × position", "Une ligne par passage : montre les lieux qui vibrent à chaque passage et les passages inhabituels.")
def o2():
    return C.figure_pass_heatmap(SEG)


@option("Petits multiples : un panneau par trajet", "Une courbe médiane par enregistreur, mêmes axes : compare les 7 trajets sans les superposer.")
def o3():
    trips = sorted(OK.trip.unique())
    fig = make_subplots(rows=len(trips), cols=1, shared_xaxes=True, shared_yaxes=True, vertical_spacing=0.015, subplot_titles=None)
    for i, t in enumerate(trips, 1):
        m = OK[OK.trip == t].groupby("bin")[V].median()
        fig.add_scatter(x=m.index, y=m.values, mode="lines", line=dict(color=C.TRIP_COLORS.get(t, DARK), width=1.6), name=t, row=i, col=1)
        fig.update_yaxes(title_text=t, title_font_size=9, row=i, col=1)
    fig.update_layout(template="plotly_white", height=90 * len(trips) + 80, showlegend=False, xaxis_title=None)
    fig.update_xaxes(title_text="abscisse le long de l'axe (km)", row=len(trips), col=1)
    return fig


@option("Carte géographique (sans fond)", "Les tronçons placés par latitude/longitude, colorés par Vrms médian : on voit la ligne comme un tracé.")
def o4():
    g = OK.groupby(["lat", "lon"]).agg(v=(V, "median")).reset_index() if False else OK.assign(la=OK.lat.round(4), lo=OK.lon.round(4)).groupby(["la", "lo"]).agg(v=(V, "median")).reset_index()
    fig = go.Figure(go.Scattergl(x=g.lo, y=g.la, mode="markers", marker=dict(size=5, color=g.v, colorscale=SC, cmax=float(g.v.quantile(.98)), cmin=0,
                                                                              colorbar=dict(title="Vrms (g)", thickness=12)),
                                 hovertemplate="lat %{y:.4f}<br>lon %{x:.4f}<br>Vrms %{marker.color:.3f}<extra></extra>"))
    c = SEG[SEG.stat_level.eq(2)]
    fig.add_scattergl(x=c.lon, y=c.lat, mode="markers", name="critical", marker=dict(symbol="x", size=9, color=PINK))
    fig.update_layout(template="plotly_white", height=520, xaxis_title="longitude", yaxis_title="latitude", yaxis_scaleanchor="x")
    return fig


@option("Barres classées des lieux signalés", "Les 20 lieux à inspecter en premier, watch et critical empilés.")
def o5():
    return C.figure_top_locations()


@option("Boîtes à moustaches par passage", "Distribution du Vrms de chaque passage : repère les passages globalement plus agités.")
def o6():
    fig = go.Figure()
    for p, g in OK.groupby("pass_id"):
        fig.add_box(y=g[V], name=str(p), marker_color=GREEN if g.direction.iloc[0] == "eastbound" else BLUE, boxpoints=False, line_width=1)
    fig.update_layout(template="plotly_white", height=430, showlegend=False, xaxis_title="passage (vert : vers l'est, bleu : vers l'ouest)", yaxis_title="Vrms (g)")
    return fig


@option("Violons par trajet", "Forme complète de la distribution du Vrms pour chacun des 7 enregistreurs.")
def o7():
    fig = go.Figure()
    for t, g in OK.groupby("trip"):
        fig.add_violin(y=g[V].clip(upper=g[V].quantile(.995)), name=t, line_color=C.TRIP_COLORS.get(t, DARK), fillcolor=C.TRIP_COLORS.get(t, DARK), opacity=0.5,
                       meanline_visible=True, points=False)
    fig.update_layout(template="plotly_white", height=430, showlegend=False, yaxis_title="Vrms (g)")
    return fig


@option("Carte de chaleur vitesse × position", "Où et à quelle vitesse ça vibre : sépare l'effet de la vitesse de l'effet du lieu.")
def o8():
    d = OK[OK.speed_mean.ge(10)].copy()
    d["vb"] = (d.speed_mean // 10 * 10).astype(int)
    d["xb"] = (d.s_km / 0.25).round() * 0.25
    Z = d.pivot_table(index="vb", columns="xb", values=V, aggfunc="median").sort_index()
    fig = go.Figure(go.Heatmap(z=Z.values, x=Z.columns, y=Z.index, colorscale=SC, zmin=0, zmax=float(np.nanquantile(Z.values, .98)), colorbar=dict(title="Vrms (g)", thickness=12)))
    fig.update_layout(template="plotly_white", height=420, xaxis_title="abscisse le long de l'axe (km)", yaxis_title="vitesse (km/h)")
    return fig


@option("Densité vitesse × Vrms", "Nuage de tronçons en densité : la relation générale entre vitesse et vibration, sans la position.")
def o9():
    d = OK[OK.speed_mean.ge(10)]
    fig = go.Figure(go.Histogram2d(x=d.speed_mean, y=d[V].clip(upper=d[V].quantile(.995)), nbinsx=50, nbinsy=50, colorscale=SC, colorbar=dict(title="tronçons", thickness=12)))
    fig.update_layout(template="plotly_white", height=430, xaxis_title="vitesse (km/h)", yaxis_title="Vrms (g)")
    return fig


@option("Courbe cumulée vendredi / samedi", "Part des tronçons sous chaque niveau de Vrms : compare les deux jours d'un seul coup d'œil.")
def o10():
    fig = go.Figure()
    for day, col in (("vendredi", GREEN), ("samedi", BLUE)):
        v = np.sort(OK.loc[OK.day == day, V].dropna().values)
        fig.add_scatter(x=v, y=np.arange(1, len(v) + 1) / len(v), mode="lines", name=day, line=dict(color=col, width=2))
    fig.update_layout(template="plotly_white", height=400, xaxis_title="Vrms (g)", xaxis_range=[0, float(OK[V].quantile(.995))], yaxis_title="part cumulée des tronçons",
                      yaxis_tickformat=".0%", legend=dict(orientation="h", y=1.1))
    return fig


@option("Passages dans le temps", "Vrms médian de chaque passage selon l'heure : repère une dérive ou un passage à part.")
def o11():
    t0 = OK.groupby("pass_id").agg(t=("t_start", "min"), v=(V, "median"), d=("direction", "first"), n=(V, "size")).reset_index()
    t0["heure"] = pd.to_datetime(t0.t, unit="s")
    fig = go.Figure()
    for d, col, name in (("eastbound", GREEN, "vers l'est"), ("westbound", BLUE, "vers l'ouest")):
        q = t0[t0.d == d]
        fig.add_scatter(x=q.heure, y=q.v, mode="markers+text", text=q.pass_id, textposition="top center", textfont_size=9, name=name,
                        marker=dict(color=col, size=10, line=dict(width=2, color="#fff")), hovertemplate="passage %{text}<br>%{x}<br>Vrms médian %{y:.3f} g<extra></extra>")
    fig.update_layout(template="plotly_white", height=420, yaxis_title="Vrms médian (g)", legend=dict(orientation="h", y=1.1))
    return fig


@option("Répartition des signalements (soleil)", "Qui signale quoi : trajet → niveau (watch / critical), sans lire de coordonnées.")
def o12():
    d = SEG[SEG.stat_level.ge(1)].assign(niveau=lambda x: np.where(x.stat_level.eq(2), "critical", "watch"))
    g = d.groupby(["trip", "niveau"]).size().reset_index(name="n")
    fig = go.Figure(go.Sunburst(labels=list(g.trip.unique()) + [f"{r.trip} {r.niveau}" for r in g.itertuples()], parents=[""] * g.trip.nunique() + list(g.trip),
                                values=[g.groupby("trip").n.sum()[t] for t in g.trip.unique()] + list(g.n), branchvalues="total",
                                marker=dict(colors=[C.TRIP_COLORS.get(t, DARK) for t in g.trip.unique()] + [PINK if r.niveau == "critical" else LIGHT for r in g.itertuples()])))
    fig.update_layout(template="plotly_white", height=480)
    return fig


@option("IA contre référence : erreur par trajet", "Haltères : l'erreur moyenne de la référence statistique (rond) et de l'IA (carré) pour chaque trajet.")
def o13():
    f = config.RESULTS / "comparison_per_segment.csv"
    d = pd.read_csv(f)
    d = d[d.split.eq("test")].dropna(subset=["stat_abs_err_s1", "ai_abs_err_s1"])
    g = d.groupby("trip").agg(stat=("stat_abs_err_s1", "mean"), ai=("ai_abs_err_s1", "mean")).sort_values("stat")
    fig = go.Figure()
    for t, r in g.iterrows():
        fig.add_scatter(x=[r.stat, r.ai], y=[t, t], mode="lines", line=dict(color="#c8d3d3", width=3), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=g.stat, y=g.index, mode="markers", name="référence statistique", marker=dict(color=DARK, size=12))
    fig.add_scatter(x=g.ai, y=g.index, mode="markers", name="IA", marker=dict(color=GREEN, size=12, symbol="square"))
    fig.update_layout(template="plotly_white", height=380, xaxis_title="erreur absolue moyenne (g), test", legend=dict(orientation="h", y=1.12))
    return fig


@option("Score z le long de la ligne", "Chaque tronçon anormal (z ≥ 4) est un point, hauteur = score z : lieux et gravité d'un seul regard.")
def o14():
    c = SEG[SEG.z_s1.ge(4)]
    fig = go.Figure()
    for lv, col, name in ((1, BLUE, "watch"), (2, PINK, "critical")):
        q = c[c.stat_level.eq(lv)] if lv == 2 else c[~c.stat_level.eq(2)]
        fig.add_scatter(x=q.s_km, y=q.z_s1, mode="markers", name=name, marker=dict(color=col, size=7, opacity=.75))
    fig.add_hline(y=4, line_dash="dash", line_color=BLUE); fig.add_hline(y=6, line_dash="dash", line_color=PINK)
    fig.update_layout(template="plotly_white", height=400, xaxis_title="abscisse le long de l'axe (km)", yaxis_title="score z", legend=dict(orientation="h", y=1.1))
    return fig


# ---- Graphiques manquants jusqu'ici : protocole, qualite, fiabilite, diagnostic du modele, energie, usure ----

def _cmp():
    d = pd.read_csv(config.RESULTS / "comparison_per_segment.csv")
    d = d[d.split.eq("test")].dropna(subset=["stat_abs_err_s1", "ai_abs_err_s1"])
    return d.merge(SEG[["trip", "segment_id", "s_km"]], on=["trip", "segment_id"], how="left")


@option("Protocole de découpage : quels passages servent à quoi", "Preuve visuelle qu'aucun passage de test n'a servi à entraîner : test = 2 derniers passages complets de chaque jour.")
def o15():
    P = pd.read_csv(config.PROCESSED / "passes.csv")
    P["jour"] = P.start_utc.str[:10]
    test = {7, 8, 36, 37}
    P["role"] = np.where(P.pass_id.isin(test), "test", np.where(P.partial, "exclu (partiel)", "validation (plis par passage)"))
    col = {"test": PINK, "exclu (partiel)": "#c8d3d3", "validation (plis par passage)": GREEN}
    fig = go.Figure()
    for r, g in P.groupby("role"):
        fig.add_bar(x=g.pass_id, y=g.extent_km, name=r, marker_color=col[r], customdata=np.c_[g.jour, g.direction, g.duration_min],
                    hovertemplate="passage %{x}<br>%{customdata[0]} (%{customdata[1]})<br>%{y:.1f} km, %{customdata[2]} min<extra></extra>")
    for j, g in P.groupby("jour"):
        fig.add_annotation(x=(g.pass_id.min() + g.pass_id.max()) / 2, y=float(P.extent_km.max()) * 1.12, text=j, showarrow=False, font=dict(color=DARK))
    fig.update_layout(template="plotly_white", height=420, xaxis=dict(title="numéro de passage (chronologique)", dtick=1, tickfont_size=9),
                      yaxis_title="étendue parcourue (km)", legend=dict(orientation="h", y=1.12), bargap=0.15)
    return fig


@option("Qualité des données par trajet", "Part de tronçons exploitables, suspects, mauvais ou hors passage (dépôt) : la confiance qu'on peut avoir dans chaque enregistreur.")
def o16():
    cat = np.where(SEG.pass_id.lt(0), "hors passage (dépôt)", SEG.quality.map({"ok": "exploitable", "suspect": "suspect", "bad": "mauvais"}))
    t = pd.crosstab(SEG.trip, cat, normalize="index")
    fig = go.Figure()
    for c, col in (("exploitable", GREEN), ("suspect", "#f2a600"), ("mauvais", PINK), ("hors passage (dépôt)", "#c8d3d3")):
        if c in t:
            fig.add_bar(y=t.index, x=t[c], name=c, orientation="h", marker_color=col, hovertemplate="%{y}<br>" + c + " : %{x:.1%}<extra></extra>")
    fig.update_layout(barmode="stack", template="plotly_white", height=380, xaxis_tickformat=".0%", legend=dict(orientation="h", y=1.12), xaxis_title="part des tronçons")
    return fig


@option("Fiabilité : les lieux signalés le sont-ils à chaque passage ?", "Pour chaque lieu traversé au moins 6 fois : part des passages où il est signalé. Un vrai défaut est signalé presque à chaque fois.")
def o17():
    d = SEG[SEG.quality.eq("ok") & SEG.pass_id.ge(0) & SEG.location_id.notna()]
    g = d.groupby("location_id").agg(n=("pass_id", "nunique"), f=("pass_id", lambda s: s[d.loc[s.index, "stat_level"].ge(1)].nunique()))
    g = g[g.n >= 6]
    g["part"] = g.f / g.n
    h = g[g.f > 0]
    fig = go.Figure(go.Histogram(x=h.part, xbins=dict(start=0, end=1.0001, size=0.1), marker_color=GREEN))
    fig.update_layout(template="plotly_white", height=400, xaxis_tickformat=".0%", xaxis_title="part des passages où le lieu est signalé",
                      yaxis_title="nombre de lieux", title=f"{len(h)} lieux signalés au moins une fois, sur {len(g)} lieux traversés ≥ 6 fois")
    return fig


@option("Sensibilité du seuil d'alerte", "Nombre de tronçons signalés selon le seuil z : montre si le choix de 4 (watch) et 6 (critical) est stable ou arbitraire.")
def o18():
    z = SEG[SEG.quality.eq("ok") & SEG.pass_id.ge(0)].z_s1.dropna()
    ks = np.arange(2, 12.01, 0.5)
    fig = go.Figure(go.Scatter(x=ks, y=[(z >= k).sum() for k in ks], mode="lines+markers", line=dict(color=GREEN, width=2)))
    for k, name, col in ((4, "watch", BLUE), (6, "critical", PINK)):
        fig.add_vline(x=k, line_dash="dash", line_color=col, annotation_text=f"{name} ({int((z >= k).sum())})")
    fig.update_layout(template="plotly_white", height=400, yaxis_type="log", xaxis_title="seuil z", yaxis_title="tronçons signalés (échelle log)")
    return fig


@option("Cohérence entre enregistreurs d'une même rame", "Corrélation du Vrms (par passage et par 250 m) entre les 7 trajets : les capteurs d'une même sortie doivent se ressembler.")
def o19():
    d = OK.assign(xb=(OK.s_km / 0.25).round() * 0.25)
    M = d.pivot_table(index=["pass_id", "xb"], columns="trip", values=V, aggfunc="median").corr(min_periods=50)
    fig = go.Figure(go.Heatmap(z=M.values, x=M.columns, y=M.index, colorscale=SC, zmin=0, zmax=1, text=M.round(2).values, texttemplate="%{text}", colorbar=dict(title="corrélation", thickness=12)))
    fig.update_layout(template="plotly_white", height=480, yaxis_autorange="reversed")
    return fig


@option("Où l'IA et la référence se trompent le long de la ligne", "Erreur absolue moyenne par 500 m sur les passages de test : repère les zones difficiles à prédire.")
def o20():
    d = _cmp().assign(b=lambda x: (x.s_km / 0.5).round() * 0.5)
    g = d.groupby("b").agg(stat=("stat_abs_err_s1", "mean"), ai=("ai_abs_err_s1", "mean"), n=("b", "size"))
    g = g[g.n >= 15]
    fig = go.Figure()
    fig.add_scatter(x=g.index, y=g.stat, mode="lines", name="référence statistique", line=dict(color=DARK, width=2))
    fig.add_scatter(x=g.index, y=g.ai, mode="lines", name="IA", line=dict(color=GREEN, width=2))
    fig.update_layout(template="plotly_white", height=400, xaxis_title="abscisse le long de l'axe (km)", yaxis_title="erreur absolue moyenne (g)", legend=dict(orientation="h", y=1.1), hovermode="x unified")
    return fig


@option("Erreur selon la vitesse", "Où chaque méthode perd en précision quand la vitesse change (test).")
def o21():
    d = _cmp()
    d = d[d.speed_mean.ge(10)].assign(vb=lambda x: (x.speed_mean // 10 * 10).astype(int))
    g = d.groupby("vb").agg(stat=("stat_abs_err_s1", "mean"), ai=("ai_abs_err_s1", "mean"), n=("vb", "size"))
    g = g[g.n >= 30]
    fig = go.Figure()
    fig.add_scatter(x=g.index, y=g.stat, mode="lines+markers", name="référence statistique", line=dict(color=DARK))
    fig.add_scatter(x=g.index, y=g.ai, mode="lines+markers", name="IA", line=dict(color=GREEN))
    fig.update_layout(template="plotly_white", height=380, xaxis_title="vitesse (km/h)", yaxis_title="erreur absolue moyenne (g)", legend=dict(orientation="h", y=1.1))
    return fig


@option("Biais des prédictions (erreur signée)", "Mesuré − prédit : centré sur 0 = pas de biais ; décalé à droite = le modèle sous-estime les vibrations.")
def o22():
    d = _cmp()
    fig = go.Figure()
    for name, col, c in (("référence statistique", DARK, "stat_pred_s1"), ("IA", GREEN, "ai_pred_s1")):
        e = (d.vrms_s1 - d[c]).clip(-0.3, 0.3)
        fig.add_histogram(x=e, name=f"{name} (moyenne {float((d.vrms_s1 - d[c]).mean()):+.4f} g)", opacity=0.6, marker_color=col, nbinsx=80)
    fig.update_layout(template="plotly_white", barmode="overlay", height=400, xaxis_title="mesuré − prédit (g), tronçons de test", yaxis_title="tronçons",
                      yaxis_type="log", legend=dict(orientation="h", y=1.12))
    return fig


@option("Usure potentielle le long de la ligne", "Indice d'endommagement (calculé dans les features) : où la voie est le plus sollicitée, avec la dispersion entre passages.")
def o23():
    d = OK.dropna(subset=["damage_index_s1"]).assign(xb=lambda x: (x.s_km / 0.25).round() * 0.25)
    g = d.groupby("xb").damage_index_s1.agg(med="median", p90=lambda s: s.quantile(.9))
    fig = go.Figure()
    fig.add_bar(x=g.index, y=g.p90, name="90e centile", marker_color=LIGHT)
    fig.add_bar(x=g.index, y=g.med, name="médiane", marker_color=GREEN)
    fig.update_layout(template="plotly_white", barmode="overlay", height=400, xaxis_title="abscisse le long de l'axe (km)", yaxis_title="indice d'endommagement", legend=dict(orientation="h", y=1.1))
    return fig


@option("Chocs : pic contre vibration moyenne", "Un tronçon peut vibrer peu en moyenne mais avoir un pic : points au-dessus du nuage = chocs isolés.")
def o24():
    d = OK.dropna(subset=["peak_s1"]).sample(min(20000, len(OK)), random_state=0)
    fig = go.Figure(go.Scattergl(x=d[V], y=d.peak_s1, mode="markers", marker=dict(size=4, opacity=0.35, color=np.where(d.shock_flag_s1.fillna(0).astype(bool), PINK, GREEN)),
                                 hovertemplate="Vrms %{x:.3f}<br>pic %{y:.3f}<extra></extra>"))
    fig.update_layout(template="plotly_white", height=430, xaxis_title="Vrms (g)", yaxis_title="pic (g)", xaxis_range=[0, float(d[V].quantile(.995))], yaxis_range=[0, float(d.peak_s1.quantile(.995))])
    return fig


@option("Énergie et durée par étape du pipeline", "Où le calcul consomme : le modèle d'IA domine largement (journal codecarbon).")
def o25():
    from src import energy
    e = energy.summary()
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, horizontal_spacing=0.04, subplot_titles=("énergie (Wh)", "durée (s)"))
    fig.add_bar(y=e.stage, x=e.energie_Wh, orientation="h", marker_color=GREEN, row=1, col=1, hovertemplate="%{y}<br>%{x:.3f} Wh<extra></extra>")
    fig.add_bar(y=e.stage, x=e.duration_s, orientation="h", marker_color=DARK, row=1, col=2, hovertemplate="%{y}<br>%{x:.1f} s<extra></extra>")
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(template="plotly_white", height=420, showlegend=False)
    return fig


@option("Explicabilité : variables qui comptent pour le modèle", "Perte de R² quand on mélange une variable (importance par permutation, passages de test), pour chaque axe.")
def o26():
    f = config.RESULTS / "ml_feature_importance.csv"
    d = pd.read_csv(f)
    order = d.groupby("feature").importance_r2_loss_test.max().sort_values().index
    fig = go.Figure()
    for a, col in (("x", GREEN), ("y", BLUE), ("z", PINK)):
        q = d[d.axis == a].set_index("feature").reindex(order)
        fig.add_bar(y=order, x=q.importance_r2_loss_test, orientation="h", name=f"axe {a}", marker_color=col,
                    hovertemplate="%{y}<br>axe " + a + " : perte de R² %{x:.3f}<extra></extra>")
    fig.update_layout(template="plotly_white", barmode="group", height=480, xaxis_title="perte de R² si la variable est mélangée", legend=dict(orientation="h", y=1.08))
    return fig


@option("Énergie contre précision : les pistes d'économie", "Chaque point est un essai : énergie de l'étape IA (codecarbon) et R² de test. Plus à gauche et plus haut = mieux.")
def o27():
    f = Path(__file__).resolve().parent.parent / "docs" / "energy_levers.csv"
    d = pd.read_csv(f)
    fig = go.Figure()
    for r in d.itertuples():
        keep = "retenu" in r.libelle
        fig.add_scatter(x=[r.energie_Wh], y=[r.r2_test], mode="markers+text", text=[r.option], textposition="top center", showlegend=False,
                        marker=dict(size=16 if keep else 11, color=GREEN if keep else (DARK if r.option == "depart" else LIGHT), line=dict(width=2, color="#fff")),
                        hovertemplate=f"{r.libelle}<br>{r.energie_Wh} Wh, {r.duree_s} s<br>R² test {r.r2_test}<extra></extra>")
    fig.update_layout(template="plotly_white", height=430, xaxis_title="énergie de l'étape IA (Wh, estimation codecarbon)", yaxis_title="R² de test (tronçons)",
                      yaxis_range=[0.85, 0.868])
    return fig
