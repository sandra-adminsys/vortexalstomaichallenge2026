"""Sensibilite des parametres choisis par raisonnement. python -m src.stats.sensitivity [cutoff|shock|anomaly|all]
Resultats et lecture : 02_methodologie/sensibilite_des_seuils.md ; tables : reports/sensitivity_*.csv.

Pas de verite terrain : on mesure (1) la STABILITE du classement des troncons, (2) la REPRODUCTIBILITE = part des signalements
d'un capteur qu'un AUTRE capteur signale au meme lieu et au meme passage (3 capteurs sur la meme rame = preuve independante).
lift = reproductibilite / valeur attendue si les signalements etaient independants. Attention : la coupure du filtre change la
cible, un meilleur R2 n'y prouve pas un meilleur filtre.
"""
import glob
import sys

import numpy as np
import pandas as pd

from src import config
from src.cleaning.metro_cleaning import Config, clean_dataframe, load_csv
from src.cleaning.passes import assign_passes
from src.features.locations import build_segment_map
from src.features.shock import robust_threshold
from src.stats import anomaly, scoring

CUTOFFS = [0.2, 0.5, 1.0, 2.0, 5.0]
TRIP_OF = {"B1-TM2": "T2-B1-TM2", "B2-TM1": "T2-B2-TM1", "B2-TM2": "T2-B2-TM2"}


def reproducibility(seg: pd.DataFrame, flag: pd.Series) -> dict:
    d = seg[["trip", "location_id", "pass_id"]].assign(f=flag.to_numpy())
    d = d[d.pass_id >= 0]
    if not d.f.any():
        return {"n_flagged": 0}
    keys = ["location_id", "pass_id"]
    d = d.join(d[d.f].groupby(keys).trip.nunique().rename("n_flagged_trips"), on=keys)
    flagged = d[d.f]
    others = (d.groupby(keys).trip.transform("nunique")[d.f] - 1).clip(lower=0)
    expected = float((1 - (1 - d.f.mean()) ** others).mean())
    confirmed = float((flagged.n_flagged_trips >= 2).mean())
    return {"n_flagged": int(d.f.sum()), "reproducibility": round(confirmed, 3),
            "expected_if_independent": round(expected, 3), "lift": round(confirmed / expected, 2) if expected else np.nan}


def run_shock():
    d = pd.read_csv(config.FEATURES / "segments_features.csv")
    rows = []
    for k in (3, 4, 5, 6, 8, 10):
        for s in config.SENSORS:
            thr = robust_threshold(d.loc[d.quality.eq("ok"), f"peak_{s}"], k)
            flag = d[f"peak_{s}"] > thr
            rows.append({"k": k, "sensor": s, "threshold_g": round(thr, 3), "pct_flagged": round(100 * flag.mean(), 2), **reproducibility(d, flag)})
    return pd.DataFrame(rows)


def run_anomaly():
    d0, rows = pd.read_csv(config.FEATURES / "segments_features.csv"), []
    saved = anomaly.Z_SINGLE, anomaly.Z_PAIR
    try:
        for zs, zp in [(3, 2), (3, 2.5), (4, 3), (5, 3), (5, 4), (6, 4), (8, 5)]:
            anomaly.Z_SINGLE, anomaly.Z_PAIR = zs, zp
            d = anomaly.add_anomaly(d0.copy()).reset_index(drop=True)
            for s in config.SENSORS:
                rows.append({"z_single": zs, "z_pair": zp, "sensor": s, "pct_flagged": round(100 * d[f"flag_{s}"].mean(), 2), **reproducibility(d, d[f"flag_{s}"])})
    finally:
        anomaly.Z_SINGLE, anomaly.Z_PAIR = saved
    return pd.DataFrame(rows)


def run_cutoff():
    files = {TRIP_OF[k]: f for f in glob.glob(str(config.RAW / "**/*.csv"), recursive=True) for k in TRIP_OF if k in f}
    raw = {t: load_csv(f) for t, f in files.items()}
    runs = {}
    for c in CUTOFFS:
        seg = pd.concat([clean_dataframe(df.copy(), t, Config(hp_cutoff_hz=c)).segments for t, df in raw.items()], ignore_index=True)
        seg = seg.merge(assign_passes(seg)[0][["trip", "segment_id", "pass_id"]], on=["trip", "segment_id"], how="left")
        seg["location_id"] = build_segment_map(seg)["location_id"].to_numpy()
        runs[c] = seg
    base, rows = runs[0.5], []
    for c, seg in runs.items():
        ok = seg[seg.quality.eq("ok")]
        row = {"cutoff_hz": c, "pct_ok": round(100 * len(ok) / len(seg), 1), "median_vrms_s1": round(ok.vrms_s1.median(), 4),
               "median_peak_s1": round(ok.peak_s1.median(), 4)}
        ev = scoring.eval_set(seg)
        tab = scoring.score_table(scoring.stat_predictions(ev))
        for s in config.SENSORS:
            for sp in ("validation", "test"):
                r = tab[(tab.model == "stat_final") & (tab.sensor == s) & (tab.split == sp) & (tab.held_out_pass == "ALL")].iloc[0]
                row |= {f"{s}_{sp}_mae": r.mae, f"{s}_{sp}_r2": r.r2, f"{s}_{sp}_mae_rel": round(r.mae / ev[f"vrms_{s}"].median(), 3)}
        m = base.merge(seg, on=["trip", "segment_id"], suffixes=("_b", "")).query("quality_b == 'ok' and quality == 'ok'")
        k = max(int(0.05 * len(m)), 1)
        for s in config.SENSORS:
            row[f"{s}_spearman_vs_0.5Hz"] = round(m[f"vrms_{s}_b"].corr(m[f"vrms_{s}"], method="spearman"), 3)
            for ind in ("vrms", "peak"):
                top = lambda col: set(m.nlargest(k, col).index)
                row[f"{s}_top5pct_{ind}_overlap"] = round(len(top(f"{ind}_{s}_b") & top(f"{ind}_{s}")) / k, 3)
        rows.append(row)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    config.REPORTS.mkdir(exist_ok=True)
    pd.set_option("display.width", 250)
    for name, fn in (("shock", run_shock), ("anomaly", run_anomaly), ("cutoff", run_cutoff)):
        if which in (name, "all"):
            res = fn()
            res.to_csv(config.REPORTS / f"sensitivity_{name}.csv", index=False)
            print(res.T.to_string() if name == "cutoff" else res.to_string(index=False))
