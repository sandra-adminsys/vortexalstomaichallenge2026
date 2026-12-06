"""python tests/test_levels.py : verifie les niveaux d'anomalie watch / critical (src/stats/anomaly.py)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import config
from src.stats import anomaly

d = pd.read_csv(config.FEATURES / "segments_features.csv")

# 1. inclusion : critical (2) est inclus dans watch (1) ; seuls les troncons ok sont signales
for s in config.SENSORS:
    assert ((d[f"level_{s}"] == 2) <= d[f"flag_{s}"]).all(), f"{s}: critical hors watch"
    assert (d.loc[d[f"level_{s}"] > 0, "quality"] == "ok").all(), f"{s}: troncon non ok signale"
    assert (d[f"flag_{s}"] == (d[f"level_{s}"] > 0)).all()
assert d.stat_level.eq(d[[f"level_{s}" for s in config.SENSORS]].max(axis=1)).all()
assert (d.stat_flag == d.flag_s1).all(), "stat_flag (contrat) a change"

# 2. confirmation recalculee independamment : chaque critical a un AUTRE trajet en watch au meme lieu et passage
for s in config.SENSORS:
    crit = d[d[f"level_{s}"] == 2]
    for _, r in crit.iterrows():
        other = d[(d.location_id == r.location_id) & (d.pass_id == r.pass_id) & (d.trip != r.trip) & d[f"flag_{s}"]]
        assert len(other) > 0, f"{s}: critical sans confirmation : {r.trip} {r.segment_id}"
    # et la valeur de z est au-dessus du seuil strict (une fois, ou deux consecutifs)
    assert (crit[f"z_{s}"] > anomaly.CRIT_PAIR).all()

# 3. pas de confirmation possible hors passage (pass_id = -1) -> jamais critical
assert (d.loc[d.pass_id < 0, "stat_level"] < 2).all()

print({s: d[f"level_{s}"].value_counts().sort_index().to_dict() for s in config.SENSORS}, "stat_level:",
      d.stat_level.value_counts().sort_index().to_dict())
print("TOUS LES TESTS OK")
