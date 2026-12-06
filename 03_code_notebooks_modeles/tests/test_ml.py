"""Tests du modele IA (python tests/test_ml.py) : pas de fuite, pas d'entree interdite, contrat des fichiers, formule du Vrms."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import config, splits
from src.ml import features, model


def test_only_sensor_1_and_no_forbidden_inputs():
    assert config.SENSORS == ("s1",)
    bad = [c for c in features.BASE if c.startswith(("gyr", "T_thermo", "vrms", "rms", "acc_x2", "accx2"))]
    assert not bad, bad
    assert not any(c.endswith("2") and c.startswith("acc") for c in pd.read_csv(config.SEGMENTS_FILE, nrows=1).columns)


def test_target_encoding_excludes_own_pass():
    # lieu A : passage 1 = e^1, passage 2 = e^2, passage 3 = e^4. Pour le passage 1, la mediane ne doit venir que de 2 et 3.
    df = pd.DataFrame([dict(location_id="A", pass_id=p, rms_x=v) for p, v in ((1, np.e ** 1), (2, np.e ** 2), (3, np.e ** 4))])
    te = features.loc_target_encoding(df, pd.Series(True, index=df.index), "rms_x", min_obs=2)
    assert np.isclose(te[0], 3.0), te[0]
    assert np.isclose(te[2], 1.5), te[2]
    df2 = pd.concat([df, pd.DataFrame([dict(location_id="A", pass_id=9, rms_x=1.0)])], ignore_index=True)
    mask = pd.Series([True, True, True, False], index=df2.index)
    assert np.isclose(features.loc_target_encoding(df2, mask, "rms_x", min_obs=2)[3], 2.0)


def test_windows_vrms_is_formula_of_the_three_axes():
    w = pd.read_csv(config.WINDOWS_FILE, nrows=20000)
    ok = w[w.quality == "ok"]
    assert np.allclose(ok.vrms, np.sqrt(ok.rms_x ** 2 + ok.rms_y ** 2 + ok.rms_z ** 2), rtol=1e-3)
    step = np.diff(w[w.trip == w.trip.iloc[0]].t_start.iloc[:50])
    assert np.allclose(np.median(step), config.WINDOW_STEP_S, atol=0.01), "pas de glissement"


def test_ai_vrms_is_formula_of_predicted_axes():
    p = pd.read_csv(config.RESULTS / "predictions.csv").dropna(subset=["vrms_pred"])
    assert np.allclose(p.vrms_pred, np.sqrt(p.pred_rms_x ** 2 + p.pred_rms_y ** 2 + p.pred_rms_z ** 2), rtol=1e-3, atol=3e-5)


def test_predictions_contract():
    p = pd.read_csv(config.RESULTS / "predictions.csv")
    assert {"trip", "segment_id", "model", "vrms_measured", "vrms_pred", "sensor", "split", "held_out_pass", "anomaly"} <= set(p.columns)
    assert set(p.sensor) == {"s1"}
    assert not p.duplicated(["trip", "segment_id", "sensor"]).any(), "un troncon predit deux fois"
    t_ids = set(p.loc[p.split.eq("test"), "held_out_pass"])
    assert t_ids == set(splits.test_passes()), (t_ids, splits.test_passes())
    assert p.vrms_pred.dropna().gt(0).all()
    assert p.vrms_pred.notna().mean() > 0.97, "couverture IA trop basse"


def test_no_leakage_between_validation_and_test_passes():
    v, t = set(splits.valid_passes()), set(splits.test_passes())
    assert not (v & t) and t, (v, t)
    seg = splits.load_segments(only_ok=False)
    for _, tr, te in splits.validation_folds(seg):
        assert not (set(seg.loc[tr, "pass_id"]) & set(seg.loc[te, "pass_id"]))
        assert not (set(seg.loc[tr, "pass_id"]) & t), "passage de test dans l'apprentissage"


def test_same_rows_as_stats():
    ai, st = pd.read_csv(config.RESULTS / "predictions.csv"), pd.read_csv(config.RESULTS / "predictions_stats.csv").query("model == 'stat_final'")
    a, b = ai[ai.sensor == "s1"], st[st.sensor == "s1"]
    assert set(zip(a.trip, a.segment_id)) == set(zip(b.trip, b.segment_id)) or len(set(zip(a.trip, a.segment_id)) ^ set(zip(b.trip, b.segment_id))) <= 3


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f(); print("PASS", name)
