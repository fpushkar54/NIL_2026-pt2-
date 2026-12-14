"""
NIL Valuation Engine · fetch_cfbd.py
Pull FBS player season stats (QB / RB / WR) from CollegeFootballData
and save one CSV per position, with columns matching the PVM inputs.

Setup:
    export CFBD_API_KEY="your-key"          # macOS / Linux
    setx CFBD_API_KEY "your-key"            # Windows (reopen terminal after)

Run:
    python fetch_cfbd.py --years 2022 2023 2024 2025

Each season costs about 6 API calls, so 4 seasons is ~24 calls
(your free tier allows 1,000+ per month).
"""

import argparse
import os
import sys
from pathlib import Path

import pandas as pd
import requests

BASE = "https://api.collegefootballdata.com"

# Minimum workload so tiny samples don't distort percentiles
MIN_QB_ATTEMPTS = 100
MIN_RB_CARRIES = 50
MIN_WR_RECEPTIONS = 15

# The API returns FCS and lower-division players too. Keep FBS only so the
# percentile scale compares players against FBS competition.
FBS_CONFERENCES = {
    "ACC", "American Athletic", "Big 12", "Big Ten", "Conference USA",
    "FBS Independents", "Mid-American", "Mountain West", "Pac-12", "SEC",
    "Sun Belt",
}


# ── API helper ────────────────────────────────────────────────
def api_get(path: str, params: dict):
    key = os.environ.get("CFBD_API_KEY")
    if not key:
        sys.exit("CFBD_API_KEY is not set. Set it as an environment variable first.")
    resp = requests.get(
        BASE + path,
        headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
        params=params,
        timeout=60,
    )
    if resp.status_code == 401:
        sys.exit("401 Unauthorized: check that your API key is correct.")
    if resp.status_code == 429:
        sys.exit("429: you've hit your monthly call limit.")
    resp.raise_for_status()
    return resp.json()


# ── Fetch + reshape ───────────────────────────────────────────
def fetch_stat_table(year: int, category: str) -> pd.DataFrame:
    """One row per player, one column per statType (YDS, TD, ATT ...)."""
    rows = api_get("/stats/player/season", {"year": year, "category": category})
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["stat"] = pd.to_numeric(df["stat"], errors="coerce")
    df["playerId"] = df["playerId"].astype(str)
    if "conference" not in df.columns:
        df["conference"] = "Unknown"
    df["conference"] = df["conference"].fillna("Unknown")
    wide = df.pivot_table(
        index=["playerId", "player", "team", "conference"],
        columns="statType",
        values="stat",
        aggfunc="first",
    ).reset_index()
    wide.columns.name = None
    return wide


def fetch_positions(year: int, position: str) -> pd.DataFrame:
    """playerId -> position lookup, since season stats don't include position."""
    rows = api_get("/player/usage", {"year": year, "position": position})
    if not rows:
        return pd.DataFrame(columns=["playerId", "position"])
    df = pd.DataFrame(rows)
    df["playerId"] = df["id"].astype(str)
    return df[["playerId", "position"]].drop_duplicates("playerId")


def col(df: pd.DataFrame, *names):
    """First column that exists (stat names can vary slightly)."""
    for n in names:
        if n in df.columns:
            return df[n]
    raise KeyError(f"None of {names} found. Columns available: {list(df.columns)}")


def finalize(out: pd.DataFrame, volume_col: str, minimum: int) -> pd.DataFrame:
    """FBS-only, minimum workload, and one row per player-season."""
    out = out[out[volume_col] >= minimum]
    if (out["conference"] != "Unknown").any():
        dropped = out[~out["conference"].isin(FBS_CONFERENCES)]
        if len(dropped):
            names = sorted(dropped["conference"].unique())
            print(f"  dropped {len(dropped)} non-FBS rows (conferences: {', '.join(names)})")
        out = out[out["conference"].isin(FBS_CONFERENCES)]
    else:
        print("  WARNING: no conference info returned, so FCS players were not filtered out.")
    out = out.sort_values(volume_col, ascending=False)
    return out.drop_duplicates(["season", "player", "team"]).reset_index(drop=True)


# ── Per-position builders ─────────────────────────────────────
def _merge_extra_stats(
    base_df: pd.DataFrame,
    year: int,
    category: str,
    col_map: dict[str, tuple[str, ...]],
) -> pd.DataFrame:
    """Left-merge extra statType columns (e.g., QB rushing, RB receiving) by playerId."""
    extra = fetch_stat_table(year, category)
    if extra.empty:
        for target_col in col_map:
            base_df[target_col] = 0.0
        return base_df

    keep = {"playerId": base_df["playerId"]}
    for target_col, candidates in col_map.items():
        found = next((c for c in candidates if c in extra.columns), None)
        keep[target_col] = (
            pd.to_numeric(extra[found], errors="coerce").fillna(0.0) if found else 0.0
        )

    extra_slim = pd.DataFrame(keep).drop_duplicates("playerId")
    merged = base_df.merge(extra_slim, on="playerId", how="left")
    for target_col in col_map:
        merged[target_col] = pd.to_numeric(merged[target_col], errors="coerce").fillna(0.0)
    return merged


def build_qb(year: int) -> pd.DataFrame:
    stats = fetch_stat_table(year, "passing")
    if stats.empty:
        return stats
    pos = fetch_positions(year, "QB")
    df = stats.merge(pos, on="playerId", how="inner")
    out = pd.DataFrame({
        "playerId": df["playerId"],
        "season": year,
        "player": df["player"],
        "team": df["team"],
        "conference": df["conference"],
        "attempts": col(df, "ATT"),
        "passing_yards": col(df, "YDS"),
        "passing_tds": col(df, "TD"),
    })
    comp = col(df, "COMPLETIONS", "COMP", "CMP")
    out["completion_pct"] = (comp / out["attempts"] * 100).round(2)
    out["int_pct"] = (col(df, "INT") / out["attempts"] * 100).round(2)
    out = _merge_extra_stats(out, year, "rushing", {
        "rushing_yards": ("YDS",),
        "rushing_tds": ("TD",),
    })
    finalized = finalize(out, "attempts", MIN_QB_ATTEMPTS)
    return finalized.drop(columns=["playerId"], errors="ignore")


def build_rb(year: int) -> pd.DataFrame:
    stats = fetch_stat_table(year, "rushing")
    if stats.empty:
        return stats
    pos = fetch_positions(year, "RB")
    df = stats.merge(pos, on="playerId", how="inner")
    out = pd.DataFrame({
        "playerId": df["playerId"],
        "season": year,
        "player": df["player"],
        "team": df["team"],
        "conference": df["conference"],
        "carries": col(df, "CAR"),
        "rushing_yards": col(df, "YDS"),
        "rushing_tds": col(df, "TD"),
    })
    out["ypc"] = (out["rushing_yards"] / out["carries"]).round(2)
    out = _merge_extra_stats(out, year, "receiving", {
        "receptions": ("REC",),
        "receiving_yards": ("YDS",),
    })
    finalized = finalize(out, "carries", MIN_RB_CARRIES)
    return finalized.drop(columns=["playerId"], errors="ignore")


def build_wr(year: int) -> pd.DataFrame:
    stats = fetch_stat_table(year, "receiving")
    if stats.empty:
        return stats
    pos = fetch_positions(year, "WR")
    df = stats.merge(pos, on="playerId", how="inner")
    out = pd.DataFrame({
        "season": year,
        "player": df["player"],
        "team": df["team"],
        "conference": df["conference"],
        "receptions": col(df, "REC"),
        "receiving_yards": col(df, "YDS"),
        "receiving_tds": col(df, "TD"),
    })
    out["ypr"] = (out["receiving_yards"] / out["receptions"]).round(2)
    return finalize(out, "receptions", MIN_WR_RECEPTIONS)


# ── Main ──────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="+", type=int, required=True)
    ap.add_argument("--out", default="data")
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(exist_ok=True)

    for name, builder in [("qb", build_qb), ("rb", build_rb), ("wr", build_wr)]:
        frames = []
        for year in args.years:
            print(f"Fetching {name.upper()} {year} ...")
            frames.append(builder(year))
        full = pd.concat([f for f in frames if not f.empty], ignore_index=True)
        path = out_dir / f"{name}_stats.csv"
        full.to_csv(path, index=False)
        print(f"  saved {len(full)} rows -> {path}")


if __name__ == "__main__":
    main()
