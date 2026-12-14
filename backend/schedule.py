# ─────────────────────────────────────────────
#  NIL Valuation Engine · Schedule-strength adjustment
# ─────────────────────────────────────────────
#  Players who put up stats against tougher competition get a small boost,
#  and players who faced weaker competition get a small reduction.
#  The competition score (0 = easiest, 1 = hardest) comes from data/sos.csv,
#  which fetch_sos.py builds from team ratings and schedules.

from __future__ import annotations

import math                      # for the logistic curve used in the nudge
from functools import lru_cache  # remembers the loaded file so it isn't re-read every click
from pathlib import Path

import pandas as pd

# ── Settings you can edit ─────────────────────
MAX_SHIFT = 0.20                 # how strongly competition moves a score (0.10 = gentle, 0.20 = stronger)
NO_ADJUSTMENT = "No schedule adjustment"   # the dropdown choice that skips the adjustment

# ── Internals ─────────────────────────────────
DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "sos.csv"   # where the table lives


def available() -> bool:
    """True if the schedule file exists, so the app knows whether to show the team picker."""
    return DATA_FILE.exists()


@lru_cache(maxsize=4)
def _load(mtime: float) -> pd.DataFrame:
    """Read the file once; reload only if the file changes (mtime = last-modified time)."""
    return pd.read_csv(DATA_FILE)


def _table() -> pd.DataFrame:
    return _load(DATA_FILE.stat().st_mtime)


def seasons() -> list[int]:
    """Seasons available in the file, newest first."""
    return sorted({int(s) for s in _table()["season"]}, reverse=True)


def teams() -> list[str]:
    """Every team name in the file, alphabetical (any season)."""
    return sorted(set(_table()["team"]))


def lookup(team: str, season: int) -> dict | None:
    """The schedule row for one team-season, or None if that team wasn't FBS that year."""
    t = _table()
    row = t[(t["team"] == team) & (t["season"] == int(season))]
    return None if row.empty else row.iloc[0].to_dict()


def _nudge(score: float, competition: float) -> float:
    """
    Move a score up or down based on competition (0 to 1, where 0.5 is average).
    The move happens on a logistic curve, so scores can never pass 0 or 1:
    players near the top or bottom move a little, mid-range players move more.
    k is set so a player scoring 0.80 moves by exactly (competition - 0.5) * MAX_SHIFT.
    """
    s = min(max(score, 0.001), 0.999)            # keep away from exactly 0 or 1
    k = MAX_SHIFT / 0.16                         # 0.16 = slope of the curve at a score of 0.80
    logit = math.log(s / (1 - s)) + k * (competition - 0.5)
    return 1 / (1 + math.exp(-logit))


def apply_schedule(score: float, team: str | None, season: int | None) -> dict:
    """
    Returns a dict the app can use:
      score       the adjusted score (the one to display, rank, and price)
      raw_score   the score before adjustment
      shift       adjusted minus raw
      applied     True if an adjustment was made
    plus team, season, conference, and competition when applied.
    """
    result = {"score": round(score, 4), "raw_score": round(score, 4),
              "shift": 0.0, "applied": False, "team": team, "season": season}
    if not available() or not team or team == NO_ADJUSTMENT or season is None:
        return result                                    # nothing chosen, leave the score alone
    row = lookup(team, season)
    if row is None:
        result["note"] = f"No schedule data for {team} in {season}."
        return result                                    # unknown team-season, no adjustment
    adjusted = _nudge(score, float(row["competition"]))
    result.update({
        "score": round(adjusted, 4),
        "shift": round(adjusted - score, 4),
        "applied": True,
        "conference": row["conference"],
        "competition": float(row["competition"]),
    })
    return result
