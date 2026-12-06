"""Association des lieux entre trajets -> location_id.

Methode : clustering glouton a centres (pas de chainage) sur le milieu de chaque troncon.
Un troncon rejoint un lieu s'il est a <= RADIUS_M du centre ET dans les HEADING_TOL deg de son cap.
Le sens de circulation est donc distinct (cap oppose = autre lieu).
"""
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

RADIUS_M = 10.0
HEADING_TOL = 30.0
EARTH_R = 6371008.8


def _xy(lat, lon, lat0, lon0):
    x = np.radians(lon - lon0) * EARTH_R * np.cos(np.radians(lat0))
    y = np.radians(lat - lat0) * EARTH_R
    return np.column_stack([x, y])


def _hdiff(a, b):
    d = np.abs(a - b) % 360
    return np.minimum(d, 360 - d)


def build_segment_map(seg: pd.DataFrame, radius=RADIUS_M, tol=HEADING_TOL) -> pd.DataFrame:
    s = seg.dropna(subset=["lat", "lon", "heading_deg"]).reset_index()
    xy = _xy(s["lat"].to_numpy(), s["lon"].to_numpy(), s["lat"].mean(), s["lon"].mean())
    head = s["heading_deg"].to_numpy()
    tree = cKDTree(xy)
    loc = np.full(len(s), -1, int)
    nxt = 0
    # centres : troncons les plus "fiables" d'abord (ok), ordre stable
    order = np.argsort((s["quality"] != "ok").to_numpy(), kind="stable")
    for i in order:
        if loc[i] >= 0:
            continue
        cand = np.array(tree.query_ball_point(xy[i], radius))
        cand = cand[(loc[cand] < 0) & (_hdiff(head[cand], head[i]) <= tol)]
        loc[cand] = nxt
        nxt += 1
    out = s[["index", "trip", "segment_id"]].copy()
    out["location_id"] = loc
    out["n_passes"] = out["location_id"].map(out["location_id"].value_counts())
    out["n_trips_at_location"] = out.groupby("location_id")["trip"].transform("nunique")
    return out.set_index("index").reindex(seg.index)
