"""Modele IA : gradient boosting de la VIBRATION SUR LES 3 AXES, puis Vrms sur fenetre glissante de 1 s.

   python -m src.ml.model   ->   data/results/{predictions.csv, predictions_windows.csv, cv_metrics*.csv, ml_ablation.csv,
                                               ml_feature_importance.csv}, models/gbm_rms_{x,y,z}.joblib

Reponse d'Alstom : la sortie du modele est la vibration sur les 3 axes, a laquelle on applique la formule du Vrms sur une fenetre
glissante de 1 s. Ici : un modele par axe predit le rms_x, rms_y, rms_z (g, capteur 1) de chaque fenetre de 1 s (pas 0,5 s) ;
Vrms_pred = sqrt(rms_x^2 + rms_y^2 + rms_z^2). L'unite de comparaison finale avec la reference statistique est le troncon de
20 m : les predictions des fenetres dont le milieu tombe dans le troncon sont regroupees (to_segments) par moyenne quadratique.

Protocole (src/splits.py, 02_methodologie/evaluation_et_resultats.md) : memes passages en validation et en test que la reference statistique.
Variante (position seule, ou position + mediane du lieu hors pli) et reglages choisis sur la validation ; test final une seule fois.
"""
import itertools
import os

import joblib
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from threadpoolctl import threadpool_limits
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance

from src import config, splits
from src.ml import features
from src.ml.features import AXES
from src.stats import baseline, scoring

# Economie d'energie (02_methodologie/energie.md) : la variante sans encodage du lieu (gbm_pos) n'etait jamais retenue, et 150 iterations a
# taux 0,1 donnent la meme precision que 300 a 0,05 pour moitie moins de calcul. Pour retrouver l'ancienne grille :
# VARIANTS = {"gbm_pos": False, "gbm_loc": True} ; learning_rate=0.05, max_iter=300.
VARIANTS = {"gbm_loc": True}                              # avec l'encodage du lieu (hors pli) ; "gbm_pos" = sans
GRID = [dict(max_depth=d, learning_rate=0.1, max_iter=150, min_samples_leaf=m) for d, m in itertools.product((3, 5), (20, 60))]
FINAL = "ai_gbm"
N_JOBS = int(os.environ.get("VORTEX_JOBS", os.cpu_count() or 1))     # plis appris en parallele ; VORTEX_JOBS=1 : un a la fois


_TE_CACHE = {}


def _loc_te(w, train_mask, axis):
    """Encodage du lieu : il ne depend que du pli et de l'axe, pas des reglages du modele. On le calcule une seule fois par (pli, axe)
    au lieu de le refaire pour chaque reglage de la grille (meme resultat, moins de calcul)."""
    key = (id(w), axis, np.packbits(np.asarray(train_mask, dtype=bool)).tobytes())
    if key not in _TE_CACHE:
        _TE_CACHE[key] = features.loc_target_encoding(w, train_mask, f"rms_{axis}")
    return _TE_CACHE[key]


def fit_axis(w, train_mask, axis, variant, params, trips, te=None):
    tr = w[train_mask]
    if te is None and VARIANTS[variant]:
        te = _loc_te(w, train_mask, axis)
    X = features.design(tr.assign(te=te[train_mask] if te is not None else np.nan), trips, "te" if te is not None else None)
    return HistGradientBoostingRegressor(random_state=0, **params).fit(X, np.log(tr[f"rms_{axis}"])), te


def predict_windows(w, train_mask, idx, variant, params, trips):
    """Predictions rms_x, rms_y, rms_z des fenetres `idx`, apprises sur les fenetres `train_mask`."""
    out = w.loc[idx, ["trip", "win_id", "seg_id", "t_mid", "lat", "lon", "pass_id"]].copy()
    models = {}
    for a in AXES:
        m, te = fit_axis(w, train_mask, a, variant, params, trips, te=_loc_te(w, train_mask, a) if VARIANTS[variant] else None)
        d = w.loc[idx].assign(te=te[idx] if te is not None else np.nan)
        out[f"pred_{a}"] = np.exp(m.predict(features.design(d, trips, "te" if te is not None else None)))
        models[a] = m
    out["pred_vrms"] = np.sqrt(sum(out[f"pred_{a}"] ** 2 for a in AXES))
    return out, models


def to_segments(win_pred: pd.DataFrame) -> pd.DataFrame:
    """Regroupe les fenetres en troncons de 20 m : moyenne quadratique des rms predits par axe, puis Vrms."""
    sq = win_pred[["trip", "seg_id"]].assign(**{f"pred_rms_{a}": win_pred[f"pred_{a}"] ** 2 for a in AXES})
    g = sq.groupby(["trip", "seg_id"])
    agg = np.sqrt(g[[f"pred_rms_{a}" for a in AXES]].mean())        # vectorise : la version par groupe (apply) etait ~25 fois plus lente
    agg["vrms_pred"] = np.sqrt((agg[[f"pred_rms_{a}" for a in AXES]] ** 2).sum(axis=1))
    agg["n_windows"] = g.size()
    return agg.reset_index().rename(columns={"seg_id": "segment_id"})


def run_split(w, E, variant, params, trips, split):
    """Predictions par fenetre et par troncon (format de predictions_stats.csv) pour la validation ou le test final."""
    if split == "validation":
        runs = [(f, w.index.isin(tr), w.index[w.index.isin(va)]) for f, tr, va in splits.validation_folds(w)]
    else:
        tr, _ = splits.final_split(w)
        runs = [(p, w.index.isin(tr), w.index[w.pass_id.eq(p)]) for p in splits.test_passes()]
    seg_rows, win_rows = [], []
    masks = [pd.Series(m, index=w.index) for _, m, _ in runs]
    if VARIANTS[variant]:
        for m in masks:                                                           # encodage du lieu : calcule ici (une fois, en cache), pas dans les fils
            for a in AXES:
                _loc_te(w, m, a)
    # Les plis sont independants : on les apprend en parallele, un seul thread OpenMP par apprentissage (un apprentissage de 110 000
    # fenetres n'utilise que ~40 % de 8 coeurs : plusieurs plis a 1 thread consomment moins de temps-processeur que les plis l'un apres l'autre).
    with threadpool_limits(limits=1):
        preds = Parallel(n_jobs=min(len(runs), N_JOBS), backend="threading")(
            delayed(predict_windows)(w, m, idx, variant, params, trips) for m, (_, _, idx) in zip(masks, runs))
    for (held, train_mask, idx), (wp, _) in zip(runs, preds):
        passes = set(w.loc[idx, "pass_id"])
        e = E[E.pass_id.isin(passes)][["trip", "segment_id", "vrms_s1"]]
        s = e.merge(to_segments(wp), on=["trip", "segment_id"], how="left").rename(columns={"vrms_s1": "vrms_measured"})
        seg_rows.append(s.assign(sensor="s1", split=split, held_out_pass=held))
        win_rows.append(wp.assign(split=split, held_out_pass=held))
    return pd.concat(seg_rows, ignore_index=True), pd.concat(win_rows, ignore_index=True)


def score(seg_pred):
    t = scoring.score_table(seg_pred.assign(model="m"))
    return t[t.held_out_pass.eq("ALL")].iloc[0]


def window_metrics(win, w):
    """Qualite sur les fenetres de 1 s : Vrms (formule) et chaque axe."""
    d = win.merge(w[["trip", "win_id", "rms_x", "rms_y", "rms_z", "vrms"]], on=["trip", "win_id"])
    rows = []
    for split, g in d.groupby("split"):
        for name, y, p in [("vrms", g.vrms, g.pred_vrms)] + [(f"rms_{a}", g[f"rms_{a}"], g[f"pred_{a}"]) for a in AXES]:
            rows.append({"split": split, "target": name, "n": len(g), **{k: round(v, 4) for k, v in scoring.metrics(y, p).items() if k != "n"}})
    return pd.DataFrame(rows)


def main():
    seg = splits.load_segments(only_ok=False).merge(
        pd.read_csv(config.FEATURES / "segment_map.csv")[["trip", "segment_id", "location_id"]], on=["trip", "segment_id"], how="left")
    E = scoring.eval_set(seg)                                                  # ensemble d'evaluation commun (troncons de 20 m)
    w = features.eval_windows(features.add_features(features.load_windows()))
    trips = sorted(w.trip.unique())
    print(f"{len(E)} troncons d'evaluation, {len(w)} fenetres de 1 s utilisables, passages de test : {splits.test_passes()}")

    abl, best, best_val = [], None, None
    for variant in VARIANTS:                                                    # choix sur la VALIDATION uniquement
        for params in GRID:
            sp, sw = run_split(w, E, variant, params, trips, "validation")
            r = score(sp)
            abl.append({"variant": variant, **params, "val_r2": r.r2, "val_mae": r.mae, "val_rmse": r.rmse, "coverage": r.coverage})
            if best is None or r.r2 > best[0]:
                best, best_val = (r.r2, variant, params), (sp, sw)               # on garde les predictions du meilleur reglage
    print("retenu (validation) :", best)
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(abl).to_csv(config.RESULTS / "ml_ablation.csv", index=False)

    _, variant, params = best
    val_s, val_w = best_val                                                       # deja calcule : pas de second passage sur la validation
    tst_s, tst_w = run_split(w, E, variant, params, trips, "test")                # test final : une seule fois
    res = np.log(val_s.vrms_measured / val_s.vrms_pred).dropna()
    scale = 1.4826 * np.median(np.abs(res - np.median(res)))
    pred = pd.concat([val_s, tst_s], ignore_index=True)
    pred["anomaly"] = (np.log(pred.vrms_measured / pred.vrms_pred) / scale).round(3)
    pred["model"] = FINAL
    pred = pred.round({"vrms_pred": 5, "pred_rms_x": 5, "pred_rms_y": 5, "pred_rms_z": 5})
    pred.to_csv(config.RESULTS / "predictions.csv", index=False)
    wins = pd.concat([val_w, tst_w], ignore_index=True)
    wins.round({"pred_x": 5, "pred_y": 5, "pred_z": 5, "pred_vrms": 5}).to_csv(config.RESULTS / "predictions_windows.csv", index=False)
    window_metrics(wins, w).to_csv(config.RESULTS / "cv_metrics_windows.csv", index=False)

    stats = pd.read_csv(config.RESULTS / "cv_metrics_stats.csv")
    table = scoring.score_table(pred)
    table.to_csv(config.RESULTS / "cv_metrics_ai.csv", index=False)
    pd.concat([stats, table]).to_csv(config.RESULTS / "cv_metrics.csv", index=False)

    # modeles finaux (apprentissage = passages de validation) et importance par permutation sur les fenetres de test
    valid, test = splits.valid_passes(), splits.test_passes()
    tr_mask = w.pass_id.isin(valid)
    config.MODELS.mkdir(parents=True, exist_ok=True)
    imp_rows = []
    for a in AXES:
        m, te = fit_axis(w, tr_mask, a, variant, params, trips)                   # un seul apprentissage par axe : sauvegarde et importance
        joblib.dump({"model": m, "axis": a, "variant": variant, "params": params, "trips": trips, "features": features.BASE},
                    config.MODELS / f"gbm_rms_{a}.joblib")
        d = w[w.pass_id.isin(test)].assign(te=te[w.pass_id.isin(test)] if te is not None else np.nan).sample(min(4000, int(w.pass_id.isin(test).sum())), random_state=0)
        X = features.design(d, trips, "te" if te is not None else None)
        pi = permutation_importance(m, X, np.log(d[f"rms_{a}"]), n_repeats=5, random_state=0)
        imp_rows += [{"axis": a, "feature": c, "importance_r2_loss_test": round(v, 4)} for c, v in zip(X.columns, pi.importances_mean)]
    pd.DataFrame(imp_rows).to_csv(config.RESULTS / "ml_feature_importance.csv", index=False)

    both = pd.concat([stats, table])
    print(both[both.held_out_pass.eq("ALL") & both.model.isin(["stat_rec", "stat_final", "stat_loc", FINAL])].sort_values(["split", "model"]).to_string(index=False))
    print(pd.read_csv(config.RESULTS / "cv_metrics_windows.csv").to_string(index=False))


if __name__ == "__main__":
    main()
