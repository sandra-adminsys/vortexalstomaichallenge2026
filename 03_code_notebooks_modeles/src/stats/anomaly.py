"""Regle d'anomalie statistique a DEUX NIVEAUX. Justification : 02_methodologie/sensibilite_des_seuils.md.

stat_anomaly_sX = Vrms mesure - Vrms attendu (g)
z_sX            = (anomalie - mediane) / (1.4826 * MAD)      (z robuste, par trajet, sur les troncons ok)

Niveau 1 "watch"    : z > Z_SINGLE (4) sur un troncon, OU z > Z_PAIR (3) sur deux troncons consecutifs (meme trajet/bloc).
Niveau 2 "critical" : z > CRIT_SINGLE (6) une fois, OU z > CRIT_PAIR (4) sur deux troncons consecutifs,
                      ET confirme par un AUTRE capteur (autre trajet) qui est au moins en 'watch' sur le meme lieu
                      (location_id) et le meme passage (pass_id). Sans location_id/pass_id : pas de niveau 2.
Un troncon a plus de OFF_AXIS_M de la trace habituelle (colonne off_axis_m, si presente) reste au plus en watch.
Seuls les troncons 'ok' peuvent etre signales. Le niveau 2 est inclus dans le niveau 1 par construction.

Seul le capteur 1 est exploite (le capteur 2 est instrumente mais pas utilise : reponse d'Alstom ; config.SENSORS).
Colonnes : flag_sX (bool, = watch), level_sX (0/1/2), stat_level = max des level_sX,
           stat_flag = flag_s1 (contrat IA / carte), stat_flag_strength (nb de capteurs exploites en watch : 0/1).
Confirmation : par un autre ENREGISTREUR (autre trajet) du meme capteur 1, meme lieu, meme passage.
"""
import numpy as np
import pandas as pd

from src import config

Z_SINGLE, Z_PAIR = 4.0, 3.0              # watch
CRIT_SINGLE, CRIT_PAIR = 6.0, 4.0        # critical (avant confirmation)
OFF_AXIS_M = 30.0                        # au-dela : trace hors couloir, jamais critical (voir off_axis_m)


def _rule(z: pd.Series, same: pd.Series, single: float, pair: float) -> pd.Series:
    """z > single, ou z > pair sur deux troncons consecutifs ('same' = voisin precedent dans le meme trajet/bloc)."""
    hi = z.gt(pair)
    nxt_same = same.shift(-1, fill_value=False)
    paired = hi & ((hi.shift(fill_value=False) & same) | (hi.shift(-1, fill_value=False) & nxt_same))
    return (z.gt(single) | paired).fillna(False)


def _confirmed(seg: pd.DataFrame, watch: pd.Series) -> pd.Series:
    """True si au moins un AUTRE trajet est en watch au meme (location_id, pass_id)."""
    if "location_id" not in seg.columns or "pass_id" not in seg.columns:
        return pd.Series(False, index=seg.index)
    d = pd.DataFrame({"trip": seg["trip"], "loc": seg["location_id"], "pass": seg["pass_id"], "w": watch})
    valid = d["loc"].notna() & d["pass"].ge(0)
    n = d[valid & d.w].groupby(["loc", "pass"])["trip"].nunique()
    k = pd.MultiIndex.from_frame(d[["loc", "pass"]])
    n_here = pd.Series(n.reindex(k).to_numpy(), index=seg.index).fillna(0)
    return (valid & watch & (n_here >= 2)).fillna(False)


def add_anomaly(seg: pd.DataFrame, sensors=config.SENSORS) -> pd.DataFrame:
    seg = seg.sort_values(["trip", "t_start"]).copy()
    ok = seg["quality"].eq("ok")
    same = (seg["trip"].eq(seg["trip"].shift()) & seg["block_id"].eq(seg["block_id"].shift())
            & (seg["segment_id"] - seg["segment_id"].shift()).eq(1))
    on_axis = seg["off_axis_m"].abs().le(OFF_AXIS_M) if "off_axis_m" in seg.columns else pd.Series(True, index=seg.index)
    for s in sensors:
        seg[f"stat_anomaly_{s}"] = seg[f"vrms_{s}"] - seg[f"stat_expected_vrms_{s}"]
        # z calcule sur les troncons ok (reference propre), par trajet
        seg[f"z_{s}"] = np.nan
        for trip, idx in seg.groupby("trip").groups.items():
            idx = pd.Index(idx)
            ref = seg.loc[idx.intersection(seg.index[ok]), f"stat_anomaly_{s}"].dropna()
            med = ref.median()
            mad = 1.4826 * (ref - med).abs().median()
            seg.loc[idx, f"z_{s}"] = (seg.loc[idx, f"stat_anomaly_{s}"] - med) / mad if mad > 0 else np.nan
        z = seg[f"z_{s}"]
        watch = _rule(z, same, Z_SINGLE, Z_PAIR) & ok
        crit = _rule(z, same, CRIT_SINGLE, CRIT_PAIR) & ok & on_axis & watch & _confirmed(seg, watch)
        seg[f"flag_{s}"] = watch
        seg[f"level_{s}"] = watch.astype(int) + crit.astype(int)        # 0 / 1 / 2
    seg["stat_level"] = seg[[f"level_{s}" for s in sensors]].max(axis=1)
    seg["stat_flag"] = seg["flag_s1"]
    seg["stat_flag_strength"] = sum(seg[f"flag_{s}"].astype(int) for s in sensors)
    seg["stat_anomaly"] = seg["stat_anomaly_s1"]
    return seg
