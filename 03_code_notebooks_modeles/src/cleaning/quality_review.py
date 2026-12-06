"""Revue qualite : python -m src.cleaning.quality_review -> reports/dq_tables.json + 2 figures.
Chiffres cites dans 02_methodologie/donnees_et_qualite.md."""
import glob
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src import config
from src.cleaning.metro_cleaning import haversine_m

COLORS = {"ok": "#2a9d8f", "suspect": "#e9c46a", "bad": "#e76f51"}


def same_run_check(seg: pd.DataFrame) -> dict:
    """Les trajets sont-ils la meme sortie ? Distance entre les positions de deux trajets aux memes instants."""
    out, trips = {}, list(seg.trip.unique())
    for i, a in enumerate(trips):
        for b in trips[i + 1:]:
            A, B = (seg[seg.trip == t].sort_values("t_start") for t in (a, b))
            tb = B.t_start.to_numpy()
            ra = A[(A.t_start >= tb.min()) & (A.t_start <= tb.max())]
            j = np.searchsorted(tb, ra.t_start).clip(1, len(tb) - 1)
            active = np.minimum(abs(tb[j] - ra.t_start), abs(tb[j - 1] - ra.t_start)) < 5      # b a un troncon a +-5 s
            d = haversine_m(ra.lat, ra.lon, np.interp(ra.t_start, tb, B.lat), np.interp(ra.t_start, tb, B.lon))[active.to_numpy()]
            out[f"{a} vs {b}"] = {"n_compared": int(len(d)), "median_distance_m": round(float(np.median(d)), 1),
                                  "pct_within_100m": round(float(100 * (d < 100).mean()), 1)}
    return out


def main():
    seg = pd.read_csv(config.SEGMENTS_FILE)
    rep = {r["trip"]: r for r in (json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(str(config.PROCESSED / "cleaning_report_*.json"))))}
    ok = seg[seg.quality == "ok"]
    q = seg.groupby("trip")["quality"].value_counts().unstack(fill_value=0)
    q["pct_ok"] = (100 * q["ok"] / q.sum(axis=1)).round(1)
    reasons = seg[seg.quality != "ok"].assign(r=lambda d: d.quality_reasons.str.split(";")).explode("r").groupby(["trip", "r"]).size().unstack(fill_value=0)
    out = {
        "quality": q.reset_index().to_dict("records"),
        "reasons": reasons.reset_index().to_dict("records"),
        "bad_without_signal_pct": seg[seg.quality == "bad"].groupby("trip")["quality_reasons"].apply(lambda x: round(100 * x.str.contains("no_filtered_signal").mean(), 1)).to_dict(),
        "gaps": {t: {k: r[k] for k in ("rows_raw", "gaps_over_1s", "largest_gap_s", "n_blocks", "duration_s")} for t, r in rep.items()},
        "same_run_check": same_run_check(seg),
        "median_vrms_peak": ok.groupby("trip")[["vrms_s1", "peak_s1"]].median().round(3).to_dict("index"),
        "peak_max_g": {"s1": round(float(ok.peak_s1.max()), 2)},
    }
    config.REPORTS.mkdir(exist_ok=True)
    (config.REPORTS / "dq_tables.json").write_text(json.dumps(out, indent=1, default=str, ensure_ascii=False), encoding="utf-8")

    fig, axes = plt.subplots(seg.trip.nunique(), 1, figsize=(11, 1.4 * seg.trip.nunique() + 1))
    for a, (t, g) in zip(np.atleast_1d(axes), seg.groupby("trip")):
        a.scatter(g.dist_start_m / 1000, np.zeros(len(g)), c=g.quality.map(COLORS), s=6, marker="|")
        a.set_yticks([]); a.set_ylabel(t, rotation=0, ha="right", va="center")
    np.atleast_1d(axes)[-1].set_xlabel("distance cumulee (km) - vert ok, jaune suspect, rouge bad")
    fig.tight_layout(); fig.savefig(config.REPORTS / "dq_quality_timeline.png", dpi=110); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(12, 5))
    for t, g in seg.groupby("trip"):
        ax[0].scatter(g.lon, g.lat, s=2, label=t)
    ax[0].set(title="Traces GPS par trajet"); ax[0].legend(markerscale=6)
    for t, g in ok.groupby("trip"):
        ax[1].scatter(g.speed_mean, g.vrms_s1, s=2, label=t)
    ax[1].set(xlabel="vitesse (km/h)", ylabel="Vrms capteur 1 (g)", title="Vrms du capteur 1 selon la vitesse (troncons ok)")
    fig.tight_layout(); fig.savefig(config.REPORTS / "dq_tracks_and_sensors.png", dpi=110); plt.close(fig)
    print(json.dumps({k: out[k] for k in ("same_run_check", "median_vrms_peak")}, indent=1))


if __name__ == "__main__":
    main()
