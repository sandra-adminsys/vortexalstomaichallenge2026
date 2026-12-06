"""Controles de schema : echouent TOT avec un message clair (au lieu d'un KeyError au milieu du calcul)."""
import numpy as np
import pandas as pd

from src import config


class SchemaError(ValueError):
    """Le CSV ou le fichier de sortie ne respecte pas le contrat."""


# accx2/accy2/accz2 : accelerometre 2 non utilise (Alstom) -> pas requis ; ignore s'il est present dans le CSV
REQUIRED_INPUT = ["time", "latitude", "longitude", "altitude", "speed", "accx1", "accy1", "accz1"]


def normalise_columns(df: pd.DataFrame, path="") -> pd.DataFrame:
    """Applique config.COLUMN_ALIASES (un seul endroit a corriger si le schema change)."""
    df = df.rename(columns=lambda c: str(c).strip())
    ren = {}
    for good, alts in config.COLUMN_ALIASES.items():
        if good not in df.columns:
            for a in alts:
                if a in df.columns:
                    ren[a] = good
                    break
    return df.rename(columns=ren)


def validate_input(df: pd.DataFrame, path="") -> None:
    miss = [c for c in REQUIRED_INPUT if c not in df.columns]
    if miss:
        raise SchemaError(
            f"{path}: colonnes manquantes {miss}. Colonnes trouvees : {list(df.columns)[:25]}. "
            f"Si elles ont ete renommees, ajoutez l'alias dans src/config.py::COLUMN_ALIASES.")
    for c in REQUIRED_INPUT:
        if not pd.api.types.is_numeric_dtype(df[c]):
            bad = pd.to_numeric(df[c], errors="coerce").isna().sum()
            raise SchemaError(f"{path}: la colonne '{c}' n'est pas numerique ({bad} valeurs illisibles).")
    if len(df) < 1000:
        raise SchemaError(f"{path}: seulement {len(df)} lignes : fichier tronque ou vide ?")
    if not np.isfinite(df["time"]).any():
        raise SchemaError(f"{path}: colonne 'time' sans aucune valeur valide.")


def validate_segments(seg: pd.DataFrame, name="segments_20m.csv", contract=None) -> None:
    contract = contract or config.SEGMENT_CONTRACT
    miss = [c for c in contract if c not in seg.columns]
    if miss:
        raise SchemaError(f"{name}: colonnes du contrat absentes : {miss}")
    dup = seg.duplicated(["trip", "segment_id"])
    if dup.any():
        raise SchemaError(f"{name}: {int(dup.sum())} doublons (trip, segment_id), ex. "
                          f"{seg.loc[dup, ['trip', 'segment_id']].head(3).values.tolist()}")
    if not seg["quality"].isin(["ok", "suspect", "bad"]).all():
        raise SchemaError(f"{name}: valeurs de 'quality' hors ok/suspect/bad")
    if seg[["trip", "segment_id", "lat", "lon", "quality"]].isna().any().any():
        raise SchemaError(f"{name}: valeurs manquantes dans trip/segment_id/lat/lon/quality")
