# ─────────────────────────────────────────────
#  NIL Valuation Engine · Closest comparable seasons
# ─────────────────────────────────────────────
#  Finds past player-seasons whose stat profile looks most like the player
#  you entered. A "profile" is the era-adjusted percentile in each stat
#  (see percentile.py), so players from different years compare fairly.

from __future__ import annotations

import numpy as np

from backend.constants import QB_WEIGHTS, RB_WEIGHTS, WR_WEIGHTS
from backend.percentile import profiles

WEIGHTS = {"QB": QB_WEIGHTS, "RB": RB_WEIGHTS, "WR": WR_WEIGHTS}   # same weights the PVM score uses


def _summary(position: str, r) -> str:
    """One-line stat summary for a comp, in the player's original numbers."""
    if position == "QB":
        rush_yds = float(r.get("rushing_yards", 0.0) or 0.0)
        rush_tds = float(r.get("rushing_tds", 0.0) or 0.0)
        return (
            f"{r['passing_yards']:,.0f} pass yds · {r['passing_tds']:.0f} pass TD · "
            f"{r['completion_pct']:.1f}% comp · {r['int_pct']:.1f}% INT · "
            f"{rush_yds:,.0f} rush yds ({rush_tds:.0f} rush TD)"
        )
    if position == "RB":
        rec = float(r.get("receptions", 0.0) or 0.0)
        rec_yds = float(r.get("receiving_yards", 0.0) or 0.0)
        return (
            f"{r['rushing_yards']:,.0f} rush yds · {r['rushing_tds']:.0f} TD · "
            f"{r['ypc']:.1f} YPC · {rec:.0f} rec ({rec_yds:,.0f} rec yds)"
        )
    return (f"{r['receptions']:.0f} rec · {r['receiving_yards']:,.0f} yds · "
            f"{r['receiving_tds']:.0f} TD · {r['ypr']:.1f} YPR")


def find_comps(position: str, norms: dict, player_name: str | None = None, k: int = 3) -> list[dict]:
    """
    Returns up to k closest comparable seasons, best match first. Each is a dict:
    player, team, season, conference, similarity (0-1, 1 = identical profile),
    score (the comp's own composite score), summary (his stat line).
    The player you entered is never matched with himself, and each comp is a different player.
    """
    weights = WEIGHTS.get(position)
    if weights is None or not norms:
        return []                                                # unknown position or no scores
    table = profiles(position)
    if table is None:
        return []                                                # no data files yet
    stats = list(weights)
    if any(s not in norms for s in stats):
        return []

    w = np.array([weights[s] for s in stats], dtype=float)
    w = w / w.sum()                                              # weights add up to 1
    target = np.array([norms[s] for s in stats], dtype=float)    # the entered player's profile
    matrix = table[[f"{s}_pct" for s in stats]].to_numpy(float)  # everyone else's profiles

    # Weighted distance between profiles; with weights summing to 1 it ranges 0 (same) to 1 (opposite).
    distance = np.sqrt((((matrix - target) ** 2) * w).sum(axis=1))
    table = table.assign(distance=distance, score=(matrix * w).sum(axis=1))

    if player_name:
        same = table["player"].str.strip().str.lower() == player_name.strip().lower()
        table = table[~same]                                     # don't match a player with himself

    best = table.sort_values("distance").drop_duplicates("player").head(k)   # one season per player
    return [
        {
            "player": r["player"],
            "team": r["team"],
            "season": int(r["season"]),
            "conference": r.get("conference"),
            "similarity": round(1.0 - float(r["distance"]), 3),
            "score": round(float(r["score"]), 3),
            "summary": _summary(position, r),
        }
        for _, r in best.iterrows()
    ]
