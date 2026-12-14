# ─────────────────────────────────────────────
#  NIL Valuation Engine · Era-adjusted percentile scoring
# ─────────────────────────────────────────────
#  Scores a player against every player in data/*_stats.csv, from every
#  season, without letting the era distort the result:
#    1. Rate stats are shrunk toward that season's average for low-volume players.
#    2. Every stat is converted to a z-score within its own season
#       (how far above or below that season's average, in units of that
#       season's spread), so a 1,000-yard year in a low-scoring season and a
#       1,200-yard year in a high-scoring one can be compared fairly.
#    3. The player's z-score is then ranked against all players from all seasons.
#  If the data files are missing or too small, percentile_norms() returns None
#  and the caller falls back to the old fixed-range scoring.

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MIN_REFERENCE_ROWS = 30   # below this, a percentile scale isn't trustworthy

# k = how many "attempts" of average performance get blended into rate stats
SPECS = {
    "QB": {
        "file": "qb_stats.csv", "volume": "attempts", "k": 100,
        "stats": [
            "passing_yards", "passing_tds", "completion_pct", "int_pct",
            "rushing_yards", "rushing_tds",
        ],
        "rates": ["completion_pct", "int_pct"],
        "invert": {"int_pct"},          # fewer interceptions = better
    },
    "RB": {
        "file": "rb_stats.csv", "volume": "carries", "k": 75,
        "stats": [
            "rushing_yards", "rushing_tds", "ypc",
            "receiving_yards", "receiving_tds", "receptions",
        ],
        "rates": ["ypc"],
        "invert": set(),
    },
    "WR": {
        "file": "wr_stats.csv", "volume": "receptions", "k": 25,
        "stats": ["receptions", "receiving_yards", "receiving_tds", "ypr"],
        "rates": ["ypr"],
        "invert": set(),
    },
}


def _shrink(value, volume, mean, k):
    """Blend a rate stat toward the average; low volume = more blending."""
    return (value * volume + mean * k) / (volume + k)


def _midrank(sorted_arr: np.ndarray, x):
    """Percentile of x in a sorted array: (# below + half of # tied) / n."""
    return (np.searchsorted(sorted_arr, x, "left") + np.searchsorted(sorted_arr, x, "right")) / (2 * len(sorted_arr))


@lru_cache(maxsize=8)
def _load(position: str, mtime: float):
    """Build the reference once per file change: per-season averages/spreads and the pooled z-scores."""
    spec = SPECS[position]
    original = pd.read_csv(DATA_DIR / spec["file"])
    for c in spec["stats"]:
        if c not in original.columns:
            original[c] = 0.0
    df = original.dropna(subset=spec["stats"] + [spec["volume"]]).copy()
    if len(df) < MIN_REFERENCE_ROWS:
        return None
    df["season"] = df["season"].astype(int)
    vol = df[spec["volume"]].astype(float)

    # 1) shrink rate stats toward each season's volume-weighted average
    season_means = {}
    for season, g in df.groupby("season"):
        for c in spec["rates"]:
            season_means[(int(season), c)] = float(np.average(g[c], weights=g[spec["volume"]]))
    for c in spec["rates"]:
        mean_col = df["season"].map(lambda s, c=c: season_means[(int(s), c)])
        df[c] = _shrink(df[c].astype(float), vol, mean_col, spec["k"])

    # 2) z-score every stat within its own season
    season_stats, z = {}, pd.DataFrame(index=df.index)
    for c in spec["stats"]:
        zc = pd.Series(index=df.index, dtype=float)
        for season, g in df.groupby("season"):
            mean = float(g[c].mean())
            sd = float(g[c].std(ddof=1)) if len(g) > 1 else 1.0
            if not np.isfinite(sd) or sd == 0:
                sd = 1.0
            season_stats[(int(season), c)] = (mean, sd)
            zc.loc[g.index] = (g[c] - mean) / sd
        z[c] = zc

    return {
        "original": original.loc[df.index].reset_index(drop=True),   # unshrunk stats, for display
        "z": z.reset_index(drop=True),
        "meta": df[["player", "team", "season"] + (["conference"] if "conference" in df.columns else [])].reset_index(drop=True),
        "pooled": {c: np.sort(z[c].to_numpy(float)) for c in spec["stats"]},
        "season_stats": season_stats,
        "season_means": season_means,
        "latest": int(df["season"].max()),
    }


def _reference(position: str):
    path = DATA_DIR / SPECS[position]["file"]
    if not path.exists():
        return None
    return _load(position, path.stat().st_mtime)


def percentile_norms(position: str, values: dict, volume: float | None = None,
                     season: int | None = None) -> dict | None:
    """
    Return {stat: 0..1 percentile} for one player, or None if no usable data.
    `season` says which season's average and spread to measure him against
    (default: the latest season in the data). `volume` (attempts / carries /
    receptions) is optional; when given, rate stats are shrunk toward that
    season's average the same way the reference data was.
    """
    ref = _reference(position)
    if ref is None:
        return None
    spec = SPECS[position]
    s = int(season) if season is not None else ref["latest"]
    if (s, spec["stats"][0]) not in ref["season_stats"]:
        s = ref["latest"]                      # unknown season: use the latest one

    out = {}
    for stat in spec["stats"]:
        x = float(values[stat])
        if volume is not None and stat in spec["rates"]:
            x = _shrink(x, float(volume), ref["season_means"][(s, stat)], spec["k"])
        mean, sd = ref["season_stats"][(s, stat)]
        pct = float(min(1.0, max(0.0, _midrank(ref["pooled"][stat], (x - mean) / sd))))
        out[stat] = 1.0 - pct if stat in spec["invert"] else pct
    return out


def profiles(position: str):
    """
    One row per player-season in the data, with his original stats and his
    era-adjusted percentile for each stat (columns ending in _pct).
    Used by the 'closest comparable seasons' feature. None if no data.
    """
    ref = _reference(position)
    if ref is None:
        return None
    spec = SPECS[position]
    table = pd.concat([ref["meta"], ref["original"][spec["stats"] + [spec["volume"]]]], axis=1)
    table = table.loc[:, ~table.columns.duplicated()]
    for stat in spec["stats"]:
        arr = ref["pooled"][stat]
        z = ref["z"][stat].to_numpy(float)
        pct = (np.searchsorted(arr, z, "left") + np.searchsorted(arr, z, "right")) / (2 * len(arr))
        table[f"{stat}_pct"] = 1.0 - pct if stat in spec["invert"] else pct
    return table
