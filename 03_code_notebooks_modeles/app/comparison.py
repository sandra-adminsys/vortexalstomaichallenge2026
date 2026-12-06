"""Fusion statistique / IA par troncon.   python -m app.comparison   ->   data/results/comparison_per_segment.csv

Une ligne par troncon ok (hors depot) : Vrms mesure, prediction de la reference statistique `stat_rec` (stat_final par enregistreur) (passage laisse de cote),
erreur, niveau d'alerte statistique, et les memes colonnes pour l'IA SI data/results/predictions.csv existe (contrat IA :
trip, segment_id, model, fold, vrms_measured, vrms_pred, anomaly, is_holdout ; une ligne par troncon et par capteur, colonne `sensor`
si presente, sinon capteur 1). Sans ce fichier, les colonnes ai_* restent vides et `ai_available` vaut False : rien n'est invente.
"""
import pandas as pd

from src import config

OUT = config.RESULTS / "comparison_per_segment.csv"
AI_FILE = config.RESULTS / "predictions.csv"
MODEL = "stat_rec"       # reference statistique la plus forte : stat_final appris par enregistreur


def stat_columns() -> pd.DataFrame:
    p = pd.read_csv(config.RESULTS / "predictions_stats.csv").query("model == @MODEL")
    out = None
    for s in config.SENSORS:
        q = p[p.sensor == s][["trip", "segment_id", "split", "held_out_pass", "vrms_measured", "vrms_pred"]]
        q = q.rename(columns={"vrms_measured": f"vrms_{s}", "vrms_pred": f"stat_pred_{s}"})
        q[f"stat_abs_err_{s}"] = (q[f"vrms_{s}"] - q[f"stat_pred_{s}"]).abs()
        out = q if out is None else out.merge(q.drop(columns=["split", "held_out_pass"]), on=["trip", "segment_id"], how="outer")
    return out


def ai_columns(base: pd.DataFrame) -> pd.DataFrame:
    if not AI_FILE.exists():
        base["ai_available"] = False
        return base
    ai = pd.read_csv(AI_FILE)
    if "sensor" not in ai.columns:
        ai["sensor"] = "s1"
    for s in config.SENSORS:
        a = ai[ai.sensor == s][["trip", "segment_id", "vrms_pred"] + (["anomaly"] if "anomaly" in ai else [])]
        a = a.rename(columns={"vrms_pred": f"ai_pred_{s}", "anomaly": f"ai_anomaly_{s}"})
        base = base.merge(a, on=["trip", "segment_id"], how="left")
        base[f"ai_abs_err_{s}"] = (base[f"vrms_{s}"] - base[f"ai_pred_{s}"]).abs()
        base[f"better_{s}"] = (base[f"ai_abs_err_{s}"] < base[f"stat_abs_err_{s}"]).map({True: "ai", False: "stat"}).where(base[f"ai_abs_err_{s}"].notna())
    base["ai_available"] = True
    return base


def main():
    feat = pd.read_csv(config.FEATURES / "segments_features.csv")[["trip", "segment_id", "pass_id", "location_id", "lat", "lon", "speed_mean", "z_s1", "stat_level"]]
    df = ai_columns(stat_columns().merge(feat, on=["trip", "segment_id"], how="left"))
    df.round(4).to_csv(OUT, index=False)
    print(OUT, df.shape, "| IA disponible :", bool(df.ai_available.iloc[0]))


if __name__ == "__main__":
    main()
