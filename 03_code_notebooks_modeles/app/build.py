"""Carte interactive des zones vibratoires.   python -m app.build   ->   app/vibration_map.html

Couches (menu en haut a droite) : Vrms capteur 1 (mediane par lieu), pic de choc capteur 1 (max), indice relatif
de dommage (somme), anomalies CRITICAL et WATCH, troncons suspect/bad (gris), et un calque par passage.
Un trait = un lieu de 20 m dans un sens de circulation ; les deux sens sont decales de 4 m pour rester visibles.
Survol : valeurs du lieu. Clic sur un marqueur d'anomalie : detail. Seuils de couleur = quantiles des lieux ok (legende).
"""
import html
import json
from pathlib import Path

import folium
import numpy as np
import pandas as pd
from folium.plugins import Fullscreen

from src import config

OUT = Path(__file__).resolve().parent / "vibration_map.html"
COLORS = ["#fee08b", "#fdae61", "#f46d43", "#d53e4f", "#9e0142"]      # sequentiel, du plus faible au plus fort
GREY, RED, ORANGE = "#9e9e9e", "#d00000", "#f28e2b"
QUANTILES = [0.5, 0.75, 0.9, 0.97]
OFFSET_M, M_PER_DEG = 4.0, 111320.0

LAYERS = [("vrms_s1", "Vrms capteur 1, médiane par lieu (g)", "g", True), ("peak_s1", "Pic de choc capteur 1, max par lieu (g)", "g", False),
          ("damage", "Indice relatif de dommage (somme par lieu)", "", False)]


def color(v, edges):
    return GREY if not np.isfinite(v) else COLORS[int(np.searchsorted(edges, v, side="right"))]


def places(seg: pd.DataFrame) -> pd.DataFrame:
    """Un enregistrement par lieu (un sens de circulation) : geometrie moyenne et statistiques sur les troncons ok."""
    ok = seg[seg.quality.eq("ok") & seg.location_id.notna()]
    g = ok.assign(sin_h=np.sin(np.radians(ok.heading_deg)), cos_h=np.cos(np.radians(ok.heading_deg))).groupby("location_id")
    P = g.agg(sin_h=("sin_h", "mean"), cos_h=("cos_h", "mean"), lat0=("lat_start", "mean"), lon0=("lon_start", "mean"), lat1=("lat_end", "mean"), lon1=("lon_end", "mean"),
              n_trips=("trip", "nunique"), n_passes=("pass_id", lambda x: x[x >= 0].nunique()), vrms_s1=("vrms_s1", "median"),
              peak_s1=("peak_s1", "max"), speed=("speed_mean", "mean"), damage=("damage_index_s1", "sum"),
              n_watch=("stat_level", lambda x: int((x >= 1).sum())), n_crit=("stat_level", lambda x: int((x == 2).sum())))
    P["heading"] = (np.degrees(np.arctan2(P.sin_h, P.cos_h)) + 360) % 360                 # cap moyen (moyenne circulaire)
    P["direction"] = np.where(P.sin_h > 0, "vers l'est", "vers l'ouest")
    return P.reset_index()


def line(lat0, lon0, lat1, lon1, heading, col, tip, weight=6, opacity=.9):
    h, lat = np.radians(heading + 90.0), (lat0 + lat1) / 2                  # decalage a droite du sens de marche
    dlat, dlon = OFFSET_M * np.cos(h) / M_PER_DEG, OFFSET_M * np.sin(h) / (M_PER_DEG * np.cos(np.radians(lat)))
    return {"type": "Feature", "properties": {"color": col, "weight": weight, "opacity": opacity, "tip": html.escape(tip)},
            "geometry": {"type": "LineString", "coordinates": [[lon0 + dlon, lat0 + dlat], [lon1 + dlon, lat1 + dlat]]}}


def add_lines(m, name, feats, show=False):
    fg = folium.FeatureGroup(name=name, show=show).add_to(m)
    folium.GeoJson({"type": "FeatureCollection", "features": feats},
                   style_function=lambda f: {k: f["properties"][k] for k in ("color", "weight", "opacity")},
                   tooltip=folium.GeoJsonTooltip(fields=["tip"], aliases=[""], labels=False, sticky=True)).add_to(fg)


def add_markers(m, df, col, radius, name, show):
    fg = folium.FeatureGroup(name=name, show=show).add_to(m)
    for r in df.itertuples():
        level = "CRITICAL" if r.stat_level == 2 else "watch"
        popup = (f"<b>{level.upper()}</b> &ndash; {r.trip}<br>Passage {r.pass_id} ({r.direction}), tron&ccedil;on {r.segment_id}, lieu {int(r.location_id)}<br>"
                 f"Vitesse {r.speed_mean:.0f} km/h<br>z capteur 1 = {r.z_s1:.1f}<br>"
                 f"Vrms s1 {r.vrms_s1:.3f} g (attendu {r.stat_expected_vrms_s1:.3f})<br>Pic s1 {r.peak_s1:.2f} g")
        folium.CircleMarker([r.lat, r.lon], radius=radius, color="#222" if col == RED else col, weight=1.5 if col == RED else 0,
                            fill=True, fill_color=col, fill_opacity=.85 if col == RED else .55,
                            tooltip=f"{level} | passage {r.pass_id} | {r.trip} | z {r.z_s1:.1f}",
                            popup=folium.Popup(popup, max_width=320)).add_to(fg)


def panel(css, title, body):
    """Panneau flottant repliable (utile sur petit ecran)."""
    return folium.Element(f'<details open style="position:fixed;{css};z-index:9999;background:rgba(255,255,255,.95);padding:6px 12px;border-radius:6px;'
                          f'box-shadow:0 1px 6px rgba(0,0,0,.35);font:12px/1.4 Arial;"><summary style="cursor:pointer;font-weight:bold">{title}</summary>{body}</details>')


def legend(edges):
    def swatches(e, unit):
        labels = [f"&le; {e[0]:.2f}", *(f"{a:.2f} &ndash; {b:.2f}" for a, b in zip(e, e[1:])), f"&gt; {e[-1]:.2f}"]
        return "".join(f'<div><span style="background:{c};width:26px;height:9px;display:inline-block;margin-right:6px"></span>{l} {unit}</div>' for c, l in zip(COLORS, labels))
    parts = [f"<div style='margin-top:4px'><u>{name}</u><br>{swatches(edges[key], unit)}</div>" for key, name, unit, _ in LAYERS]
    return ("".join(parts) +
            f"<div style='margin-top:6px;border-top:1px solid #ddd;padding-top:5px'><span style='background:{GREY};width:26px;height:9px;display:inline-block;margin-right:6px'></span>"
            "Tron&ccedil;on suspect / bad (pas de valeur fiable)<br>"
            f"<span style='color:{RED};font-size:15px'>&#9679;</span> <b>Critical</b> : z &gt; 6 (ou z &gt; 4 sur 2 tron&ccedil;ons de suite) <i>et</i> confirm&eacute; par un autre enregistreur, m&ecirc;me lieu et m&ecirc;me passage<br>"
            f"<span style='color:{ORANGE};font-size:15px'>&#9679;</span> Watch : z &gt; 4 (ou z &gt; 3 sur 2 tron&ccedil;ons de suite)</div>"
            "<div style='margin-top:4px;color:#555'>Seuils de couleur = quantiles 50, 75, 90, 97 % des lieux (tron&ccedil;ons ok).</div>")


def build(out: Path = OUT) -> Path:
    seg = pd.read_csv(config.FEATURES / "segments_features.csv")
    passes = pd.read_csv(config.PROCESSED / "passes.csv").set_index("pass_id")
    P = places(seg)
    edges = {k: [float(P[k].dropna().quantile(q)) for q in QUANTILES] for k, *_ in LAYERS}

    m = folium.Map(location=[seg.lat.median(), seg.lon.median()], zoom_start=13, tiles=None, control_scale=True, prefer_canvas=True)
    # Fonds de carte : OpenStreetMap refuse les pages ouvertes depuis un fichier local (erreur 403 "Access blocked", pas de Referer).
    # Fonds par defaut = Esri (acceptes), OpenStreetMap reste disponible quand la carte est servie par http(s).
    folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}", attr="Esri",
                     name="Plan (Esri)").add_to(m)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap (si la carte est servie par http)", show=False).add_to(m)
    folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", attr="Esri",
                     name="Satellite (Esri)", show=False).add_to(m)

    def tip(r):
        return (f"Lieu {int(r.location_id)} ({r.direction}) | {r.n_passes} passages, {r.n_trips} capteurs | vitesse {r.speed:.0f} km/h | "
                f"Vrms s1 {r.vrms_s1:.3f} g | pic s1 {r.peak_s1:.2f} g | dommage {r.damage:.2f} | watch {r.n_watch}, critical {r.n_crit}")

    geom = lambda r: (r.lat0, r.lon0, r.lat1, r.lon1, r.heading)
    for key, name, _, show in LAYERS:
        add_lines(m, name, [line(*geom(r), color(getattr(r, key), edges[key]), tip(r)) for r in P.itertuples()], show)

    bad = seg[seg.quality.ne("ok") & (seg.pass_id >= 0)]
    add_lines(m, "Tronçons suspect / bad (gris)", [
        line(r.lat_start, r.lon_start, r.lat_end, r.lon_end, r.heading_deg, GREY, f"{r.trip} | tronçon {r.segment_id} | passage {r.pass_id} | {r.quality} : {r.quality_reasons}", 4, .7)
        for r in bad.itertuples()])
    add_markers(m, seg[seg.stat_level.eq(1)], ORANGE, 4, "Anomalies WATCH (orange)", False)
    add_markers(m, seg[seg.stat_level.eq(2)], RED, 8, "Anomalies CRITICAL (rouge)", True)

    # un calque par passage : Vrms capteur 1 median par lieu dans ce passage, memes seuils de couleur
    ok, meta = seg[seg.quality.eq("ok") & (seg.pass_id >= 0)], P.set_index("location_id")
    for p, d in passes.iterrows():
        v = ok[ok.pass_id == p].groupby("location_id").agg(v=("vrms_s1", "median"), n=("trip", "size"))
        feats = [line(*geom(meta.loc[loc]), color(r.v, edges["vrms_s1"]), f"Passage {p} ({d.direction}, {d.start_utc[11:16]} UTC) | lieu {int(loc)} | Vrms s1 {r.v:.3f} g ({r.n} capteurs)")
                 for loc, r in v.iterrows() if loc in meta.index]
        add_lines(m, f"Passage {p} – {d.direction}, {d.start_utc[:10]} {d.start_utc[11:16]} UTC (Vrms s1)", feats)

    folium.LayerControl(collapsed=False, position="topright").add_to(m)
    Fullscreen().add_to(m)
    n_w, n_c = int(seg.stat_level.eq(1).sum()), int(seg.stat_level.eq(2).sum())
    m.get_root().html.add_child(panel("bottom:18px;left:12px;max-width:330px;max-height:60vh;overflow:auto", "L&eacute;gende (couleur = niveau du lieu)", legend(edges)))
    info = (f"(Alstom / IA PAU 2026, &eacute;quipe VORTEX)<br>"
            f"{len(seg)} tron&ccedil;ons &middot; {len(P)} lieux mesur&eacute;s &middot; <b>{n_w}</b> en watch &middot; <b style='color:{RED}'>{n_c}</b> critical (tron&ccedil;ons).<br>"
            "<span style='color:#555'>Capteur 1 uniquement (l'acc&eacute;l&eacute;rom&egrave;tre 2 n'est pas utilis&eacute;). Un lieu confirm&eacute; "
            "par plusieurs enregistreurs est un &eacute;v&eacute;nement probable, <u>pas une preuve de d&eacute;faut</u>. Le dommage est un indice relatif, pas une dur&eacute;e de vie.</span>")
    m.get_root().html.add_child(panel("top:10px;left:56px;max-width:430px", "M&eacute;tro de Pau &ndash; vibrations par tron&ccedil;on de 20 m", info))
    m.fit_bounds([[seg.lat.min(), seg.lon.min()], [seg.lat.max(), seg.lon.max()]])
    m.save(str(out))
    (out.parent / "map_thresholds.json").write_text(json.dumps(edges, indent=2))
    return out


if __name__ == "__main__":
    p = build()
    print(p, f"{p.stat().st_size / 1e6:.1f} Mo")
