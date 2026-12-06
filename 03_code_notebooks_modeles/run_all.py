"""Point d'entree unique : enchaine toutes les etapes.

    python run_all.py --input <csv> [<csv> ...] --trip <nom> [<nom> ...]    # depuis les CSV bruts
    python run_all.py --input-dir data/raw                                  # tous les CSV d'un dossier
    python run_all.py                                                       # sans CSV : reprend data/processed/segments_20m.csv existant

Etapes : nettoyage et passages -> qualite -> features et references statistiques -> scores -> constats -> carte -> graphiques.
Chaque etape est la commande documentee dans le README ; l'enchainement s'arrete a la premiere erreur.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from src import config, energy  # noqa: E402  (energy : mesure de consommation par etape, voir src/energy.py)


def step(label: str, *args: str) -> None:
    t0 = time.time()
    print(f"\n=== {label} : python {' '.join(args)}", flush=True)
    with energy.track(label):      # duree + energie de l'etape -> data/results/energy_log.csv
        r = subprocess.run([sys.executable, *args], cwd=ROOT)
    if r.returncode:
        sys.exit(f"ECHEC a l'etape '{label}' (code {r.returncode}). Corriger puis relancer.")
    print(f"--- {label} ok ({time.time() - t0:.1f} s)", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", nargs="+", help="CSV bruts")
    ap.add_argument("--trip", nargs="+", help="noms de trajets (meme ordre que --input)")
    ap.add_argument("--input-dir", help="dossier de CSV bruts")
    a = ap.parse_args()

    if a.input or a.input_dir:
        cmd = ["-m", "src.cleaning.run"]
        cmd += ["--input", *a.input] if a.input else ["--input-dir", a.input_dir]
        if a.trip:
            cmd += ["--trip", *a.trip]
        step("1 nettoyage + passages", *cmd)
    elif not config.SEGMENTS_FILE.exists():      # respecte VORTEX_DATA (dossier de donnees alternatif)
        sys.exit(f"Aucun CSV donne et {config.SEGMENTS_FILE} absent : lancer avec --input ou --input-dir.")
    else:
        print(f"Pas de CSV donne : on reprend {config.SEGMENTS_FILE} existant.")

    step("2 qualite", "-m", "src.cleaning.quality_review")
    step("3 features + references statistiques", "-m", "src.features.run")
    step("4 tableau de scores", "-m", "src.stats.scoring")
    step("5 constats (critical, top 20)", "-m", "src.stats.findings")
    step("6 figure de scores", "-m", "src.stats.plot_scores")
    step("6b modele IA", "-m", "src.ml.model")
    step("7 comparaison statistique / IA", "-m", "app.comparison")
    step("8 carte interactive", "-m", "app.build")
    step("9 graphiques", "-m", "app.charts")
    print("\n=== 10 consommation energetique (journal : data/results/energy_log.csv)")
    energy.main()
    print("\nTermine. Carte : app/vibration_map.html | graphiques : app/charts.html | tables : data/features, data/results")


if __name__ == "__main__":
    main()
