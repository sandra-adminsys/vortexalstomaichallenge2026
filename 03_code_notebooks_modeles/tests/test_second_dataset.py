"""python tests/test_second_dataset.py : prepare l'arrivee du second jeu de donnees.

Simule, a partir de data/processed/segments_20m.csv (aucun CSV brut necessaire) :
  1. le meme train un AUTRE JOUR       -> nouvelle sortie, passages 9..16, passages 1..8 inchanges
  2. un AUTRE TRAIN au meme moment     -> sortie separee (les deux rames ne sont jamais melangees)
  3. les noms de trajet automatiques   -> 'T2-B1-TM2' lu dans le nom du fichier ; jamais d'ecrasement silencieux
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas as pd

from src import config
from src.cleaning import run as R
from src.cleaning.metro_cleaning import Config
from src.cleaning.passes import assign_passes
from src.cleaning.schema import SchemaError

seg_all = pd.read_csv(config.SEGMENTS_FILE)
d_all, P_all, _ = assign_passes(seg_all)
print(f"jeu actuel : {seg_all.trip.nunique()} trajets, {len(P_all)} passages, {d_all.sortie.nunique()} sortie(s)")
# la simulation part de la 1re sortie seulement (si le second jeu est deja nettoye, il est ignore ici)
seg = seg_all[seg_all.trip.isin(d_all[d_all.sortie == 1].trip.unique())].reset_index(drop=True)
d0, P0, _ = assign_passes(seg)
n0 = len(P0)
assert d0.sortie.nunique() == 1, "la 1re sortie doit rester une seule sortie"


def shifted(df, dt_s, rename):
    out = df.copy()
    out[["t_start", "t_end"]] += dt_s
    out["trip"] = out.trip.map(rename)
    return out


def same_ids_for_original(d_all):
    a = d0.set_index(["trip", "segment_id"]).pass_id
    b = d_all.set_index(["trip", "segment_id"]).pass_id.reindex(a.index)
    return (a == b).all()


# 1. meme train, deux jours plus tard (noms suffixes _20260826 comme le ferait le nommage automatique)
day2 = shifted(seg, 2 * 86400, lambda t: f"{t}_20260826")
d, P, _ = assign_passes(pd.concat([seg, day2], ignore_index=True))
assert d.sortie.nunique() == 2, d.sortie.unique()
assert same_ids_for_original(d), "les passages du premier jour ont change"
new = P[P.sortie == 2]
assert len(new) == n0 and new.pass_id.min() == n0 + 1, new[["pass_id", "sortie"]]
print(f"  1. autre jour  : {len(P)} passages ({n0} + {len(new)}), passages 1..{n0} inchanges  OK")

# 2. un autre train (T1) qui roule en meme temps, decale de 3 minutes sur la ligne
other = shifted(seg, 180, lambda t: "T1" + t[2:] if t.startswith("T2") else "T1-" + t)
d, P, _ = assign_passes(pd.concat([seg, other], ignore_index=True))
assert d.sortie.nunique() == 2
assert same_ids_for_original(d), "les passages du train 2 ont change a cause du train 1"
assert (P.groupby("sortie").size() == n0).all(), P.groupby("sortie").size()
print(f"  2. autre train : 2 sorties, {n0} passages chacune, train 2 inchange  OK")

# 3. noms de trajet
cases = {"Metro de Pau 1970-01-01 2 M1-B1-TM2.csv": "T2-B1-TM2", "Metro de Pau 2026-08-25 2 M1-B2-TM1.csv": "T2-B2-TM1",
         "Metro de Pau 2026-09-29 1 DM2-B1-TM1.csv": "T1-B1-TM1", "autre_fichier.csv": "autre_fichier"}
for name, want in cases.items():
    assert R.default_trip_name(Path(name)) == want, (name, R.default_trip_name(Path(name)))
with tempfile.TemporaryDirectory() as tmp:
    config.PROCESSED = Path(tmp)
    (Path(tmp) / "cleaning_report_T2-B1-TM2.json").write_text(json.dumps({"source_file": "jour1.csv"}))
    csv = Path(tmp) / "Metro de Pau 2026-08-26 2 M1-B1-TM2.csv"            # meme capteur, autre fichier
    pd.DataFrame({"time": [1787776854.0 + i for i in range(10)]}).to_csv(csv, sep=";", index=False)   # 26/08/2026 UTC
    cfg = Config()
    assert R.resolve_trip_name(Path("jour1.csv"), "T2-B1-TM2", {}, cfg) == "T2-B1-TM2"    # relance du meme fichier : OK
    auto = R.resolve_trip_name(csv, None, {}, cfg)
    assert auto == "T2-B1-TM2_20260826", auto                                          # date reelle (champ time) ajoutee
    try:
        R.resolve_trip_name(csv, "T2-B1-TM2", {}, cfg)
        raise SystemExit("ECHEC : un trajet existant aurait ete ecrase")
    except SchemaError as e:
        print("  3. ecrasement refuse :", str(e)[:70], "...")
    assert R.resolve_trip_name(csv, "T2-B1-TM2", {}, cfg, overwrite=True) == "T2-B1-TM2"
print("TOUS LES TESTS OK")
