# -*- coding: utf-8 -*-
"""Nettoyage et pretraitement des CSV vibratoires du metro de Pau. Lance par src/cleaning/run.py.

Valable pour tout CSV du meme format (sep ';', 200 Hz). Aucun parametre n'est propre a un fichier ; tous sont dans Config.
Chaque etape compte les lignes corrigees ou supprimees dans le rapport (dict `rep`).
  1 tri par temps, doublons de temps        6 limites physiques + saturation des accelerometres
  2 date reelle (le champ time = epoch)     7 passe-haut Butterworth zero-phase par sous-bloc (retire la gravite)
  3 GPS : vitesse, altitude, sauts, 10 Hz   8 arrets (vitesse lissee < stop_kmh)
  4 blocs (trou > 1 s) et sous-blocs        9 distance cumulee (haversine) puis troncons de 20 m
  5 grille reguliere a 200 Hz               10 RMS x/y/z, Vrms, pic, crete, qualite par troncon
Pourquoi chaque choix : 02_methodologie/methodes.md.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.signal import butter, sosfiltfilt

EARTH_R = 6371008.8  # m

# capteur -> colonnes d'acceleration (en g). Capteur 2 (accx2...) : instrumente mais non utilise (reponse d'Alstom), ignore.
SENSORS = {
    "s1": ("accx1", "accy1", "accz1"),
}


UNUSED_COLUMNS = ("accx2", "accy2", "accz2")      # accelerometre 2 : instrumente mais pas utilise (reponse d'Alstom)


@dataclass
class Config:
    sep: str = ";"
    segment_m: float = 20.0           # longueur des troncons
    block_gap_s: float = 1.0          # trou > 1 s -> nouveau bloc (trajet discontinu)
    max_interp_gap_s: float = 0.1     # on ne comble que les trous <= 0.1 s
    max_speed_kmh: float = 100.0      # au-dela -> aberrant (la speed est en km/h, verifie vs GPS)
    gps_jump_m: float = 15.0          # ecart a la mediane glissante -> saut GPS
    gps_median_updates: int = 11      # fenetre (en mises a jour GPS, ~1 s)
    alt_range: tuple = (0.0, 600.0)
    acc_limit_g: float = 10.0         # |acc| > limite -> physiquement impossible
    hp_cutoff_hz: float = 0.5         # passe-haut anti-gravite
    hp_order: int = 4
    edge_s: float = 1.0               # transitoire de filtre aux bords de sous-bloc (flag)
    min_filter_s: float = 2.0         # sous-bloc plus court -> pas de filtrage (NaN)
    stop_kmh: float = 1.0             # vitesse lissee < seuil -> arret
    window_s: float = 1.0             # fenetre glissante du Vrms par axe (cible du modele IA)
    window_step_s: float = 0.5        # pas de glissement
    min_seg_samples: int = 40         # moins -> troncon 'bad'
    min_coverage: float = 0.5
    suspect_frac_interp: float = 0.10
    suspect_frac_edge: float = 0.20


@dataclass
class Result:
    segments: pd.DataFrame
    stops: pd.DataFrame
    samples: pd.DataFrame
    report: dict
    windows: pd.DataFrame | None = None


# --------------------------------------------------------------------------- utils
def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi, dl = p2 - p1, np.radians(lon2) - np.radians(lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * EARTH_R * np.arcsin(np.sqrt(a))


def _local_xy(lat, lon):
    lat0 = np.nanmean(lat)
    x = np.radians(lon - np.nanmean(lon)) * EARTH_R * np.cos(np.radians(lat0))
    y = np.radians(lat - lat0) * EARTH_R
    return x, y


def _interp_nan(t, y):
    """Interpolation lineaire des NaN sur l'axe t ; retourne (y_rempli, nb_remplis)."""
    y = np.asarray(y, float)
    bad = ~np.isfinite(y)
    if bad.all() or not bad.any():
        return y, 0
    out = y.copy()
    out[bad] = np.interp(t[bad], t[~bad], y[~bad])
    return out, int(bad.sum())


# --------------------------------------------------------------------------- 1-3 load
def load_csv(path, cfg: Config = Config()) -> pd.DataFrame:
    from src.cleaning.schema import normalise_columns, validate_input
    df = pd.read_csv(path, sep=cfg.sep)
    df = normalise_columns(df, path)          # alias de colonnes (src/config.py)
    validate_input(df, path)                  # echec precoce, message clair
    return df.drop(columns=[c for c in df.columns if c in UNUSED_COLUMNS])      # capteur 2 : jamais exploite


def sort_and_dedupe(df: pd.DataFrame, rep: dict) -> pd.DataFrame:
    n0 = len(df)
    dt = np.diff(df["time"].to_numpy())
    rep["rows_raw"] = n0
    rep["backward_time_jumps"] = int((dt < 0).sum())
    df = df.sort_values("time", kind="stable").reset_index(drop=True)
    dup_time = df["time"].duplicated(keep="first")
    rep["rows_dropped_duplicate_time"] = int(dup_time.sum())
    rep["rows_exact_duplicates"] = int(df.duplicated().sum())
    df = df.loc[~dup_time].reset_index(drop=True)
    if "error" in df.columns:
        rep["rows_error_flag_nonzero"] = int((df["error"] != 0).sum())  # signale, pas supprime
    return df


def check_date(df: pd.DataFrame, rep: dict):
    t0, t1 = float(df["time"].iloc[0]), float(df["time"].iloc[-1])
    rep["time_start_utc"] = pd.to_datetime(t0, unit="s").isoformat()
    rep["time_end_utc"] = pd.to_datetime(t1, unit="s").isoformat()
    rep["duration_s"] = round(t1 - t0, 1)
    rep["date_note"] = ("La date du nom de fichier n'est pas fiable (1970-01-01 ou 2026-08-25 selon le fichier) ; "
                        "la date reelle est celle du champ 'time' (epoch UNIX, UTC) ci-dessus.")


# --------------------------------------------------------------------------- 4 GPS
def clean_gps(df: pd.DataFrame, cfg: Config, rep: dict):
    """Retourne df (speed, altitude nettoyees) et (tu, lat_u, lon_u) = mises a jour GPS valides."""
    t = df["time"].to_numpy()
    # --- speed (km/h) : limites physiques puis interpolation
    sp = df["speed"].to_numpy(float).copy()
    bad = ~np.isfinite(sp) | (sp < 0) | (sp > cfg.max_speed_kmh)
    rep["speed_outliers_nulled"] = int(bad.sum())
    rep["speed_max_before"] = float(np.nanmax(sp))
    sp[bad] = np.nan
    sp, _ = _interp_nan(t, sp)
    df["speed"] = sp
    rep["speed_max_after"] = float(np.nanmax(sp))
    # --- altitude
    alt = df["altitude"].to_numpy(float).copy()
    bad = ~np.isfinite(alt) | (alt < cfg.alt_range[0]) | (alt > cfg.alt_range[1])
    rep["altitude_missing_or_out_of_range"] = int(bad.sum())
    alt[bad] = np.nan
    df["altitude"], _ = _interp_nan(t, alt)
    # --- positions : le GPS ne se met a jour que ~10 Hz, on garde uniquement les mises a jour
    lat, lon = df["latitude"].to_numpy(float), df["longitude"].to_numpy(float)
    upd = np.ones(len(df), bool)
    upd[1:] = (lat[1:] != lat[:-1]) | (lon[1:] != lon[:-1])
    ok = np.isfinite(lat) & np.isfinite(lon) & (np.abs(lat) <= 90) & (np.abs(lon) <= 180)
    upd &= ok
    tu, la, lo = t[upd], lat[upd], lon[upd]
    rep["gps_distinct_positions"] = int(len(tu))
    rep["gps_update_rate_hz_median"] = float(1 / np.median(np.diff(tu))) if len(tu) > 2 else None
    # saut GPS : ecart (m) a la mediane glissante (equivalent Hampel a seuil physique)
    x, y = _local_xy(la, lo)
    k = cfg.gps_median_updates
    dev = np.hypot(x - median_filter(x, size=k, mode="nearest"), y - median_filter(y, size=k, mode="nearest"))
    jump = dev > cfg.gps_jump_m
    rep["gps_jumps_removed"] = int(jump.sum())
    tu, la, lo = tu[~jump], la[~jump], lo[~jump]
    # temps strictement croissants pour np.interp
    keep = np.concatenate([[True], np.diff(tu) > 0])
    return df, tu[keep], la[keep], lo[keep]


# --------------------------------------------------------------------------- 5 blocs / grille
def split_and_resample(df: pd.DataFrame, cfg: Config, rep: dict):
    t = df["time"].to_numpy()
    dt = np.diff(t)
    fs = float(round(1.0 / float(np.median(dt))))
    rep["fs_hz"] = fs
    block_break = dt > cfg.block_gap_s
    hole_break = dt > cfg.max_interp_gap_s
    rep["gaps_over_0.1s"] = int(hole_break.sum())
    rep["gaps_over_1s"] = int(block_break.sum())
    rep["largest_gap_s"] = float(dt.max()) if len(dt) else 0.0
    rep["gaps_0.1_to_1s_not_interpolated"] = int((hole_break & ~block_break).sum())
    rep["small_gaps_filled_by_interpolation"] = int(((dt > 1.5 / fs) & ~hole_break).sum())
    fid = np.concatenate([[0], np.cumsum(hole_break)])          # sous-bloc de filtrage
    bid = np.concatenate([[0], np.cumsum(block_break)])         # bloc (trajet continu)
    num_cols = [c for c in df.columns if c != "sync_point" and pd.api.types.is_numeric_dtype(df[c])]
    parts, inserted = [], 0
    for f in np.unique(fid):
        m = fid == f
        tt = t[m]
        n = int(round((tt[-1] - tt[0]) * fs)) + 1
        grid = tt[0] + np.arange(n) / fs
        d = {"time": grid, "filt_id": np.full(n, f), "block_id": np.full(n, bid[m][0])}
        sub = df.loc[m]
        for c in num_cols:
            if c != "time":
                d[c] = np.interp(grid, tt, sub[c].to_numpy(float))
        # ligne synthetique si aucun echantillon d'origine a moins de 0.51 periode
        if len(tt) > 1:
            i = np.clip(np.searchsorted(tt, grid), 1, len(tt) - 1)
            near = np.minimum(np.abs(tt[i] - grid), np.abs(tt[i - 1] - grid))
        else:
            near = np.zeros(n)
        d["is_interp"] = near > 0.51 / fs
        inserted += int(d["is_interp"].sum())
        parts.append(pd.DataFrame(d))
    out = pd.concat(parts, ignore_index=True)
    rep["rows_inserted_interpolated"] = inserted
    rep["rows_after_resampling"] = int(len(out))
    rep["n_blocks"] = int(bid[-1] + 1)
    rep["n_filter_subblocks"] = int(fid[-1] + 1)
    return out, fs


# --------------------------------------------------------------------------- 6-7 accelerometres
def clean_and_filter_acc(g: pd.DataFrame, fs: float, cfg: Config, rep: dict):
    sos = butter(cfg.hp_order, cfg.hp_cutoff_hz, btype="highpass", fs=fs, output="sos")
    min_len = max(int(cfg.min_filter_s * fs), 3 * (2 * sos.shape[0] + 1) + 1)
    n_e = int(cfg.edge_s * fs)
    groups = g.groupby("filt_id").indices
    edge = np.zeros(len(g), bool)
    for idx in groups.values():
        edge[idx[:n_e]] = True
        edge[idx[-n_e:]] = True
    g["is_edge"] = edge
    sat_all = np.zeros(len(g), bool)
    tt = g["time"].to_numpy()
    for s, cols in SENSORS.items():
        if cols[0] not in g.columns:
            continue
        nlim = 0
        for c in cols:                                  # limites physiques
            v = g[c].to_numpy(float).copy()
            bad = ~np.isfinite(v) | (np.abs(v) > cfg.acc_limit_g)
            nlim += int(bad.sum())
            if bad.any():
                v[bad] = np.nan
                g[c], _ = _interp_nan(tt, v)
        rep[f"{s}_samples_over_physical_limit"] = nlim
        sat, info = np.zeros(len(g), bool), {}          # saturation : plateau a la valeur extreme
        for c in cols:
            v = g[c].to_numpy(float)
            lim = np.nanmax(np.abs(v))
            hit = np.abs(v) >= lim - 1e-9
            info[c] = {"abs_max_g": round(float(lim), 4), "n_samples_at_max": int(hit.sum())}
            if hit.sum() >= 3:
                sat |= hit
        sat_all |= sat
        rep[f"{s}_saturation_check"] = info
        rep[f"{s}_samples_flagged_saturated"] = int(sat.sum())
        for c in cols:                                  # passe-haut par sous-bloc
            out = np.full(len(g), np.nan)
            v = g[c].to_numpy(float)
            for idx in groups.values():
                if len(idx) >= min_len:
                    out[idx] = sosfiltfilt(sos, v[idx])
            g[c + "_hp"] = out
        rep[f"{s}_rows_not_filtered_short_subblock"] = int(np.isnan(g[cols[0] + "_hp"]).sum())
    g["is_sat"] = sat_all
    return g


# --------------------------------------------------------------------------- 4/8/9 position, arrets, distance
def add_position_and_distance(g, tu, la, lo, fs, cfg, rep):
    t = g["time"].to_numpy()
    g["lat"] = np.interp(t, tu, la)
    g["lon"] = np.interp(t, tu, lo)
    k = max(int(fs), 1)
    g["speed_s"] = uniform_filter1d(g["speed"].to_numpy(), size=k, mode="nearest")
    stop = g["speed_s"].to_numpy() < cfg.stop_kmh
    g["is_stop"] = stop
    step = np.zeros(len(g))
    step[1:] = haversine_m(g["lat"].to_numpy()[:-1], g["lon"].to_numpy()[:-1],
                           g["lat"].to_numpy()[1:], g["lon"].to_numpy()[1:])
    step[stop] = 0.0                                    # jitter GPS a l'arret -> pas de distance
    d = np.cumsum(step)
    g["dist_m"] = d
    # coherence de l'unite : speed (colonne) vs vitesse deduite de la distance GPS sur 2 s
    w = k
    v_gps = np.full(len(g), np.nan)
    if len(g) > 2 * w:
        v_gps[w:-w] = (d[2 * w:] - d[:-2 * w]) / (2 * w / fs)      # m/s
    sp = g["speed_s"].to_numpy()
    mv = np.isfinite(v_gps) & (sp > 10) & (v_gps > 1)
    rep["speed_col_over_gps_speed_ms_median"] = float(np.median(sp[mv] / v_gps[mv])) if mv.any() else None
    rep["speed_unit_hint"] = "~3.6 => la colonne speed est en km/h ; ~1 => m/s"
    rep["total_distance_km"] = round(float(d[-1]) / 1000, 3)
    rep["stop_rows"] = int(stop.sum())
    rep["stop_fraction"] = round(float(stop.mean()), 4)
    return g


# --------------------------------------------------------------------------- 10 troncons
def _rms(a):
    a = a[np.isfinite(a)]
    return float(np.sqrt(np.mean(a ** 2))) if a.size else np.nan


def build_segments(g: pd.DataFrame, fs: float, cfg: Config, rep: dict, trip: str) -> pd.DataFrame:
    run = g[~g["is_stop"]].copy()
    run["seg"] = np.floor(run["dist_m"] / cfg.segment_m).astype(int)
    rows = []
    for seg, d in run.groupby("seg", sort=True):
        n = len(d)
        t0, t1 = d["time"].iloc[0], d["time"].iloc[-1]
        r = {"trip": trip, "segment_id": int(seg), "dist_start_m": seg * cfg.segment_m,
             "t_start": t0, "t_end": t1, "duration_s": t1 - t0 + 1 / fs, "n_samples": n,
             "lat": d["lat"].mean(), "lon": d["lon"].mean(), "altitude": d["altitude"].mean(),
             "lat_start": d["lat"].iloc[0], "lon_start": d["lon"].iloc[0],
             "lat_end": d["lat"].iloc[-1], "lon_end": d["lon"].iloc[-1],
             "speed_mean": d["speed"].mean(), "speed_std": d["speed"].std(),
             "span_m": d["dist_m"].iloc[-1] - d["dist_m"].iloc[0],
             "block_id": int(d["block_id"].iloc[0]), "n_blocks_in_seg": int(d["block_id"].nunique())}
        dy = np.radians(r["lat_end"] - r["lat_start"])      # cap (deg, 0 = nord)
        dx = np.radians(r["lon_end"] - r["lon_start"]) * np.cos(np.radians(r["lat"]))
        r["heading_deg"] = float((np.degrees(np.arctan2(dx, dy)) + 360) % 360)
        usable = ~d["is_edge"].to_numpy()
        r["coverage"] = float(min(1.0, n / max(r["duration_s"] * fs, 1)))
        r["frac_interp"] = float(d["is_interp"].mean())
        r["frac_edge"] = float(d["is_edge"].mean())
        r["has_saturation"] = bool(d["is_sat"].any())
        r["has_gap"] = bool(r["coverage"] < 0.98 or r["n_blocks_in_seg"] > 1)
        for s, cols in SENSORS.items():
            if cols[0] + "_hp" not in d.columns:
                continue
            A = np.vstack([d[c + "_hp"].to_numpy() for c in cols]).T[usable]
            rx, ry, rz = (_rms(A[:, i]) for i in range(3))
            r[f"rms_x_{s}"], r[f"rms_y_{s}"], r[f"rms_z_{s}"] = rx, ry, rz
            vr = float(np.sqrt(rx ** 2 + ry ** 2 + rz ** 2)) if np.isfinite([rx, ry, rz]).all() else np.nan
            nrm = np.linalg.norm(A, axis=1)
            nrm = nrm[np.isfinite(nrm)]
            r[f"vrms_{s}"] = vr
            r[f"peak_{s}"] = float(nrm.max()) if nrm.size else np.nan
            r[f"crest_{s}"] = r[f"peak_{s}"] / vr if np.isfinite(vr) and vr > 0 else np.nan
        rows.append(r)
    seg = pd.DataFrame(rows)
    if seg.empty:
        return seg
    q, why = [], []
    for r in seg.itertuples():
        bad, sus = [], []
        if r.n_samples < cfg.min_seg_samples:
            bad.append("too_few_samples")
        if r.coverage < cfg.min_coverage:
            bad.append("low_coverage")
        if r.n_blocks_in_seg > 1:
            bad.append("spans_data_gap_>1s")
        if not np.isfinite(getattr(r, "vrms_s1", 0.0)):
            bad.append("no_filtered_signal")
        if r.span_m < 0.8 * cfg.segment_m:
            sus.append("partial_segment")
        if r.has_gap and "low_coverage" not in bad:
            sus.append("small_gap")
        if r.frac_interp > cfg.suspect_frac_interp:
            sus.append("interpolated_rows")
        if r.frac_edge > cfg.suspect_frac_edge:
            sus.append("filter_edge")
        if r.has_saturation:
            sus.append("saturation")
        q.append("bad" if bad else "suspect" if sus else "ok")
        why.append(";".join(bad + sus))
    seg["quality"], seg["quality_reasons"] = q, why
    rep["segments_total"] = int(len(seg))
    rep["segments_quality"] = seg["quality"].value_counts().to_dict()
    return seg


def build_windows(g: pd.DataFrame, fs: float, cfg: Config, rep: dict, trip: str) -> pd.DataFrame:
    """Fenetres GLISSANTES de 1 s (pas 0,5 s) sur le signal passe-haut du capteur 1 : RMS par axe (rms_x, rms_y, rms_z) puis
    Vrms = sqrt(rms_x^2 + rms_y^2 + rms_z^2). C'est la cible du modele IA (reponse d'Alstom). Une fenetre est 'ok' si elle est
    entierement en mouvement, dans un meme sous-bloc continu, sans bord de filtre, sans saturation et avec peu d'interpolation.
    seg_id = troncon de 20 m contenant le milieu de la fenetre (meme numerotation que build_segments) : sert a regrouper en troncons."""
    cols = SENSORS["s1"]
    W, step = int(round(cfg.window_s * fs)), int(round(cfg.window_step_s * fs))
    n = len(g)
    if n < W:
        return pd.DataFrame()
    A = np.vstack([g[c + "_hp"].to_numpy() for c in cols]).T
    fin = np.isfinite(A).all(axis=1)
    A0 = np.where(fin[:, None], A, 0.0)
    cs = np.vstack([np.zeros((1, 3)), np.cumsum(A0 ** 2, axis=0)])
    starts = np.arange(0, n - W + 1, step)
    ends = starts + W
    ms = (cs[ends] - cs[starts]) / W                                    # moyenne des carres par axe
    rms = np.sqrt(ms)

    def frac(mask):                                                      # part des echantillons de la fenetre pour lesquels mask est vrai
        c = np.concatenate([[0], np.cumsum(mask.astype(np.int64))])
        return (c[ends] - c[starts]) / W
    nrm = np.where(fin, np.linalg.norm(A0, axis=1), 0.0)
    from scipy.ndimage import maximum_filter1d
    peak = maximum_filter1d(nrm, size=W, mode="nearest")[starts + W // 2]
    filt, blk = g["filt_id"].to_numpy(), g["block_id"].to_numpy()
    same = (filt[starts] == filt[ends - 1]) & (blk[starts] == blk[ends - 1])
    mid = starts + W // 2
    sp, lat, lon, dist = (g[c].to_numpy() for c in ("speed", "lat", "lon", "dist_m"))
    csp = np.concatenate([[0], np.cumsum(sp)])
    dy = np.radians(lat[ends - 1] - lat[starts])
    dx = np.radians(lon[ends - 1] - lon[starts]) * np.cos(np.radians(lat[mid]))
    ok = (same & (frac(g["is_stop"].to_numpy()) == 0) & (frac(g["is_edge"].to_numpy()) == 0) & (frac(g["is_sat"].to_numpy()) == 0)
          & (frac(g["is_interp"].to_numpy()) <= cfg.suspect_frac_interp) & (frac(fin) == 1.0))
    out = pd.DataFrame({"trip": trip, "win_id": np.arange(len(starts)), "t_start": g["time"].to_numpy()[starts], "t_mid": g["time"].to_numpy()[mid],
                        "lat": lat[mid], "lon": lon[mid], "heading_deg": (np.degrees(np.arctan2(dx, dy)) + 360) % 360,
                        "speed_mean": (csp[ends] - csp[starts]) / W, "acc_long": (sp[ends - 1] - sp[starts]) / 3.6 / cfg.window_s,
                        "dist_m": dist[mid], "seg_id": np.floor(dist[mid] / cfg.segment_m).astype(int), "block_id": blk[mid],
                        "rms_x": rms[:, 0], "rms_y": rms[:, 1], "rms_z": rms[:, 2], "peak": peak})
    out["vrms"] = np.sqrt(out.rms_x ** 2 + out.rms_y ** 2 + out.rms_z ** 2)
    out["quality"] = np.where(ok, "ok", "bad")
    rep["windows_total"] = int(len(out))
    rep["windows_ok"] = int(ok.sum())
    return out


def build_stops(g: pd.DataFrame, fs: float, trip: str) -> pd.DataFrame:
    s = g["is_stop"].to_numpy()
    if not s.any():
        return pd.DataFrame()
    edges = np.flatnonzero(np.diff(np.concatenate([[0], s.astype(int), [0]])))
    rows = []
    for a, b in zip(edges[::2], edges[1::2]):
        d = g.iloc[a:b]
        r = {"trip": trip, "stop_id": len(rows), "t_start": d["time"].iloc[0], "t_end": d["time"].iloc[-1],
             "duration_s": (b - a) / fs, "lat": d["lat"].mean(), "lon": d["lon"].mean(),
             "block_id": int(d["block_id"].iloc[0])}
        dd = d[~d["is_edge"]]
        for sname, cols in SENSORS.items():
            if cols[0] + "_hp" in d.columns:
                rr = np.array([_rms(dd[c + "_hp"].to_numpy()) for c in cols])
                r[f"vrms_{sname}"] = float(np.sqrt(np.sum(rr ** 2))) if np.isfinite(rr).all() else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- orchestration
def clean_dataframe(df: pd.DataFrame, trip: str = "trip", cfg: Config = Config()) -> Result:
    rep: dict = {"trip": trip}
    df = sort_and_dedupe(df, rep)
    check_date(df, rep)
    df, tu, la, lo = clean_gps(df, cfg, rep)
    g, fs = split_and_resample(df, cfg, rep)
    g = clean_and_filter_acc(g, fs, cfg, rep)
    g = add_position_and_distance(g, tu, la, lo, fs, cfg, rep)
    seg = build_segments(g, fs, cfg, rep, trip)
    stops = build_stops(g, fs, trip)
    win = build_windows(g, fs, cfg, rep, trip)
    rep["stops_episodes"] = int(len(stops))
    rep["config"] = asdict(cfg)
    return Result(seg, stops, g, rep, win)
