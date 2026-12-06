"""Reference statistique du Vrms attendu.

fit_predict(seg, train_mask, test_mask, sensor) : apprend sur les troncons 'train' et predit les troncons 'test'.
Rien du test n'est utilise pour l'apprentissage. Les groupes de mise de cote sont des PASSAGES (voir src/splits.py).

 (a) reg   : regression robuste (Huber)  log Vrms ~ log vitesse
 (b) bin   : Vrms median par tranche de vitesse (10 km/h)
 (c) loc   : Vrms median par location_id parmi les troncons d'apprentissage (si >= MIN_LOC_OBS observations)
 expected  = (c) si disponible, sinon (b)      [repli documente]
Apprentissage : troncons ok, Vrms > 0, vitesse >= MIN_SPEED. Prediction : tout troncon test avec vitesse >= MIN_SPEED.
"""
import numpy as np
import pandas as pd
from sklearn.linear_model import HuberRegressor

from src import config

MIN_SPEED = 10.0     # km/h : en dessous, vitesse trop basse (demarrage/arret) -> regime a part
BIN_KMH = 10.0
MIN_LOC_OBS = 2
MIN_TRAIN = 50


def prepare(seg: pd.DataFrame, loc_id: pd.Series | None = None) -> pd.DataFrame:
    seg = seg.copy()
    if loc_id is not None:
        seg["location_id"] = loc_id
    seg["speed_bin"] = (seg["speed_mean"] // BIN_KMH * BIN_KMH).clip(upper=90)
    return seg


def fit_predict(seg: pd.DataFrame, train_mask, test_mask, sensor: str, by_trip: bool = False) -> pd.DataFrame:
    """Retourne un DataFrame indexe comme seg[test_mask] : exp_reg, exp_bin, exp_loc, expected.
    by_trip=True : une reference PAR ENREGISTREUR (appris et predit separement sur chaque trajet). Pourquoi : les capteurs ne sont
    pas tous au meme endroit de la rame (sujet, section 7) et ne sont pas etalonnes (Alstom : meme installation, mais un decalage) ;
    un niveau commun a tous les enregistreurs ne peut pas predire le niveau de chacun."""
    if by_trip:
        parts = [fit_predict(seg, train_mask & seg["trip"].eq(t), test_mask & seg["trip"].eq(t), sensor) for t in seg.loc[test_mask, "trip"].unique()]
        return pd.concat(parts).reindex(seg.index[test_mask]) if parts else pd.DataFrame(columns=["exp_reg", "exp_bin", "exp_loc", "expected"])
    v = f"vrms_{sensor}"
    tr = seg.loc[train_mask & seg["quality"].eq("ok") & seg[v].gt(0) & seg["speed_mean"].ge(MIN_SPEED)]
    te = seg.loc[test_mask]
    out = pd.DataFrame(np.nan, index=te.index, columns=["exp_reg", "exp_bin", "exp_loc", "expected"])
    if len(tr) < MIN_TRAIN:
        return out
    m = HuberRegressor().fit(np.log(tr["speed_mean"].to_numpy())[:, None], np.log(tr[v].to_numpy()))
    fast = te["speed_mean"].ge(MIN_SPEED)
    out.loc[fast, "exp_reg"] = np.exp(m.predict(np.log(te.loc[fast, "speed_mean"].to_numpy())[:, None]))
    out.loc[fast, "exp_bin"] = te.loc[fast, "speed_bin"].map(tr.groupby("speed_bin")[v].median())
    g = tr.groupby("location_id")[v].agg(["median", "count"])
    out["exp_loc"] = te["location_id"].map(g.loc[g["count"] >= MIN_LOC_OBS, "median"])
    out["expected"] = out["exp_loc"].fillna(out["exp_bin"])
    return out


PER_RECORDER = True      # reference des anomalies (data/features) : une par enregistreur ; voir fit_predict(by_trip)


def add_stat_baseline(seg: pd.DataFrame, loc_id: pd.Series, sensors=config.SENSORS) -> pd.DataFrame:
    """Colonnes pour data/features : un PASSAGE laisse de cote a chaque fois (pass_id obligatoire).
    Les troncons hors passage (depot, pass_id = -1) sont predits par un modele appris sur tous les passages."""
    seg = prepare(seg, loc_id)
    grp = seg["pass_id"]
    for s in sensors:
        for c in ("reg", "bin", "loc"):
            seg[f"exp_{c}_{s}"] = np.nan
        for g in grp.unique():
            test = grp.eq(g)
            train = ~test if g != -1 else grp.ne(-1)
            p = fit_predict(seg, train, test, s, by_trip=PER_RECORDER)
            for c in ("reg", "bin", "loc"):
                seg.loc[p.index, f"exp_{c}_{s}"] = p[f"exp_{c}"]
        seg[f"stat_expected_vrms_{s}"] = seg[f"exp_loc_{s}"].fillna(seg[f"exp_bin_{s}"])
    return seg
