"""
NIL Valuation Engine · fetch_sos.py
Builds data/sos.csv: each FBS team's strength of schedule, per season.

How strength of schedule (SOS) is measured here:
  1. Get every FBS team's SRS rating. SRS is CollegeFootballData's team-strength
     rating, built from scoring margins and already adjusted for opponents.
  2. Get every regular-season game.
  3. A team's SOS = the average SRS rating of the teams it played.

Run (same steps as fetch_cfbd.py, with your key set in this Terminal window):
    python fetch_sos.py --years 2022 2023 2024 2025
"""

import argparse                      # reads options typed after the command, like --years
import os                            # reads your API key from the environment
import sys                           # lets the script stop with a message
from pathlib import Path             # builds file paths that work on any computer

import pandas as pd                  # table tool (rows and columns)
import requests                      # sends web requests to the CFBD API

BASE = "https://api.collegefootballdata.com"   # the API's address

# The ratings list also contains FCS teams. We only rank FBS teams against
# each other, so keep these conferences and drop the rest.
FBS_CONFERENCES = {
    "ACC", "American Athletic", "Big 12", "Big Ten", "Conference USA",
    "FBS Independents", "Mid-American", "Mountain West", "Pac-12", "SEC",
    "Sun Belt",
}

# How the final "competition" score mixes its two parts (0 to 1):
# 0.5 = half team schedule strength, half conference strength.
COMPETITION_BLEND = 0.5


def api_get(path: str, params: dict):
    """Ask the API for data and return it as Python lists/dicts."""
    key = os.environ.get("CFBD_API_KEY")        # look for your key (set with `export`)
    if not key:
        sys.exit("CFBD_API_KEY is not set. Run the export command first.")
    resp = requests.get(
        BASE + path,                                              # address + endpoint
        headers={"Authorization": f"Bearer {key}",                # proves who you are
                 "Accept": "application/json"},                   # we want JSON back
        params=params,                                            # e.g. year=2025
        timeout=60,                                               # give up after 60 s
    )
    if resp.status_code == 401:
        sys.exit("401 Unauthorized: check that your API key is correct.")
    if resp.status_code == 429:
        sys.exit("429: you've hit your monthly call limit.")
    resp.raise_for_status()          # any other error becomes a visible failure
    return resp.json()               # turn the reply into Python data


def fetch_ratings(year: int):
    """Return ({team: SRS rating}, {team: conference}) for one season."""
    fbs_rows = api_get("/ratings/srs", {"year": year})       # FBS teams only
    ratings = {r["team"]: r["rating"] for r in fbs_rows if r.get("rating") is not None}
    conferences = {r["team"]: r.get("conference") for r in fbs_rows}
    fbs_teams = set(ratings)                                  # remember who is FBS

    # Also try the "expanded" list, which includes FCS teams. If it isn't
    # available, we simply fill FCS opponents with a low default later.
    try:
        for r in api_get("/ratings/srs/expanded", {"year": year}):
            if r.get("rating") is not None:
                ratings.setdefault(r["team"], r["rating"])    # add only new teams
    except Exception as err:
        print(f"  note: expanded ratings unavailable for {year} ({err})")
    return ratings, conferences, fbs_teams


def build_year(year: int) -> pd.DataFrame:
    ratings, conferences, fbs_teams = fetch_ratings(year)

    # A fallback rating for opponents we have no rating for (usually FCS teams):
    # the 5th percentile of FBS ratings, i.e. a clearly weak opponent.
    fbs_values = pd.Series([ratings[t] for t in fbs_teams])
    fallback = float(fbs_values.quantile(0.05))

    games = api_get("/games", {"year": year, "seasonType": "regular"})
    opponents = {t: [] for t in fbs_teams}                    # team -> list of opponents
    for g in games:
        if g.get("completed") is False:                       # skip unplayed games
            continue
        home, away = g.get("homeTeam"), g.get("awayTeam")
        if home in opponents:
            opponents[home].append(away)                      # away team was home's opponent
        if away in opponents:
            opponents[away].append(home)                      # and vice versa

    rows = []
    for team, opps in opponents.items():
        if not opps:                                          # no games found: skip team
            continue
        opp_ratings = [ratings.get(o, fallback) for o in opps]
        unrated = sum(1 for o in opps if o not in ratings)    # how many used the fallback
        rows.append({
            "season": year,
            "team": team,
            "conference": conferences.get(team),
            "srs": round(ratings[team], 2),                   # the team's own strength
            "sos": round(sum(opp_ratings) / len(opp_ratings), 2),   # average opponent rating
            "games": len(opps),
            "unrated_opponents": unrated,
        })

    df = pd.DataFrame(rows)
    df["sos_pct"] = df["sos"].rank(pct=True).round(3)         # 0 = easiest, 1 = hardest
    return df


def finalize(full: pd.DataFrame, data_dir: Path) -> pd.DataFrame:
    """Keep FBS only, fill gaps, and add the percentile columns the app uses."""
    full = full.copy()

    # A team can come back with no conference. Borrow it from your player files.
    lookup = {}
    for pos in ("qb", "rb", "wr"):
        f = data_dir / f"{pos}_stats.csv"
        if f.exists():
            p = pd.read_csv(f)
            if "conference" in p.columns:
                for s_, t_, c_ in zip(p["season"], p["team"], p["conference"]):
                    lookup[(s_, t_)] = c_
    gap = full["conference"].isna()                       # rows with no conference
    full.loc[gap, "conference"] = [lookup.get((s_, t_))
                                   for s_, t_ in zip(full.loc[gap, "season"], full.loc[gap, "team"])]

    full = full[full["conference"].isin(FBS_CONFERENCES)].copy()   # FBS teams only

    # Schedule strength rank among FBS teams: 0 = easiest, 1 = hardest.
    full["sos_pct"] = full.groupby("season")["sos"].rank(pct=True).round(3)

    # Conference strength = average SRS of the conference's teams that season,
    # then ranked against all FBS teams (so tiny conferences don't distort it).
    conf_avg = full.groupby(["season", "conference"])["srs"].transform("mean")
    full["conf_srs"] = conf_avg.round(2)
    full["conf_pct"] = [
        round(float((full.loc[full["season"] == s_, "srs"] < v).mean()), 3)
        for s_, v in zip(full["season"], conf_avg)
    ]

    # One competition score per team: blend of schedule strength and conference strength.
    full["competition"] = (COMPETITION_BLEND * full["sos_pct"]
                           + (1 - COMPETITION_BLEND) * full["conf_pct"]).round(3)
    return full.reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="+", type=int, required=True)
    ap.add_argument("--out", default="data")
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(exist_ok=True)                              # make the data folder if needed

    frames = []
    for year in args.years:
        print(f"Fetching schedule strength {year} ...")
        df = build_year(year)
        print(f"  {len(df)} FBS teams")
        frames.append(df)
    full = finalize(pd.concat(frames, ignore_index=True), out_dir)
    path = out_dir / "sos.csv"
    full.to_csv(path, index=False)
    print(f"saved {len(full)} rows -> {path}")

    # Check: do team names here match the names in your player files?
    latest = int(full["season"].max())
    names = set(full[full["season"] == latest]["team"])
    for pos in ("qb", "rb", "wr"):
        f = out_dir / f"{pos}_stats.csv"
        if f.exists():
            p = pd.read_csv(f)
            missing = sorted(set(p[p["season"] == latest]["team"]) - names)
            if missing:
                print(f"  {pos.upper()} teams with no SOS match in {latest}: {missing}")
            else:
                print(f"  {pos.upper()}: all teams matched")


if __name__ == "__main__":
    main()
