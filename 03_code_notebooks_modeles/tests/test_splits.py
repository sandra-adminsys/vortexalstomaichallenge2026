"""python tests/test_splits.py : verifie que les decoupages par passage ne fuient pas."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.splits import leave_one_direction_out, leave_one_pass_out, load_segments, split_by_pass, check_no_leakage

df = load_segments()
print(f"{len(df)} troncons ok en passage, {df.pass_id.nunique()} passages, trajets : {df.trip.nunique()}")

# 1. leave-one-pass-out : pas de fuite, train + test = tout, les 3 capteurs sont ensemble en test
# un passage contient tous les enregistreurs DU MEME JOUR (vendredi : 3, samedi : 4 ; jeu complet : 3 puis 4)
from src import config
import pandas as pd
_P = pd.read_csv(config.PROCESSED / "passes.csv"); _day = dict(zip(_P.pass_id, _P.start_utc.str[:10]))
_trips_of_day = df.groupby(df.pass_id.map(_day)).trip.agg(lambda x: set(x))
for p, tr, te in leave_one_pass_out(df):
    assert len(tr) + len(te) == len(df)
    assert set(df.loc[te, "pass_id"]) == {p}
    # tous les enregistreurs de la sortie du passage (meme jour, meme rame) doivent etre ensemble en test
    assert set(df.loc[te, "trip"]) == _trips_of_day[_day[p]], f"passage {p} : un capteur de sa sortie manque en test"
    print(f"  passage {p}: train {len(tr)} / test {len(te)}  ({', '.join(f'{t}:{n}' for t, n in df.loc[te].trip.value_counts().items())})")

# 2. sens : un sens en test, l'autre en train
for d, tr, te in leave_one_direction_out(df):
    assert set(df.loc[te, "direction"]) == {d} and d not in set(df.loc[tr, "direction"])
    print(f"  sens {d} en test: train {len(tr)} / test {len(te)}")

# 3. le controle de fuite DETECTE bien une fuite
tr, te = split_by_pass(df, [1])
try:
    check_no_leakage(df, tr.union(te[:5]), te)
    raise SystemExit("ECHEC : la fuite volontaire n'a pas ete detectee")
except AssertionError as e:
    print("fuite volontaire detectee :", e)
print("TOUS LES TESTS OK")
