"""python -m src.features.run -> data/features/{segments_features, segment_map, anomaly_stats}.csv + shock_thresholds.json"""
import json

import pandas as pd

from src import config
from src.cleaning.passes import off_axis_m
from src.features.damage import add_damage_features
from src.features.locations import build_segment_map
from src.features.shock import add_shock_features
from src.stats.anomaly import add_anomaly
from src.stats.baseline import add_stat_baseline

REQUIRED = ["trip", "segment_id", "lat", "lon", "heading_deg", "speed_mean", "vrms_s1", "peak_s1",
            "quality", "duration_s", "span_m", "block_id", "t_start"]


def main():
    seg = pd.read_csv(config.SEGMENTS_FILE).sort_values(["trip", "t_start"]).reset_index(drop=True)
    missing = [c for c in REQUIRED if c not in seg.columns]
    if missing:
        raise SystemExit(f"Colonnes manquantes dans {config.SEGMENTS_FILE}: {missing}")
    assert not seg.duplicated(["trip", "segment_id"]).any(), "(trip, segment_id) non unique"
    passes = pd.read_csv(config.PROCESSED / "segment_passes.csv")          # produit par src.cleaning.run
    seg = seg.merge(passes[["trip", "segment_id", "pass_id", "direction"]], on=["trip", "segment_id"], how="left")
    seg["pass_id"] = seg["pass_id"].fillna(-1).astype(int)

    seg["off_axis_m"] = off_axis_m(seg)
    smap = build_segment_map(seg)
    seg, thresholds = add_shock_features(seg)
    seg = add_damage_features(seg, smap["location_id"])
    seg["n_trips_at_location"] = smap["n_trips_at_location"]
    seg = add_stat_baseline(seg, smap["location_id"])
    seg = add_anomaly(seg)

    config.FEATURES.mkdir(parents=True, exist_ok=True)
    smap[["trip", "segment_id", "location_id", "n_passes", "n_trips_at_location"]].to_csv(config.FEATURES / "segment_map.csv", index=False)
    seg.to_csv(config.FEATURES / "segments_features.csv", index=False)
    pd.concat([pd.DataFrame({"trip": seg.trip, "segment_id": seg.segment_id, "method": f"stat_{s}",
                             "score": seg[f"z_{s}"], "flag": seg[f"flag_{s}"]}) for s in config.SENSORS]
              ).to_csv(config.FEATURES / "anomaly_stats.csv", index=False)
    (config.FEATURES / "shock_thresholds.json").write_text(json.dumps(thresholds, indent=2))
    print(seg.groupby("trip")[["flag_s1", "level_s1", "shock_flag_s1"]].agg(
        lambda x: int((x > 0).sum())))
    print("lieux :", smap.location_id.nunique(), "| vus par >= 2 trajets :", int((smap.groupby("location_id").trip.nunique() >= 2).sum()))


if __name__ == "__main__":
    main()
