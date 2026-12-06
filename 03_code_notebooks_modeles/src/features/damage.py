"""Indice relatif de dommage vibratoire.

Le sujet donne : Drel = sum_j R_j * (a_RMS,j / g)^2 * dt_j.
Nos Vrms sont deja en g, donc a_RMS/g = Vrms. Par troncon j (une fenetre = un troncon) :

    damage_index_sX = R_j * Vrms_sX^2 * duration_s            (formule du sujet, exposant 2)

R_j = repetabilite = nombre de passages (troncons) a ce lieu, normalise par la mediane
(un lieu sollicite a chaque passage pese plus qu'un evenement isole). R_j=1 si pas de lieu.

Exploratoire (pas dans le sujet) : somme de type fatigue Vrms^m * duration / span_m, m=3 et m=5,
rapportee a la longueur pour comparer troncons longs et courts. Indice RELATIF, pas une duree de vie.
"""
import numpy as np
import pandas as pd

from src import config


def add_damage_features(seg: pd.DataFrame, location_id: pd.Series | None = None) -> pd.DataFrame:
    seg = seg.copy()
    if location_id is not None:
        n_pass = location_id.map(location_id.value_counts())
        R = (n_pass / n_pass.median()).astype(float)
    else:
        R = pd.Series(1.0, index=seg.index)
    seg["repeatability_R"] = R
    for s in config.SENSORS:
        v = seg[f"vrms_{s}"]
        seg[f"damage_index_{s}"] = R * v**2 * seg["duration_s"]
        for m in (3, 5):
            seg[f"damage_m{m}_per_m_{s}"] = v**m * seg["duration_s"] / seg["span_m"].clip(lower=1.0)
    return seg
