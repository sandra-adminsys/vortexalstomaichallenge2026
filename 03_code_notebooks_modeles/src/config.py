"""Chemins et parametres centralises : AUCUN chemin en dur ailleurs.

Pour un nouveau jeu de donnees :
  * nouveau CSV   -> juste un nouveau chemin :  python -m src.cleaning.run --input <csv> --trip <nom>
  * colonnes renommees -> corriger UNIQUEMENT COLUMN_ALIASES ci-dessous
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("VORTEX_DATA", ROOT / "data"))      # le notebook peut pointer ailleurs (cellule parametres)
RAW = DATA / "raw"                    # CSV bruts (hors git)
PROCESSED = DATA / "processed"
TRIPS_DIR = PROCESSED / "trips"       # une sortie par trajet (reprise incrementale)
FEATURES = DATA / "features"
RESULTS = DATA / "results"
DOCS = ROOT / "docs"
REPORTS = ROOT / "reports"
MODELS = ROOT / "models"

SEGMENTS_FILE = PROCESSED / "segments_20m.csv"
STOPS_FILE = PROCESSED / "stops.csv"
WINDOWS_FILE = PROCESSED / "windows_1s.csv"      # fenetres glissantes de 1 s (cible du modele IA)

# Capteurs EXPLOITES. Reponse d'Alstom : l'accelerometre 2 (accx2, accy2, accz2) est instrumente mais pas utilise, ses donnees
# ne doivent pas etre exploitees. Seul le capteur 1 (accx1, accy1, accz1) entre dans les indicateurs, les anomalies et l'IA.
SENSORS = ("s1",)
WINDOW_S = 1.0                  # fenetre glissante du Vrms (reponse d'Alstom : V_RMS sur fenetre glissante de 1 s)
WINDOW_STEP_S = 0.5             # pas de glissement

# --- schema ------------------------------------------------------------------------------
# nom attendu par le code  <-  noms alternatifs acceptes dans un CSV (renomme automatiquement)
COLUMN_ALIASES = {
    "time": ["timestamp", "gps_time"],
    "latitude": ["lat"],
    "longitude": ["lon", "lng"],
    "altitude": ["alt"],
    "speed": ["vitesse"],
}

# colonnes du contrat segments_20m.csv (vue d'ensemble de l'equipe) : toutes obligatoires
SEGMENT_CONTRACT = [
    "trip", "segment_id", "dist_start_m", "t_start", "t_end", "duration_s", "n_samples",
    "lat", "lon", "lat_start", "lon_start", "lat_end", "lon_end", "speed_mean", "speed_std",
    "heading_deg", "coverage", "has_saturation", "has_gap",
    "vrms_s1", "peak_s1", "crest_s1",
    "quality", "quality_reasons",
]
STOP_CONTRACT = ["trip", "stop_id", "t_start", "t_end", "duration_s", "lat", "lon", "vrms_s1"]
