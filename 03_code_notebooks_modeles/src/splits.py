"""Decoupages train/test PAR PASSAGE : jamais de decoupage aleatoire des lignes, ni par trajet.

Un passage a le meme pass_id dans les 3 capteurs (meme sortie, voir 02_methodologie/donnees_et_qualite.md section 7) : le test contient les
3 capteurs d'un passage et le train aucun. Chaque split passe par check_no_leakage.

PROTOCOLE COMMUN stats / IA, detail dans 02_methodologie/evaluation_et_resultats.md. Il vaut pour UN jour comme pour le jeu COMPLET
(vendredi + samedi : le sujet demande de traiter l'ensemble des deux jeux) :
  TEST FINAL : les 2 derniers passages COMPLETS dans le temps DE CHAQUE JOUR (un par sens), jamais utilises pour choisir ou regler.
               Vendredi seul : passages 7 et 8 (comme avant). Jeu complet : 7 et 8 (vendredi) + les 2 derniers du samedi.
  VALIDATION : passages restants, laisses de cote par plis de passages entiers (N_FOLDS = 6 plis au plus ; avec 6 passages ou
               moins, un passage par pli = leave-one-pass-out). Pour le test final, apprentissage = tous les passages de validation.
Limite : deux passages voisins se ressemblent ; un test sur un autre jour sera plus severe (voir leave_one_day_out).
"""
import pandas as pd

from src import config

TEST_PER_DAY = 2
N_FOLDS = 6
TEST_PASSES = (7, 8)                  # valeurs par defaut quand passes.csv est absent (jeu du vendredi)
VALID_PASSES = (1, 2, 3, 4, 5, 6)


def protocol() -> tuple[tuple, tuple]:
    """(passages de validation, passages de test), derives de data/processed/passes.csv : les TEST_PER_DAY derniers passages
    (complets) de chaque jour UTC sont en test, tous les autres en validation."""
    f = config.PROCESSED / "passes.csv"
    if not f.exists():
        return VALID_PASSES, TEST_PASSES
    P = pd.read_csv(f).sort_values("t_start")
    P["day"] = pd.to_datetime(P.t_start, unit="s").dt.date
    full = P[~P.partial] if "partial" in P else P            # un passage partiel (fin de journee) ne sert pas de test, il reste en validation
    test = tuple(sorted(int(p) for p in full.groupby("day").tail(TEST_PER_DAY).pass_id))
    valid = tuple(sorted(int(p) for p in set(P.pass_id) - set(test)))
    return valid, test


def test_passes() -> tuple:
    return protocol()[1]


def valid_passes() -> tuple:
    return protocol()[0]


def load_segments(only_ok=True) -> pd.DataFrame:
    """Troncons avec pass_id et direction, hors depot (pass_id = -1) ; seulement les ok par defaut."""
    df = pd.read_csv(config.SEGMENTS_FILE).merge(pd.read_csv(config.PROCESSED / "segment_passes.csv"),
                                                 on=["trip", "segment_id"], how="left", validate="one_to_one")
    df = df[df.pass_id >= 0]
    return (df[df.quality == "ok"] if only_ok else df).reset_index(drop=True)


def check_no_leakage(df: pd.DataFrame, train, test) -> None:
    both = set(df.loc[train, "pass_id"]) & set(df.loc[test, "pass_id"])
    if both:
        raise AssertionError(f"Fuite : passages {sorted(both)} presents dans train ET test")
    if len(train) == 0 or len(test) == 0:
        raise AssertionError("train ou test vide")


def _split(df, test_mask, pool_mask=None):
    """(idx_train, idx_test) : lignes de `pool_mask` (defaut : toutes) separees selon `test_mask`, avec controle de fuite."""
    pool = pd.Series(True, index=df.index) if pool_mask is None else pool_mask
    train, test = df.index[pool & ~test_mask], df.index[pool & test_mask]
    check_no_leakage(df, train, test)
    return train, test


def split_by_pass(df: pd.DataFrame, test_passes):
    return _split(df, df.pass_id.isin(list(test_passes)))


def leave_one_pass_out(df: pd.DataFrame):
    """(passage, idx_train, idx_test) : un passage entier (3 capteurs) en test."""
    for p in sorted(df.pass_id.unique()):
        yield (int(p), *split_by_pass(df, [p]))


def leave_one_direction_out(df: pd.DataFrame):
    """Test plus dur : tous les passages d'un sens en test."""
    for d in sorted(df.direction.dropna().unique()):
        yield (d, *_split(df, df.direction.eq(d)))


def validation_folds(df: pd.DataFrame):
    """(pli, idx_train, idx_val) : passages de validation repartis en <= N_FOLDS plis (un passage par pli s'il y en a <= N_FOLDS) ;
    les passages de test sont exclus de l'apprentissage. Le pli porte le numero du passage quand il n'a qu'un passage."""
    valid = [p for p in valid_passes() if p in set(df.pass_id)]
    pool = df.pass_id.isin(valid)
    n = min(N_FOLDS, len(valid))
    for k in range(n):
        ps = valid[k::n]
        yield (ps[0] if len(ps) == 1 else k + 1, *_split(df, df.pass_id.isin(ps), pool))


def final_split(df: pd.DataFrame):
    """(idx_train, idx_test) du test final."""
    valid, test = valid_passes(), test_passes()
    return _split(df, df.pass_id.isin(test), df.pass_id.isin(valid + test))


def leave_one_day_out(df: pd.DataFrame, day_of_pass: dict):
    """Test le plus severe : toutes les donnees d'un jour en test (apprentissage sur les autres jours)."""
    day = df.pass_id.map(day_of_pass)
    for d in sorted(day.dropna().unique()):
        yield (d, *_split(df, day.eq(d), day.notna()))
