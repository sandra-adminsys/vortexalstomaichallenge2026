"""Graphiques plotly.   python -m app.charts   ->   app/charts.html (une seule page, plotly embarque : fonctionne hors ligne)

Les fonctions figure_* renvoient des figures plotly (utilisees aussi par le notebook). Entrees : data/features/segments_features.csv,
data/processed/segment_passes.csv, data/results/predictions_stats.csv, data/features/top20_flagged_locations.csv.
Couche IA : si data/results/predictions.csv existe, le modele ai_gbm est trace a cote de la reference statistique.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

from src import config

OUT = Path(__file__).resolve().parent / "charts.html"
TRIP_COLORS = {"T2-B1-TM2": "#02a65a", "T2-B2-TM1": "#3e5959", "T2-B2-TM2": "#7fcfa6",           # vendredi : verts
               "S-B1-TM1": "#0078a8", "S-B1-TM2": "#6aaed0", "S-B2-TM1": "#e92c76", "S-B2-TM2": "#f08aae"}   # samedi : bleus et roses


def load() -> pd.DataFrame:
    seg = pd.read_csv(config.FEATURES / "segments_features.csv")
    s = pd.read_csv(config.PROCESSED / "segment_passes.csv")[["trip", "segment_id", "s_km"]]
    return seg.merge(s, on=["trip", "segment_id"], how="left")


# couleurs relevees sur le site idelis.fr (reseau de Pau) : vert #02a65a, vert-gris #3e5959, bleu #0078a8, rose #e92c76
INK, GRID, ACCENT, CRIT, BLUE = "#3e5959", "#e7ecec", "#02a65a", "#e92c76", "#0078a8"
BLUES = [[0, "#e3f5ec"], [0.25, "#9bd9bb"], [0.5, "#02a65a"], [0.75, "#0b6b45"], [1, "#12392d"]]    # une seule teinte (vert Idelis), clair -> fonce


def _bins(seg: pd.DataFrame, step=0.1) -> pd.DataFrame:
    ok = seg[seg.quality.eq("ok") & seg.pass_id.ge(0)].copy()
    ok["bin"] = (ok.s_km / step).round() * step
    return ok


def figure_vrms_along_line(seg: pd.DataFrame) -> go.Figure:
    """Vrms le long de la ligne : mediane de tous les passages + bande 10-90 % (le fond), croix rouges = troncons critical (le sujet).
    Remplace les 38 courbes superposees, illisibles ; le detail passage par passage est dans la carte de chaleur."""
    s = config.SENSORS[0]
    ok = _bins(seg)
    g = ok.groupby("bin")[f"vrms_{s}"]
    q = pd.DataFrame({"p10": g.quantile(0.1), "med": g.median(), "p90": g.quantile(0.9)})
    fig = go.Figure()
    fig.add_scatter(x=q.index, y=q.p90, mode="lines", line=dict(width=0), hoverinfo="skip", showlegend=False)
    fig.add_scatter(x=q.index, y=q.p10, mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(2,166,90,0.18)",
                    name="10-90 % des passages", hoverinfo="skip")
    fig.add_scatter(x=q.index, y=q.med, mode="lines", line=dict(width=2, color=ACCENT), name="médiane des passages",
                    hovertemplate="s = %{x:.1f} km<br>médiane = %{y:.3f} g<extra></extra>")
    c = seg[seg.stat_level.eq(2) & (seg[f"level_{s}"] == 2)]
    fig.add_scatter(x=c.s_km, y=c[f"vrms_{s}"], mode="markers", name=f"critical ({len(c)} tronçons)",
                    marker=dict(symbol="x", size=9, color=CRIT, line=dict(width=1, color="#fff")),
                    hovertemplate="critical<br>s = %{x:.2f} km<br>Vrms = %{y:.3f} g<extra></extra>")
    fig.update_layout(title="Vrms le long de la ligne : profil habituel et tronçons critical", xaxis_title="abscisse le long de l'axe (km)",
                      yaxis_title="Vrms (g)", template="plotly_white", height=460, hovermode="x unified",
                      legend=dict(orientation="h", y=1.08, x=0), yaxis=dict(gridcolor=GRID, rangemode="tozero"))
    return fig


def figure_pass_heatmap(seg: pd.DataFrame) -> go.Figure:
    """Carte de chaleur : une ligne par passage (ordre chronologique), une colonne par 100 m ; plus fonce = plus de vibration.
    Une bande verticale foncee = un lieu qui secoue a chaque passage ; une ligne foncee = un passage anormal."""
    s = config.SENSORS[0]
    ok = _bins(seg)
    Z = ok.pivot_table(index="pass_id", columns="bin", values=f"vrms_{s}", aggfunc="median").sort_index()
    dire = ok.groupby("pass_id").direction.first().reindex(Z.index)
    lab = [f"{p} · {'→' if d == 'eastbound' else '←'}" for p, d in zip(Z.index, dire)]
    cap = float(np.nanquantile(Z.values, 0.98))
    fig = go.Figure(go.Heatmap(z=Z.values, x=Z.columns, y=lab, colorscale=BLUES, zmin=0, zmax=cap, xgap=0, ygap=1,
                               colorbar=dict(title="Vrms (g)", thickness=12),
                               hovertemplate="passage %{y}<br>s = %{x:.1f} km<br>Vrms = %{z:.3f} g<extra></extra>"))
    fig.update_layout(title="Vrms par passage et par position",
                      xaxis_title="abscisse le long de l'axe (km)", yaxis_title="passage", template="plotly_white", height=620,
                      yaxis=dict(type="category", autorange="reversed", tickfont=dict(size=9)))
    return fig


def figure_top_locations() -> go.Figure:
    """Les 20 lieux les plus signales, en barres classees (une teinte), au lieu d'un tableau : on voit tout de suite l'ordre de gravite."""
    t = pd.read_csv(config.FEATURES / "top20_flagged_locations.csv").sort_values(["n_flagged", "n_critical"], ascending=True)   # barre la plus longue en haut
    lab = [f"#{i}  ({la:.4f}, {lo:.4f})" for i, la, lo in zip(t.location_id, t.lat, t.lon)]
    fig = go.Figure()
    fig.add_bar(y=lab, x=t.n_flagged - t.n_critical, orientation="h", name="watch", marker_color="#9bd9bb",
                customdata=np.c_[t.n_passes, t.n_trips, t.vrms1_max], hovertemplate="%{y}<br>watch : %{x}<br>%{customdata[0]} passages, %{customdata[1]} trajets<br>Vrms max %{customdata[2]:.2f} g<extra></extra>")
    fig.add_bar(y=lab, x=t.n_critical, orientation="h", name="critical", marker_color=CRIT,
                customdata=np.c_[t.n_passes, t.n_trips, t.vrms1_max], hovertemplate="%{y}<br>critical : %{x}<br>%{customdata[0]} passages, %{customdata[1]} trajets<br>Vrms max %{customdata[2]:.2f} g<extra></extra>")
    fig.update_layout(barmode="stack", title="Les 20 lieux les plus signalés", xaxis_title="tronçons signalés",
                      template="plotly_white", height=620, legend=dict(orientation="h", y=1.07, x=0), margin=dict(l=190))
    return fig


def figure_vrms_vs_speed(seg: pd.DataFrame) -> go.Figure:
    """Vrms médian par tranche de vitesse (10 km/h), un trait par trajet (= capteur) ; menu = capteur."""
    d = seg[seg.quality.eq("ok") & seg.speed_mean.ge(10)]
    fig, buttons = go.Figure(), []
    n_trips = d.trip.nunique()
    for k, s in enumerate(config.SENSORS):
        for t, g in d.groupby("trip"):
            m = g.groupby("speed_bin")[f"vrms_{s}"].median()
            fig.add_scatter(x=m.index, y=m.values, mode="lines+markers", name=t, legendgroup=t, visible=k == 0,
                            line=dict(color=TRIP_COLORS.get(t)), showlegend=k == 0)
    for k, s in enumerate(config.SENSORS):
        vis = [j == k for j in range(len(config.SENSORS)) for _ in range(n_trips)]
        buttons.append(dict(label=f"capteur {s[1]}", method="update", args=[{"visible": vis}, {"yaxis.title": f"Vrms médian {s} (g)"}]))
    fig.update_layout(title="Vrms médian en fonction de la vitesse", xaxis_title="vitesse (km/h)", yaxis_title="Vrms médian s1 (g)",
                      updatemenus=[dict(type="buttons", direction="right", x=0, y=1.15, buttons=buttons)], template="plotly_white", height=420)
    return fig


def figure_anomaly_hist(seg: pd.DataFrame) -> go.Figure:
    """Distribution du score z robuste (seuils watch 4 et critical 6)."""
    fig = go.Figure()
    for s, c in (("s1", "#02a65a"),):
        fig.add_histogram(x=seg[f"z_{s}"].clip(-8, 14).dropna(), name=f"capteur {s[1]}", opacity=0.6, nbinsx=90, marker_color=c)
    for z, name, col in ((4, "watch", "#0078a8"), (6, "critical", "#e92c76")):
        fig.add_vline(x=z, line_dash="dash", line_color=col, annotation_text=name)
    fig.update_layout(barmode="overlay", title="Score d'anomalie z (robuste), tous trajets", xaxis_title="z", yaxis_title="nombre de tronçons",
                      yaxis_type="log", template="plotly_white", height=400)
    return fig


def figure_pred_vs_measured(model="stat_rec", sensor="s1", split="test") -> go.Figure:
    """Vrms mesuré vs prédit par la référence statistique, passages de test (les 2 derniers de chaque jour) ; le modèle IA est tracé à côté."""
    p = pd.read_csv(config.RESULTS / "predictions_stats.csv").query("model == @model and sensor == @sensor and split == @split").dropna(subset=["vrms_pred"])
    lim = float(p.vrms_measured.quantile(0.995))
    panels = [(model, p)]
    ai_file = config.RESULTS / "predictions.csv"
    if ai_file.exists():
        panels.append(("ai_gbm (IA)", pd.read_csv(ai_file).query("sensor == @sensor and split == @split").dropna(subset=["vrms_pred"])))
    from plotly.subplots import make_subplots
    fig = make_subplots(rows=1, cols=len(panels), shared_yaxes=True, horizontal_spacing=0.05,
                        subplot_titles=[f"{n}  (R² = {1 - ((d.vrms_measured - d.vrms_pred) ** 2).sum() / ((d.vrms_measured - d.vrms_measured.mean()) ** 2).sum():.2f})" for n, d in panels])
    for i, (n, d) in enumerate(panels, 1):    # deux panneaux cote a cote : un nuage superpose cachait l'un des deux
        fig.add_histogram2d(x=d.vrms_measured.clip(0, lim), y=d.vrms_pred.clip(0, lim), nbinsx=45, nbinsy=45, colorscale=BLUES, showscale=i == len(panels),
                            colorbar=dict(title="tronçons", thickness=12), hovertemplate="mesuré %{x:.3f}<br>prédit %{y:.3f}<br>%{z} tronçons<extra></extra>", row=1, col=i)
        fig.add_scatter(x=[0, lim], y=[0, lim], mode="lines", line=dict(color=INK, dash="dash", width=1), showlegend=False, hoverinfo="skip", row=1, col=i)
        fig.update_xaxes(title_text="Vrms mesuré (g)", range=[0, lim], row=1, col=i)
    fig.update_yaxes(title_text="Vrms prédit (g)", range=[0, lim], row=1, col=1)
    fig.update_layout(title=f"Mesuré vs prédit (test)",
                      template="plotly_white", height=480)
    return fig


def figure_scores() -> go.Figure:
    """R2 de chaque modele sur validation et test final (tableau commun) ; la couverture est dans l'info-bulle."""
    f = config.RESULTS / "cv_metrics.csv"
    t = pd.read_csv(f).query("held_out_pass == 'ALL' and model in ['stat_bin', 'stat_loc', 'stat_final', 'stat_rec', 'ai_gbm']")
    fig = go.Figure()
    for split, col in (("validation", "#9bd9bb"), ("test", "#0b6b45")):
        for s in config.SENSORS:
            q = t[(t.split == split) & (t.sensor == s)]
            fig.add_bar(x=[f"{m} ({s})" for m in q.model], y=q.r2, name=f"{split}", marker_color=col, showlegend=s == "s1",
                        customdata=q.coverage, hovertemplate="%{x}<br>R² %{y:.3f}<br>couverture %{customdata:.0%}")
    fig.update_layout(barmode="group", title="R² par modèle", yaxis_title="R²", template="plotly_white", height=420)
    return fig


def figure_top20() -> go.Figure:
    t = pd.read_csv(config.FEATURES / "top20_flagged_locations.csv")
    cols = ["location_id", "lat", "lon", "n_critical", "n_flagged", "n_passes", "n_trips", "z1_max", "peak1_max", "speed"]
    fig = go.Figure(go.Table(header=dict(values=cols, fill_color="#eeeeee", align="left"),
                             cells=dict(values=[t[c].round(4) if t[c].dtype.kind == "f" else t[c] for c in cols], align="left")))
    fig.update_layout(title="Les 20 lieux signalés : valeurs exactes", height=620, margin=dict(t=60))
    return fig


def show(fig, first=[True]):
    """Affiche une figure dans le notebook sans internet (plotly.js embarque une seule fois, y compris dans l'export HTML)."""
    from IPython.display import HTML, display
    display(HTML(fig.to_html(full_html=False, include_plotlyjs=first[0] or False)))
    first[0] = False


def all_figures() -> dict:
    seg = load()
    return {"vrms_along_line": figure_vrms_along_line(seg), "pass_heatmap": figure_pass_heatmap(seg), "vrms_vs_speed": figure_vrms_vs_speed(seg),
            "anomaly_hist": figure_anomaly_hist(seg), "pred_vs_measured": figure_pred_vs_measured(), "top_locations": figure_top_locations(),
            "top20": figure_top20(),
            **({"scores": figure_scores()} if (config.RESULTS / "cv_metrics.csv").exists() else {})}


SKIP_EXTRA = {1, 2, 5}      # deja presents plus haut dans la page (courbe + bande, carte de chaleur, barres des lieux)


def extra_figures() -> list:
    """Graphiques supplementaires numerotes (app/charts_extra.py) : [(numero, titre, figure)]. Une option en echec n'arrete pas la page."""
    from app import charts_extra as X
    out = []
    for n, title, _, fn in X.OPTIONS:
        if n in SKIP_EXTRA:
            continue
        try:
            out.append((n, title, fn()))
        except Exception as e:
            print(f"graphique #{n} ignore : {type(e).__name__} : {e}")
    return out


def main():
    figs = all_figures()
    body = "\n".join(f.to_html(full_html=False, include_plotlyjs=False, div_id=name) for name, f in figs.items())
    body += "\n<h2 style='color:#3e5959;margin-top:50px'>Graphiques complémentaires</h2>\n" + "\n".join(
        f"<h3 style='color:#3e5959'>#{n} {t}</h3>" + f.to_html(full_html=False, include_plotlyjs=False, div_id=f"extra{n}") for n, t, f in extra_figures())
    OUT.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Métro de Pau : graphiques</title>"
                   f"<style>h1{{color:#3e5959}}</style>"
                   f"<script>{get_plotlyjs()}</script></head><body style='font-family:sans-serif;max-width:1100px;margin:auto'>"
                   f"<h1>Métro de Pau : vibrations et chocs</h1>{body}</body></html>", encoding="utf-8")
    print(OUT, f"{OUT.stat().st_size / 1e6:.1f} Mo")


if __name__ == "__main__":
    main()

