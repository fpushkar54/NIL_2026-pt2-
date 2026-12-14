# ─────────────────────────────────────────────
#  NIL Valuation Engine · NIL Recommendations
# ─────────────────────────────────────────────

from backend.pool import estimate_value, football_pool, CAP_YEAR


def get_nil_recommendation(tier: str, pvm_score: float, position: str,
                           season: int | None = None) -> dict:
    """
    Returns NIL recommendation details (keys: eligible, low, high, estimated,
    display, range_display, description). Dollar values are a player's share of
    a school's football budget, not a market price.
    """
    if tier == "Below NIL Threshold":
        return {
            "eligible": False,
            "low": 0,
            "high": 0,
            "display": "No Recommended NIL Allocation",
            "description": (
                "This player's current production metrics fall below the threshold "
                "for NIL valuation. Continued development and increased statistical "
                "production may qualify this athlete in future evaluations."
            ),
        }

    est = estimate_value(position, pvm_score, season)
    if est is None:
        return {
            "eligible": False,
            "low": 0,
            "high": 0,
            "display": "Dollar estimate unavailable",
            "description": (
                "Dollar estimates are built from player data files. "
                "Run fetch_cfbd.py to create the data folder, then reload the app."
            ),
        }

    estimated = round(est["estimated"] / 1000) * 1000
    low = round(est["p25"] / 1000) * 1000
    high = round(est["p90"] / 1000) * 1000
    pool_m = football_pool() / 1_000_000

    return {
        "eligible": True,
        "low": low,
        "high": high,
        "estimated": estimated,
        "display": f"${estimated:,.0f} estimated annual value",
        "range_display": f"{position} starters (25th to 90th percentile): ${low:,.0f} to ${high:,.0f}",
        "description": (
            f"Estimated share of a typical school's ${pool_m:.1f}M football budget "
            f"({CAP_YEAR} revenue-sharing cap) that this player's {str(season) + ' ' if season else ''}production would earn. "
            "This is not a market price or a contract offer. " + _tier_description(tier)
        ),
    }


def _tier_description(tier: str) -> str:
    descriptions = {
        "Elite": (
            "Elite-tier production sits at the very top of the position and "
            "earns a disproportionately large share of the budget."
        ),
        "High-Level Starter": (
            "High-level starters produce well above the typical starter "
            "and earn a larger than average share."
        ),
        "Starter": (
            "Starter-tier production is close to the typical starter "
            "at this position."
        ),
        "Contributor": (
            "Contributor-tier production is below the typical starter, "
            "so the estimated share is small."
        ),
    }
    return descriptions.get(tier, "")
