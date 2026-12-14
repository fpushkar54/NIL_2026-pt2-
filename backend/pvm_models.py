# ─────────────────────────────────────────────
#  NIL Valuation Engine · PVM Models
# ─────────────────────────────────────────────
#  Uses percentile scoring against real data when data/*.csv exists,
#  otherwise falls back to the original fixed-range normalization.
#  Weights can be overridden per call (e.g., from Streamlit sliders);
#  they're re-normalized to sum to 1, so sliders needn't add up exactly.

from backend.constants import QB_WEIGHTS, RB_WEIGHTS, WR_WEIGHTS
from backend.normalization import normalize_qb, normalize_rb, normalize_wr
from backend.percentile import percentile_norms


def _weighted(norms: dict, weights: dict) -> float:
    total = sum(weights.values())
    if total <= 0:
        return 0.0
    return round(sum(norms[k] * w for k, w in weights.items()) / total, 4)


def calculate_qb_pvm(passing_yards: float, passing_tds: float,
                     completion_pct: float, int_pct: float,
                     rushing_yards: float = 0.0, rushing_tds: float = 0.0,
                     weights: dict | None = None,
                     volume: float | None = None,
                     season: int | None = None) -> tuple[float, dict]:
    norms = percentile_norms(
        "QB",
        {
            "passing_yards": passing_yards,
            "passing_tds": passing_tds,
            "completion_pct": completion_pct,
            "int_pct": int_pct,
            "rushing_yards": rushing_yards,
            "rushing_tds": rushing_tds,
        },
        volume,
        season=season,
    ) or normalize_qb(
        passing_yards, passing_tds, completion_pct, int_pct,
        rushing_yards=rushing_yards, rushing_tds=rushing_tds,
    )
    return _weighted(norms, weights or QB_WEIGHTS), norms


def calculate_rb_pvm(rushing_yards: float, rushing_tds: float, ypc: float,
                     receiving_yards: float = 0.0, receiving_tds: float = 0.0,
                     receptions: float = 0.0,
                     weights: dict | None = None,
                     volume: float | None = None,
                     season: int | None = None) -> tuple[float, dict]:
    norms = percentile_norms(
        "RB",
        {
            "rushing_yards": rushing_yards,
            "rushing_tds": rushing_tds,
            "ypc": ypc,
            "receiving_yards": receiving_yards,
            "receiving_tds": receiving_tds,
            "receptions": receptions,
        },
        volume,
        season=season,
    ) or normalize_rb(
        rushing_yards, rushing_tds, ypc,
        receiving_yards=receiving_yards, receiving_tds=receiving_tds, receptions=receptions,
    )
    return _weighted(norms, weights or RB_WEIGHTS), norms


def calculate_wr_pvm(receptions: float, receiving_yards: float,
                     receiving_tds: float, ypr: float,
                     weights: dict | None = None,
                     volume: float | None = None,
                     season: int | None = None) -> tuple[float, dict]:
    norms = percentile_norms(
        "WR",
        {"receptions": receptions, "receiving_yards": receiving_yards,
         "receiving_tds": receiving_tds, "ypr": ypr},
        volume,
        season=season,
    ) or normalize_wr(receptions, receiving_yards, receiving_tds, ypr)
    return _weighted(norms, weights or WR_WEIGHTS), norms
