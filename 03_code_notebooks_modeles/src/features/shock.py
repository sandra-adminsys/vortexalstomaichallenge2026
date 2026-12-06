"""Indicateurs de choc par troncon de 20 m.

shock_peak_sX : max_i ||a_vib(i)|| (g) = peak_sX du nettoyage ; crest_sX = peak / Vrms (deja calcule)
shock_flag_sX : pic > mediane + k * 1.4826 * MAD des pics (troncons ok) ; shock_count : nombre de capteurs exploites au-dessus (0-1)
Mediane et MAD : un seuil moyenne + ecart-type serait gonfle par les chocs eux-memes. k = 5 : voir 02_methodologie/sensibilite_des_seuils.md.
"""
import pandas as pd

from src import config

K_DEFAULT = 5.0


def robust_threshold(x: pd.Series, k: float = K_DEFAULT) -> float:
    x = x.dropna()
    med = x.median()
    return float(med + k * 1.4826 * (x - med).abs().median())


def add_shock_features(seg: pd.DataFrame, k: float = K_DEFAULT):
    """Retourne (seg avec shock_*, seuils en g par capteur). Seuil estime sur les troncons ok uniquement."""
    seg, thr = seg.copy(), {}
    for s in config.SENSORS:
        seg[f"shock_peak_{s}"] = seg[f"peak_{s}"]
        thr[s] = robust_threshold(seg.loc[seg.quality.eq("ok"), f"peak_{s}"], k)
        seg[f"shock_flag_{s}"] = seg[f"peak_{s}"] > thr[s]
    seg["shock_count"] = sum(seg[f"shock_flag_{s}"].astype(int) for s in config.SENSORS)
    return seg, thr
