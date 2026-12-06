"""nettoie, empile et decoupe en passages.

    python -m src.cleaning.run --input <csv> [<csv> ...] [--trip <nom> ...]
    python -m src.cleaning.run --input-dir data/raw        # tous les CSV d'un dossier
    python -m src.cleaning.run --restack                   # re-empiler sans recalculer

Le nom du trajet vient de --trip (meme ordre que --input). A defaut, il est lu dans le nom du fichier :
'Metro de Pau <date> 2 M1-B2-TM1.csv' -> 'T2-B2-TM1' (meme convention que l'equipe). Chaque trajet est ecrit dans
data/processed/trips/ puis tous les trajets presents sont empiles : le second jeu de donnees = juste un nouveau chemin.

Protection : un nom de trajet deja utilise par un AUTRE fichier source n'est jamais ecrase en silence
(ex. meme capteur un autre jour). Nom automatique -> on ajoute la date reelle (_AAAAMMJJ, champ time) ;
nom donne par --trip -> erreur claire, sauf avec --overwrite.
"""
import argparse
import ctypes
import json
import re
import sys
import time
from ctypes import wintypes
from pathlib import Path

import pandas as pd

from src import config
from src.cleaning.metro_cleaning import Config, clean_dataframe, load_csv
from src.cleaning.passes import assign_passes
from src.cleaning.schema import SchemaError, validate_segments


def peak_memory_mb():
    """Pic de memoire du processus (Mo, Windows) ; None ailleurs."""
    if sys.platform != "win32":
        return None

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t)] + \
                   [(n, ctypes.c_size_t) for n in ("WorkingSetSize", "q1", "q2", "q3", "q4", "Pagefile", "PeakPagefile")]
    k32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
    c = PMC(); c.cb = ctypes.sizeof(c)
    psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return round(c.PeakWorkingSetSize / 2**20, 1)


NAME_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}\s+(\d+)\s+[A-Za-z]*\d*-(B\d+)-(TM\d+)")


def default_trip_name(path: Path) -> str:
    """'Metro de Pau 1970-01-01 2 M1-B1-TM2.csv' -> 'T2-B1-TM2' ; sinon le nom du fichier sans espaces."""
    m = NAME_PATTERN.search(path.stem)
    return f"T{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else path.stem.replace(" ", "_")


def real_start_date(path: Path, cfg: Config) -> str:
    """Date reelle (UTC, AAAAMMJJ) du debut d'enregistrement, lue dans le champ time (jamais dans le nom du fichier)."""
    t = pd.read_csv(path, sep=cfg.sep, usecols=lambda c: str(c).strip() in ("time", *config.COLUMN_ALIASES["time"]),
                    nrows=5000).iloc[:, 0]
    return pd.to_datetime(pd.to_numeric(t, errors="coerce").min(), unit="s").strftime("%Y%m%d")


def source_of(trip: str):
    """Fichier source deja enregistre pour ce nom de trajet (rapport de nettoyage), ou None."""
    f = config.PROCESSED / f"cleaning_report_{trip}.json"
    return json.loads(f.read_text(encoding="utf-8")).get("source_file") if f.exists() else None


def resolve_trip_name(path: Path, trip, used: dict, cfg: Config, overwrite=False) -> str:
    """Nom de trajet final, sans jamais ecraser en silence un trajet venant d'un autre fichier.
    used = noms deja attribues pendant cette execution {nom: fichier}."""
    auto = trip is None
    name = default_trip_name(path) if auto else trip

    def taken(n):
        other = used.get(n) or source_of(n)
        return other is not None and other != path.name

    if taken(name) and not overwrite:
        if not auto:
            raise SchemaError(f"le nom de trajet '{name}' est deja utilise par '{used.get(name) or source_of(name)}'. "
                              f"Donnez un autre --trip (ex. {name}_J2) ou relancez avec --overwrite si c'est voulu.")
        name = f"{name}_{real_start_date(path, cfg)}"
        if taken(name):
            raise SchemaError(f"'{path.name}' : le nom automatique '{name}' est deja pris ; donnez --trip explicitement.")
    used[name] = path.name
    return name


def clean_one(path: Path, trip: str, cfg: Config) -> dict:
    t0 = time.perf_counter()
    res = clean_dataframe(load_csv(path, cfg), trip=trip, cfg=cfg)
    rep = {**res.report, "source_file": path.name, "runtime_s": round(time.perf_counter() - t0, 1),
           "peak_memory_mb_cumulative": peak_memory_mb()}
    config.TRIPS_DIR.mkdir(parents=True, exist_ok=True)
    res.segments.to_csv(config.TRIPS_DIR / f"{trip}_segments.csv", index=False)
    res.stops.to_csv(config.TRIPS_DIR / f"{trip}_stops.csv", index=False)
    res.windows.round(6).to_csv(config.TRIPS_DIR / f"{trip}_windows.csv", index=False)
    (config.PROCESSED / f"cleaning_report_{trip}.json").write_text(
        json.dumps(rep, indent=2, default=str, ensure_ascii=False), encoding="utf-8")
    return rep


def restack() -> tuple[pd.DataFrame, pd.DataFrame]:
    files = sorted(config.TRIPS_DIR.glob("*_segments.csv"))
    if not files:
        raise SchemaError(f"Aucun trajet dans {config.TRIPS_DIR}")
    seg = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    validate_segments(seg)                                       # contrat + doublons (trip, segment_id)
    # un trajet peut n'avoir aucun arret (les loggers B2 n'enregistrent pas a l'arret)
    parts = [pd.read_csv(f) for f in sorted(config.TRIPS_DIR.glob("*_stops.csv")) if f.stat().st_size > 5]
    stops = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=config.STOP_CONTRACT)
    missing = [c for c in config.STOP_CONTRACT if c not in stops.columns]
    if missing:
        raise SchemaError(f"stops.csv: colonnes du contrat absentes : {missing}")
    seg.to_csv(config.SEGMENTS_FILE, index=False)
    stops.to_csv(config.STOPS_FILE, index=False)
    wins = [pd.read_csv(f) for f in sorted(config.TRIPS_DIR.glob("*_windows.csv")) if f.stat().st_size > 5]
    if wins:
        pd.concat(wins, ignore_index=True).to_csv(config.WINDOWS_FILE, index=False)
    return seg, stops


def write_passes(seg: pd.DataFrame):
    """Non bloquant : une autre disposition de ligne donne un avertissement, pas un echec."""
    try:
        d, P, _ = assign_passes(seg)
    except Exception as e:  # noqa: BLE001
        print(f"AVERTISSEMENT : passages impossibles ({type(e).__name__}: {e}). Voir src/cleaning/passes.py.", file=sys.stderr)
        return
    d.to_csv(config.PROCESSED / "segment_passes.csv", index=False)
    P.to_csv(config.PROCESSED / "passes.csv", index=False)
    print(f"passages : {len(P)}, troncons hors passage (depot) : {int((d.pass_id < 0).sum())}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", nargs="+", type=Path)
    ap.add_argument("--input-dir", type=Path)
    ap.add_argument("--trip", nargs="+")
    ap.add_argument("--restack", action="store_true")
    ap.add_argument("--hp", type=float, default=Config.hp_cutoff_hz, help="coupure passe-haut (Hz)")
    ap.add_argument("--overwrite", action="store_true", help="autoriser a remplacer un trajet venant d'un autre fichier")
    a = ap.parse_args(argv)
    files = list(a.input or []) + (sorted(a.input_dir.rglob("*.csv")) if a.input_dir else [])
    if not files and not a.restack:
        ap.error("donnez --input, --input-dir ou --restack")
    if a.trip and len(a.trip) != len(files):
        ap.error(f"{len(a.trip)} --trip pour {len(files)} fichiers : il faut le meme nombre")
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    try:
        used = {}
        for i, f in enumerate(files):
            cfg = Config(hp_cutoff_hz=a.hp)
            trip = resolve_trip_name(f, a.trip[i] if a.trip else None, used, cfg, a.overwrite)
            rep = clean_one(f, trip, cfg)
            print(f"[{i + 1}/{len(files)}] {f.name} -> '{trip}' : {rep['runtime_s']} s, {rep['segments_total']} troncons {rep['segments_quality']}", flush=True)
        seg, stops = restack()
    except SchemaError as e:
        print(f"\nERREUR DE SCHEMA : {e}", file=sys.stderr)
        return 2
    write_passes(seg)
    print(f"\n{config.SEGMENTS_FILE.name}: {len(seg)} troncons, {seg['trip'].nunique()} trajets ; {config.STOPS_FILE.name}: {len(stops)} arrets")
    print(seg.groupby("trip")["quality"].value_counts().unstack(fill_value=0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
