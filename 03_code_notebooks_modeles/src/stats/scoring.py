"""Tableau de scores COMMUN stats / IA. Protocole : src/splits.py ; detail : 02_methodologie/evaluation_et_resultats.md

Pour une IA : produire un DataFrame de predictions (une ligne = un troncon predit par un modele) :
    trip, segment_id, sensor ('s1'), model, split ('validation'|'test'), held_out_pass, vrms_measured, vrms_pred
puis score_table(pred) -> memes metriques, meme format que la reference statistique.

Reference statistique : 4 modeles communs a tous les enregistreurs (stat_reg, stat_bin, stat_loc, stat_final) et stat_rec = stat_final
appris separement par enregistreur (la reference la plus forte, celle que l'IA doit battre). Ensemble d'evaluation commun (eval_set) : troncons ok, hors depot, vitesse >= MIN_SPEED. Un modele qui ne predit pas un
troncon (vrms_pred vide) est penalise par `coverage`, pas ignore. Metriques du sujet (tableau 5), en g : MAE, RMSE, R2.
"""
import numpy as np
import pandas as pd

from src import config, splits
from src.stats import baseline

SENSORS = config.SENSORS
MODELS = (("stat_reg", "exp_reg"), ("stat_bin", "exp_bin"), ("stat_loc", "exp_loc"), ("stat_final", "expected"))


def metrics(y, yhat) -> dict:
    y, e = np.asarray(y, float), np.asarray(y, float) - np.asarray(yhat, float)
    ss_tot = ((y - y.mean()) ** 2).sum()
    return {"n": len(y), "mae": np.abs(e).mean(), "rmse": np.sqrt((e ** 2).mean()),
            "r2": 1 - (e ** 2).sum() / ss_tot if ss_tot > 0 else np.nan}


def eval_set(seg: pd.DataFrame) -> pd.DataFrame:
    """Troncons evaluables (communs a tous les modeles) ; seg doit avoir pass_id et location_id."""
    return seg[(seg.pass_id >= 0) & seg.quality.eq("ok") & seg.speed_mean.ge(baseline.MIN_SPEED)].reset_index(drop=True)


def stat_predictions(df: pd.DataFrame) -> pd.DataFrame:
    """Reference statistique selon le protocole : validation (passages 1-6, un par un) + test final (7 et 8)."""
    df = baseline.prepare(df)
    rows = []
    for s in SENSORS:
        runs = [("validation", p, tr, va) for p, tr, va in splits.validation_folds(df)]
        tr, te = splits.final_split(df)
        runs += [("test", p, tr, te[df.loc[te, "pass_id"].eq(p)]) for p in splits.test_passes()]
        for split, held, tr, te in runs:
            pred = baseline.fit_predict(df, df.index.isin(tr), df.index.isin(te), s)
            rec = baseline.fit_predict(df, df.index.isin(tr), df.index.isin(te), s, by_trip=True)
            base = df.loc[pred.index, ["trip", "segment_id", f"vrms_{s}"]].rename(columns={f"vrms_{s}": "vrms_measured"})
            for model, col in MODELS:
                rows.append(base.assign(vrms_pred=pred[col], sensor=s, model=model, split=split, held_out_pass=held))
            rows.append(base.assign(vrms_pred=rec["expected"], sensor=s, model="stat_rec", split=split, held_out_pass=held))
    return pd.concat(rows, ignore_index=True)


def score_table(pred: pd.DataFrame) -> pd.DataFrame:
    """1 ligne par (model, sensor, split, passage) + 'ALL' par (model, sensor, split). coverage = part des lignes predites."""
    rows = []
    for (model, sensor, split), g in pred.groupby(["model", "sensor", "split"]):
        for held, h in [*g.groupby("held_out_pass"), ("ALL", g)]:
            v = h.dropna(subset=["vrms_pred", "vrms_measured"])
            if not v.empty:
                rows.append({"model": model, "sensor": sensor, "split": split, "held_out_pass": held,
                             **metrics(v.vrms_measured, v.vrms_pred), "coverage": len(v) / len(h)})
    cols = ["model", "sensor", "split", "held_out_pass", "n", "coverage", "mae", "rmse", "r2"]
    return pd.DataFrame(rows)[cols].round({"coverage": 3, "mae": 4, "rmse": 4, "r2": 4})


def main():
    seg = splits.load_segments(only_ok=False).merge(
        pd.read_csv(config.FEATURES / "segment_map.csv")[["trip", "segment_id", "location_id"]], on=["trip", "segment_id"], how="left")
    pred = stat_predictions(eval_set(seg))
    table = score_table(pred)
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    pred.to_csv(config.RESULTS / "predictions_stats.csv", index=False)
    table.to_csv(config.RESULTS / "cv_metrics_stats.csv", index=False)
    print(table[table.held_out_pass.eq("ALL")].to_string(index=False))


if __name__ == "__main__":
    main()
