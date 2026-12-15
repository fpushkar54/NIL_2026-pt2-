# ─────────────────────────────────────────────
#  NIL Valuation Engine · Budget-pool dollar estimates
# ─────────────────────────────────────────────
#  Dollar value = a player's share of a school's football budget.
#  Each starting spot gets a slice of the budget; a player with exactly
#  average production at his position earns exactly that slice, and
#  better players earn more (score raised to PAY_EXPONENT).
#
#  Edit the settings below once a year. Everything else updates from the
#  data files (re-run fetch_cfbd.py each season).

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from backend.pvm_models import calculate_qb_pvm, calculate_rb_pvm, calculate_wr_pvm
from backend.constants import TIERS
from backend.schedule import apply_schedule

# ── Settings you edit ─────────────────────────
CAP_YEAR = "2026-27"
REVENUE_SHARING_CAP = 21_580_000      # per-school cap (College Sports Commission)
FOOTBALL_SHARE = 0.75                 # football's share of the cap (writeup: 70-75%)

STARTERS = {"QB": 1, "RB": 1, "WR": 3}               # starters per team
SLOT_SHARE = {"QB": 0.048, "RB": 0.015, "WR": 0.018}    # share of football pool PER starter
PAY_EXPONENT = 1.55                      # higher = stars paid more than proportionally

# ── Internals ─────────────────────────────────
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
VOLUME = {"QB": "attempts", "RB": "carries", "WR": "receptions"}
MIN_STARTERS = 30


def football_pool() -> float:
    return REVENUE_SHARING_CAP * FOOTBALL_SHARE


def _score_row(position: str, r) -> float:
    season = int(r.season)          # rank each starter against his own season's players
    if position == "QB":
        return calculate_qb_pvm(r.passing_yards, r.passing_tds, r.completion_pct,
                                r.int_pct, volume=r.attempts, season=season)[0]
    if position == "RB":
        return calculate_rb_pvm(r.rushing_yards, r.rushing_tds, r.ypc,
                                volume=r.carries, season=season)[0]
    return calculate_wr_pvm(r.receptions, r.receiving_yards, r.receiving_tds,
                            r.ypr, volume=r.receptions, season=season)[0]


@lru_cache(maxsize=8)
def _starter_scores(position: str, mtime: float, season: int | None = None):
    """PVM scores of every team's starters at this position for one season (default: latest)."""
    df = pd.read_csv(DATA_DIR / f"{position.lower()}_stats.csv")
    if season is None or int(season) not in set(df["season"]):
        season = int(df["season"].max())          # unknown season: use the latest one
    df = df[df["season"] == int(season)]
    starters = (df.sort_values(VOLUME[position], ascending=False)
                  .groupby(["season", "team"]).head(STARTERS[position]))
    if len(starters) < MIN_STARTERS:
        return None
    # Score each starter, then apply the same schedule adjustment players get,
    # so the "average starter" the budget is built around is on the same scale.
    return np.array([
        apply_schedule(_score_row(position, r), r.team, r.season)["score"]
        for r in starters.itertuples()
    ])


def estimate_value(position: str, score: float, season: int | None = None) -> dict | None:
    """Dollar estimate for one player, or None if there's no data to base it on.
    Dollars always use today's budget; `season` picks which year's starters set the 'average'."""
    path = DATA_DIR / f"{position.lower()}_stats.csv"
    if position not in SLOT_SHARE or not path.exists():
        return None
    scores = _starter_scores(position, path.stat().st_mtime, season)
    if scores is None:
        return None

    slot = football_pool() * SLOT_SHARE[position]
    mean_pay = float(np.mean(scores ** PAY_EXPONENT))

    def value(s: float) -> float:
        return slot * (s ** PAY_EXPONENT) / mean_pay

    return {
        "estimated": value(score),
        "p25": value(float(np.quantile(scores, 0.25))),
        "p90": value(float(np.quantile(scores, 0.90))),
        "slot": slot,
    }


def tier_shares() -> dict | None:
    """
    Share of all modeled starters (QB, RB, WR) that land in each tier,
    e.g. {"Elite": 0.04, ...}. Returns None if the data files are missing.
    Used by the About page so its tier table always matches the real data.
    """
    chunks = []
    for position in SLOT_SHARE:
        path = DATA_DIR / f"{position.lower()}_stats.csv"
        if not path.exists():
            return None
        scores = _starter_scores(position, path.stat().st_mtime)
        if scores is None:
            return None
        chunks.append(scores)
    everyone = np.concatenate(chunks)             # all starters' scores in one list
    return {
        name: float(np.mean((everyone >= b["min"]) & (everyone < b["max"])))
        for name, b in TIERS.items()
    }
