"""Figure au format du sujet : (1) reel vs predit, (2) distribution des erreurs, (3) MAE et RMSE ; validation et test separes.
python -m src.stats.plot_scores [modele ...]   (defaut : stat_rec stat_final stat_loc stat_bin) -> reports/score_stats_s1.png"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src import config


def main(models=("stat_rec", "stat_final", "stat_loc", "stat_bin"), sensor="s1"):
    pred = pd.read_csv(config.RESULTS / "predictions_stats.csv").query("sensor == @sensor and model in @models").dropna(subset=["vrms_pred"])
    tab = pd.read_csv(config.RESULTS / "cv_metrics_stats.csv").query("sensor == @sensor and held_out_pass == 'ALL' and model in @models")
    fig, ax = plt.subplots(2, 3, figsize=(15, 8.5))
    for row, split in enumerate(("validation", "test")):
        p, t = pred[pred.split == split], tab[tab.split == split].set_index("model").loc[list(models)]
        lim = [0, p.vrms_measured.quantile(.995)]
        for m in models:
            q = p[p.model == m]
            ax[row, 0].scatter(q.vrms_measured, q.vrms_pred, s=3, alpha=.35, label=m)
            ax[row, 1].hist((q.vrms_measured - q.vrms_pred).clip(-.3, .3), bins=80, histtype="step", label=m)
        ax[row, 0].plot(lim, lim, "k--", lw=1)
        ax[row, 0].set(xlim=lim, ylim=lim, xlabel=f"Vrms mesure {sensor} (g)", ylabel="Vrms predit (g)", title=f"{split} : reel vs predit")
        ax[row, 0].legend(markerscale=4)
        ax[row, 1].axvline(0, c="k", lw=.8)
        ax[row, 1].set(xlabel="erreur = mesure - predit (g)", title=f"{split} : distribution des erreurs")
        x = np.arange(len(models))
        ax[row, 2].bar(x - .2, t.mae, .4, label="MAE"); ax[row, 2].bar(x + .2, t.rmse, .4, label="RMSE")
        ax[row, 2].set(xticks=x, xticklabels=models, ylabel="g", title=f"{split} : MAE et RMSE"); ax[row, 2].legend()
    fig.suptitle(f"Reference statistique - capteur {sensor[1]} - passages laisses de cote")
    fig.tight_layout(); fig.savefig(config.REPORTS / f"score_stats_{sensor}.png", dpi=110)


if __name__ == "__main__":
    main(tuple(sys.argv[1:]) or ("stat_rec", "stat_final", "stat_loc", "stat_bin"))
