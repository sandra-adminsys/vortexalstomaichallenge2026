"""Controles de coherence, troncons critical et top 20 des lieux. python -m src.stats.findings
Sorties : reports/vrms_vs_speed.png, reports/anomaly_z_hist.png, data/features/critical_segments.csv, top20_flagged_locations.csv"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src import config


def two_panel(path, draw, title):
    fig, ax = plt.subplots(1, len(config.SENSORS), figsize=(6 * len(config.SENSORS), 4.5), squeeze=False)
    for a, s in zip(ax[0], config.SENSORS):
        draw(a, s)
        a.set_title(title.format(s=s[1]))
    ax[0][0].legend()
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)


def main():
    d = pd.read_csv(config.FEATURES / "segments_features.csv")
    d["t"] = d.trip.str.extract(r"(B\d-TM\d)")
    config.REPORTS.mkdir(exist_ok=True)
    moving = d[d.quality.eq("ok") & d.speed_mean.ge(10)]

    def vs_speed(a, s):
        for t, g in moving.groupby("t"):
            b = g.groupby("speed_bin")[f"vrms_{s}"].median()
            a.plot(b.index, b.values, marker="o", label=t)
        a.set(xlabel="vitesse (km/h)", ylabel="Vrms (g)"); a.grid(alpha=.3)

    def z_hist(a, s):
        for t, g in d.groupby("t"):
            a.hist(g[f"z_{s}"].clip(-8, 12).dropna(), bins=80, histtype="step", label=t)
        a.axvline(3, c="orange", ls="--"); a.axvline(4, c="r", ls="--"); a.set_xlabel("z")

    two_panel(config.REPORTS / "vrms_vs_speed.png", vs_speed, "Vrms median vs vitesse - capteur {s} (arrets exclus)")
    two_panel(config.REPORTS / "anomaly_z_hist.png", z_hist, "Score z robuste - capteur {s}")

    # critical (niveau 2) : signales fort ET confirmes par un autre capteur
    crit = d[d.stat_level.eq(2)].copy()
    cols = ["trip", "segment_id", "location_id", "pass_id", "direction", "lat", "lon", "speed_mean", "z_s1", "vrms_s1", "peak_s1"]
    crit[cols].sort_values(["pass_id", "trip", "segment_id"]).round(4).to_csv(config.FEATURES / "critical_segments.csv", index=False)

    # top 20 des lieux : critical d'abord, puis nombre de passages et de trajets qui signalent
    g = d[d.stat_level.ge(1)].groupby("location_id").agg(
        lat=("lat", "mean"), lon=("lon", "mean"), n_flagged=("trip", "size"), n_critical=("stat_level", lambda x: int((x == 2).sum())),
        n_trips=("trip", "nunique"), n_passes=("pass_id", "nunique"), z1_max=("z_s1", "max"),
        vrms1_max=("vrms_s1", "max"), peak1_max=("peak_s1", "max"), speed=("speed_mean", "mean"))
    g["score"] = g.n_critical * 100 + g.n_passes * 10 + g.n_trips * 5 + g.n_flagged
    g.sort_values(["score", "z1_max"], ascending=False).head(20).round(4).to_csv(config.FEATURES / "top20_flagged_locations.csv")
    print(f"troncons critical : {len(crit)} | lieux distincts : {crit.location_id.nunique()}")


if __name__ == "__main__":
    main()
