"""Test de relance : python tests/test_rerun.py <csv_brut_existant>

1. copie RENOMMEE d'un CSV + autre --trip      -> memes resultats que l'original (aucune dependance au nom)
2. colonne obligatoire manquante                 -> arret precoce, code 2, message clair
3. colonne renommee ('latitude' -> 'lat')        -> accepte via config.COLUMN_ALIASES
4. doublon (trip, segment_id)                    -> SchemaError
Tout s'ecrit dans un dossier temporaire : data/processed n'est pas touche.
"""
import io
import shutil
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import config
from src.cleaning import run
from src.cleaning.schema import SchemaError, validate_segments


def sandbox(tmp: Path):
    config.PROCESSED = tmp
    config.TRIPS_DIR = tmp / "trips"
    config.SEGMENTS_FILE = tmp / "segments_20m.csv"
    config.STOPS_FILE = tmp / "stops.csv"
    config.WINDOWS_FILE = tmp / "windows_1s.csv"


def call(args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = run.main(args)
    return code, out.getvalue(), err.getvalue()


def main(src_csv):
    src = Path(src_csv)
    results = []
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        # ---- 1. original puis copie renommee
        sandbox(tmp / "a")
        code, o, e = call(["--input", str(src), "--trip", "orig"])
        a = pd.read_csv(config.SEGMENTS_FILE)
        sandbox(tmp / "b")
        renamed = tmp / "nouveau_jeu_donnees_XYZ.csv"
        shutil.copy(src, renamed)
        code2, o, e = call(["--input", str(renamed), "--trip", "second_jeu"])
        b = pd.read_csv(config.SEGMENTS_FILE)
        same = len(a) == len(b) and (a.drop(columns="trip").fillna(-1).values == b.drop(columns="trip").fillna(-1).values).all()
        results.append(("1. copie renommee, autre nom de trajet", code == 0 and code2 == 0 and same,
                        f"{len(a)} troncons vs {len(b)} ; valeurs identiques : {same} ; trip = {b.trip.unique().tolist()}"))
        # ---- petit extrait pour les cas d'erreur
        head = pd.read_csv(src, sep=";", nrows=60000)
        sandbox(tmp / "c")
        miss = tmp / "sans_accz1.csv"
        head.drop(columns=["accz1"]).to_csv(miss, sep=";", index=False)
        code, o, e = call(["--input", str(miss), "--trip", "x"])
        results.append(("2. colonne accz1 manquante", code == 2 and "accz1" in e, f"code {code} ; message : {e.strip()[:160]}"))
        # ---- 3. alias
        al = tmp / "alias.csv"
        head.rename(columns={"latitude": "lat", "longitude": "lon"}).to_csv(al, sep=";", index=False)
        code, o, e = call(["--input", str(al), "--trip", "alias"])
        results.append(("3. latitude/longitude renommees lat/lon", code == 0, f"code {code} ; {e.strip()[:120]}"))
        # ---- 4. doublon
        try:
            validate_segments(pd.concat([a, a]))
            results.append(("4. doublon (trip, segment_id)", False, "non detecte"))
        except SchemaError as ex:
            results.append(("4. doublon (trip, segment_id)", True, str(ex)[:110]))
    ok = all(r[1] for r in results)
    for name, passed, detail in results:
        print(("PASS " if passed else "FAIL ") + name + "  |  " + detail)
    print("TOUS LES TESTS OK" if ok else "ECHEC")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
