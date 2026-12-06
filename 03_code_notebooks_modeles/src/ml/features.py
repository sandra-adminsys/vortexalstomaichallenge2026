"""Entrees du modele IA, au niveau de la FENETRE GLISSANTE de 1 s (data/processed/windows_1s.csv).

Cible : les 3 composantes de la vibration, rms_x, rms_y, rms_z (g), du capteur 1 sur la fenetre ; on en deduit
Vrms = sqrt(rms_x^2 + rms_y^2 + rms_z^2) (reponse d'Alstom : sortie du modele = vibration sur les 3 axes, puis V_RMS sur fenetre
glissante de 1 s). L'unite de comparaison finale avec la reference statistique reste le troncon de 20 m (voir model.to_segments).

Entrees : vitesse de la fenetre, acceleration longitudinale (variation de vitesse sur la fenetre), courbure (variation du cap),
position le long de la ligne (s_km), latitude, longitude, cap, sens du passage, distance a l'arret le plus proche (positions
des arrets : vitesse nulle, sans leur Vrms), enregistreur, et pour la variante 'gbm_loc' la mediane du lieu sur les AUTRES passages
d'apprentissage (encodage cible hors pli). Jamais de gyr*, de T_thermo*, ni d'accelerometre 2 (non utilise : reponse d'Alstom).
"""
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from src import config
from src.stats import baseline

AXES = ("x", "y", "z")
BASE = ["speed_mean", "acc_long", "acc_abs", "curvature", "s_km", "lat", "lon", "direction", "heading_deg", "dist_stop_m"]
M_PER_DEG = 111_320.0


def load_windows() -> pd.DataFrame:
    """Fenetres + pass_id, direction, s_km, location_id du troncon de 20 m qui les contient ; fenetres ok en passage seulement."""
    w = pd.read_csv(config.WINDOWS_FILE)
    sp = pd.read_csv(config.PROCESSED / "segment_passes.csv")[["trip", "segment_id", "s_km", "pass_id", "direction"]]
    sm = pd.read_csv(config.FEATURES / "segment_map.csv")[["trip", "segment_id", "location_id"]]
    w = w.merge(sp, left_on=["trip", "seg_id"], right_on=["trip", "segment_id"], how="left").merge(sm, on=["trip", "segment_id"], how="left")
    w["pass_id"] = w.pass_id.fillna(-1).astype(int)
    w["direction"] = w.direction.map({"eastbound": 1.0, "westbound": -1.0})
    return w.sort_values(["trip", "t_start"]).reset_index(drop=True)


def add_features(w: pd.DataFrame) -> pd.DataFrame:
    w = w.copy()
    w["acc_abs"] = w.acc_long.abs()
    g = w.groupby(["trip", "block_id"], sort=False)
    dh = (g.heading_deg.shift(-1) - g.heading_deg.shift(1) + 180) % 360 - 180
    dd = g.dist_m.shift(-1) - g.dist_m.shift(1)
    w["curvature"] = (dh / dd).where((dd > 5) & w.speed_mean.ge(baseline.MIN_SPEED))
    if config.STOPS_FILE.exists() and config.STOPS_FILE.stat().st_size > 5:
        st = pd.read_csv(config.STOPS_FILE)
        lat0 = float(w.lat.mean())
        xy = lambda d: np.c_[d.lon * M_PER_DEG * np.cos(np.radians(lat0)), d.lat * M_PER_DEG]
        w["dist_stop_m"] = cKDTree(xy(st)).query(xy(w))[0]
    else:
        w["dist_stop_m"] = np.nan
    return w


def eval_windows(w: pd.DataFrame) -> pd.DataFrame:
    """Fenetres utilisables : ok, en passage, vitesse >= MIN_SPEED, rms > 0 sur les 3 axes."""
    ok = w.quality.eq("ok") & w.pass_id.ge(0) & w.speed_mean.ge(baseline.MIN_SPEED) & (w[[f"rms_{a}" for a in AXES]] > 0).all(axis=1)
    return w[ok].reset_index(drop=True)


def design(df: pd.DataFrame, trips: list[str], te_col: str | None = None) -> pd.DataFrame:
    X = df[BASE].copy()
    for t in trips:
        X[f"rec_{t}"] = df.trip.eq(t).astype(float)
    if te_col is not None:
        X["loc_te"] = df[te_col]
    return X


def loc_target_encoding(df: pd.DataFrame, train_mask, target: str, min_obs: int = baseline.MIN_LOC_OBS) -> pd.Series:
    """Mediane de log(target) par lieu. Lignes d'apprentissage : calculee SANS leur propre passage (hors pli).
    Autres lignes : tout l'apprentissage. Un lieu avec moins de min_obs observations : NaN."""
    lv = np.log(df[target].where(df[target] > 0))
    pool = df[train_mask].assign(lv=lv[train_mask])
    out = pd.Series(np.nan, index=df.index)

    def med(sub):
        g = sub.groupby("location_id").lv.agg(["median", "count"])
        return g.loc[g["count"] >= min_obs, "median"]

    out[~train_mask] = df.loc[~train_mask, "location_id"].map(med(pool))
    for p in df.loc[train_mask, "pass_id"].unique():
        m = train_mask & df.pass_id.eq(p)
        out[m] = df.loc[m, "location_id"].map(med(pool[pool.pass_id != p]))
    return out
