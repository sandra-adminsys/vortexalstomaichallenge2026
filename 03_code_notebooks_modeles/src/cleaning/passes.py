"""Decoupage en PASSAGES : un passage = une traversee de la ligne dans un sens, entre deux demi-tours aux terminus.

Pourquoi : les 3 fichiers sont la MEME sortie vue par 3 capteurs. Un meme passage physique a donc le MEME pass_id dans les
3 trajets, sinon un passage serait en train sur un capteur et en test sur un autre (fuite). Methode et justification :
02_methodologie/donnees_et_qualite.md section 7 et 02_methodologie/methodes.md section B.

  s_km     abscisse du troncon le long de l'axe de la ligne (1re composante principale, axe sauvegarde dans line_axis.json)
  depot    s_km < YARD_S_KM, ou passage de moins de MIN_PASS_SEGMENTS troncons : pass_id = -1 (jamais utilise dans un split)
  demi-tour  confirme quand s_km recule de plus de TURN_HYST_KM depuis l'extremum, sur la serie fusionnee des trajets

Sorties : data/processed/segment_passes.csv (trip, segment_id, s_km, pass_id, in_yard, sortie, direction, partial) et passes.csv.
  sortie   rame + periode d enregistrement (voir sorties()) : les demi-tours sont detectes sortie par sortie.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src import config

YARD_S_KM = -3.0
TURN_HYST_KM = 1.0
BIN_S = 10
SORTIE_GAP_S = 3600     # deux enregistrements du meme train separes de plus d'1 h = deux sorties differentes
MIN_PASS_SEGMENTS = 50
R_EARTH = 6371008.8


def _xy(lat, lon, lat0, lon0):
    return np.column_stack([np.radians(np.asarray(lon) - lon0) * R_EARTH * np.cos(np.radians(lat0)),
                            np.radians(np.asarray(lat) - lat0) * R_EARTH])


REFERENCE_AXIS = Path(__file__).with_name("line_axis_reference.json")


def get_axis(seg: pd.DataFrame) -> dict:
    """Axe de la ligne : relu s'il existe (s_km reste stable quand un jeu de donnees s'ajoute), sinon l'axe de REFERENCE de la
    ligne (src/cleaning/line_axis_reference.json, estime sur le jeu du vendredi), sinon calcule sur les donnees et sauvegarde.
    Pourquoi : la regle du depot (YARD_S_KM) est relative a l'origine de l'axe ; un axe recalcule sur un autre jeu de donnees a
    une origine differente (le samedi seul, ou vendredi + samedi, classait a tort des milliers de troncons en depot)."""
    f = config.PROCESSED / "line_axis.json"
    if f.exists():
        return json.loads(f.read_text())
    if REFERENCE_AXIS.exists():
        f.write_text(REFERENCE_AXIS.read_text())
        return json.loads(f.read_text())
    ok = seg[seg.quality.eq("ok") & (seg.speed_mean > 20)]
    lat0, lon0 = float(ok.lat.mean()), float(ok.lon.mean())
    xy = _xy(ok.lat, ok.lon, lat0, lon0)
    c = xy.mean(0)
    ax = {"lat0": lat0, "lon0": lon0, "center": c.tolist(), "vector": np.linalg.svd(xy - c, full_matrices=False)[2][0].tolist()}
    f.write_text(json.dumps(ax, indent=2))
    return ax


def off_axis_m(seg: pd.DataFrame, bin_km=0.5) -> pd.Series:
    """Ecart lateral (m) a la trace habituelle : decalage perpendiculaire a l'axe, moins la mediane des troncons ok du meme
    intervalle de 500 m (la mediane locale suit les courbes de la ligne). Grand ecart = trace hors couloir (GPS, depot, rue voisine)."""
    ax = get_axis(seg)
    v = np.array(ax["vector"])
    xy = _xy(seg.lat, seg.lon, ax["lat0"], ax["lon0"]) - ax["center"]
    x, s = pd.Series(xy @ np.array([-v[1], v[0]]), index=seg.index), pd.Series(xy @ v / 1000.0 // bin_km, index=seg.index)
    ref = x[seg.quality.eq("ok") & seg.pass_id.ge(0)].groupby(s).median()
    return (x - s.map(ref)).round(1)


def turnarounds(t, v, hyst=TURN_HYST_KM) -> np.ndarray:
    """Instants des extrema confirmes (hysteresis : insensible aux oscillations locales)."""
    out, direc = [], 0
    hi = lo = v[0]
    thi = tlo = t[0]
    for ti, vi in zip(t, v):
        if vi > hi: hi, thi = vi, ti
        if vi < lo: lo, tlo = vi, ti
        if direc >= 0 and hi - vi > hyst:
            out.append(thi); direc = -1; lo, tlo = vi, ti
        elif direc <= 0 and vi - lo > hyst:
            out.append(tlo); direc = 1; hi, thi = vi, ti
    return np.array(sorted(out))


def sorties(seg: pd.DataFrame) -> pd.Series:
    """Numero de SORTIE par trajet : trajets du meme train (nom 'T2-B1-TM2', 'S-B1-TM1' : tout ce qui precede '-B<n>-TM<n>') dont les enregistrements se recouvrent
    ou sont separes de moins de SORTIE_GAP_S. Une sortie = une rame qui roule ; les demi-tours sont cherches dans chaque
    sortie separement, pour que deux trains ou deux jours (second jeu de donnees) ne soient jamais melanges.
    Numerotation 0, 1, ... dans l'ordre chronologique. Jeu de vendredi : une seule sortie (0)."""
    trip = seg.trip.astype(str)
    # train = nom sans le suffixe capteur '-B<n>-TM<n>' (T2-B2-TM1 -> T2 ; S-B1-TM1 -> S) ; sans suffixe, le nom entier
    span = (seg.assign(train=trip.str.extract(r"^(.*?)-B\d+-TM\d+", expand=False).fillna(trip))
            .groupby("trip").agg(t0=("t_start", "min"), t1=("t_end", "max"), train=("train", "first")).sort_values("t0"))
    key, out = {}, {}
    for t, r in span.iterrows():
        cur = key.get(r.train)
        if cur is None or r.t0 > cur["t1"] + SORTIE_GAP_S:
            cur = key[r.train] = {"id": (r.train, r.t0), "t1": r.t1}
        cur["t1"] = max(cur["t1"], r.t1)
        out[t] = cur["id"]
    order = {sid: i for i, sid in enumerate(sorted(set(out.values()), key=lambda x: x[1]))}
    return trip.map({t: order[sid] for t, sid in out.items()})


def assign_passes(seg: pd.DataFrame):
    """Retourne (segment_passes, passes, bornes des demi-tours). Passages numerotes 1..N dans l'ordre chronologique,
    sortie par sortie ; un passage a le meme pass_id pour tous les capteurs de sa sortie."""
    seg = seg.sort_values(["trip", "t_start"]).reset_index(drop=True)
    ax = get_axis(seg)
    s = ((_xy(seg.lat, seg.lon, ax["lat0"], ax["lon0"]) - ax["center"]) @ ax["vector"]) / 1000.0
    yard = s < YARD_S_KM
    line = ~yard & seg.speed_mean.notna().to_numpy()
    so = sorties(seg).to_numpy()      # une sortie = une rame + une periode : un changement de jour ouvre une nouvelle sortie
    pid = np.full(len(seg), -1, dtype=np.int64)
    m_by, all_bounds = {}, []
    for k in sorted(set(so)):
        lk = line & (so == k)
        m_by[k] = (pd.DataFrame({"tb": (seg.t_start[lk] // BIN_S).astype(int), "t": seg.t_start[lk], "s": s[lk]})
                   .groupby("tb").agg(t=("t", "mean"), s=("s", "median")))
        bounds = turnarounds(m_by[k].t.to_numpy(), m_by[k].s.to_numpy())
        all_bounds.extend(bounds)
        here = (so == k) & ~yard
        pid[here] = k * 100_000 + np.searchsorted(bounds, seg.t_start.to_numpy()[here], side="right")
    bounds = np.array(sorted(all_bounds))

    n_by = pd.Series(pid[pid >= 0]).value_counts()
    pid = np.where(np.isin(pid, n_by[n_by < MIN_PASS_SEGMENTS].index), -1, pid)       # micro-passages = artefacts
    keep = sorted(set(pid) - {-1})
    pid = np.array([keep.index(p) + 1 if p >= 0 else -1 for p in pid])                 # numerotation 1..N

    rows, tt = [], seg.t_start.to_numpy()
    for p in sorted(set(pid) - {-1}):
        k = int(so[pid == p][0])
        m = m_by[k]
        mm = m[(m.t >= tt[pid == p].min()) & (m.t <= tt[pid == p].max())]
        ds = mm.s.iloc[-1] - mm.s.iloc[0]
        rows.append({"pass_id": int(p), "sortie": k + 1, "t_start": float(mm.t.iloc[0]), "t_end": float(mm.t.iloc[-1]),
                     "direction": "eastbound" if ds * ax["vector"][0] > 0 else "westbound",
                     "s_from_km": round(float(mm.s.iloc[0]), 2), "s_to_km": round(float(mm.s.iloc[-1]), 2),
                     "extent_km": round(float(mm.s.max() - mm.s.min()), 2)})
    P = pd.DataFrame(rows)
    day = pd.to_datetime(P.t_start, unit="s").dt.date               # etendue de reference = mediane DU MEME JOUR (le vendredi ne couvre que 5,4 km)
    P["partial"] = P.extent_km < 0.8 * P.extent_km.groupby(day).transform("median")
    d = pd.DataFrame({"trip": seg.trip, "segment_id": seg.segment_id, "s_km": s.round(4), "pass_id": pid, "in_yard": yard,
                      "sortie": so + 1})
    d = d.merge(P[["pass_id", "direction", "partial"]], on="pass_id", how="left")
    counts = d[d.pass_id >= 0].groupby(["pass_id", "trip"]).size().unstack(fill_value=0).add_prefix("n_seg_").reset_index()
    P = P.merge(counts, on="pass_id", how="left")
    P["duration_min"] = ((P.t_end - P.t_start) / 60).round(1)
    P["start_utc"] = pd.to_datetime(P.t_start, unit="s").dt.strftime("%Y-%m-%d %H:%M:%S")
    return d, P, bounds


def main():
    d, P, _ = assign_passes(pd.read_csv(config.SEGMENTS_FILE))
    d.to_csv(config.PROCESSED / "segment_passes.csv", index=False)
    P.to_csv(config.PROCESSED / "passes.csv", index=False)
    print(P.drop(columns=["t_start", "t_end"]).to_string(index=False))
    print("troncons hors passage (depot) :", int((d.pass_id < 0).sum()), "/", len(d))


if __name__ == "__main__":
    main()
