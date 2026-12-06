"""Consommation energetique du pipeline (mesure par etape).

Usage :
    from src import energy
    with energy.track("6b modele IA"):
        ...                                   # le code a mesurer
    python -m src.energy                      # tableau recapitulatif (derniere mesure de chaque etape)

Mesure : codecarbon en mode hors ligne (aucun appel reseau, pays fixe = France) quand il est installe.
Sinon, ou si la mesure echoue, on garde la duree et une ESTIMATION (duree x puissance supposee), marquee
`source = estimation`. La mesure ne doit jamais faire echouer le pipeline.

Les mesures s'ajoutent a data/results/energy_log.csv (une ligne par etape et par execution).
Ce sont des ordres de grandeur : codecarbon estime la puissance du processeur (TDP / compteurs), pas la prise.
"""
from __future__ import annotations

import csv
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from src import config

COUNTRY_ISO = "FRA"          # intensite carbone du reseau electrique utilisee par codecarbon
ASSUMED_POWER_W = 30.0       # puissance supposee si codecarbon est absent (portable, charge moyenne)
GRID_G_PER_KWH = 55.0        # gCO2e/kWh (ordre de grandeur France), utilise seulement pour les estimations
FIELDS = ["stage", "start_utc", "duration_s", "energy_kwh", "emissions_kg", "source"]


def log_path() -> Path:
    return config.RESULTS / "energy_log.csv"


def _append(row: dict) -> None:
    p = log_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    new = not p.exists()
    with open(p, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def _make_tracker(stage: str):
    """Retourne un tracker codecarbon hors ligne, ou None s'il n'est pas utilisable."""
    try:
        from codecarbon import OfflineEmissionsTracker
        return OfflineEmissionsTracker(
            project_name=f"vortex-{stage}"[:60], country_iso_code=COUNTRY_ISO,
            save_to_file=False, log_level="error", measure_power_secs=5, allow_multiple_runs=True)
    except Exception:
        return None


@contextmanager
def track(stage: str):
    """Mesure la duree et l'energie du bloc ; ecrit une ligne dans energy_log.csv. Ne leve jamais d'erreur de mesure."""
    start = datetime.now(timezone.utc).isoformat(timespec="seconds")
    t0 = time.perf_counter()
    tracker = _make_tracker(stage)
    started = False
    if tracker is not None:
        try:
            tracker.start()
            started = True
        except Exception:
            tracker = None
    try:
        yield
    finally:
        dur = time.perf_counter() - t0
        energy = emissions = None
        source = "estimation"
        if started:
            try:
                emissions = tracker.stop()                       # kg CO2e
                data = getattr(tracker, "final_emissions_data", None)
                energy = getattr(data, "energy_consumed", None)  # kWh
                if energy is not None and energy > 0:
                    source = "codecarbon"
                else:
                    energy = None
            except Exception:
                energy = None
        if energy is None:
            energy = ASSUMED_POWER_W * dur / 3.6e6
            emissions = energy * GRID_G_PER_KWH / 1000.0
            source = "estimation"
        try:
            _append(dict(stage=stage, start_utc=start, duration_s=round(dur, 2),
                         energy_kwh=f"{energy:.8f}", emissions_kg=f"{(emissions or 0):.8f}", source=source))
        except Exception:
            pass


def load():
    """Journal complet (DataFrame) ; vide si aucune mesure."""
    import pandas as pd
    p = log_path()
    if not p.exists():
        return pd.DataFrame(columns=FIELDS)
    return pd.read_csv(p)


def summary():
    """Derniere mesure de chaque etape, avec Wh et gCO2e pour la lecture."""
    d = load()
    if d.empty:
        return d
    d = d.sort_values("start_utc").groupby("stage", as_index=False).last()
    d["energie_Wh"] = (d.energy_kwh * 1000).round(3)
    d["CO2e_g"] = (d.emissions_kg * 1000).round(3)
    return d[["stage", "duration_s", "energie_Wh", "CO2e_g", "source"]]


def main() -> int:
    s = summary()
    if s.empty:
        print("Aucune mesure : lancer run_all.py ou les cellules du notebook avec RERUN.")
        return 0
    print(s.to_string(index=False))
    tot = s[["duration_s", "energie_Wh", "CO2e_g"]].sum()
    print(f"\nTotal : {tot.duration_s / 60:.1f} min, {tot.energie_Wh:.2f} Wh, {tot.CO2e_g:.2f} gCO2e")
    print("Ordres de grandeur : codecarbon estime la puissance du processeur ; ce n'est pas une mesure a la prise.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
