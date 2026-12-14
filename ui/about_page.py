# ─────────────────────────────────────────────
#  NIL Valuation Engine · About Page
# ─────────────────────────────────────────────

import streamlit as st
from backend.constants import RESEARCH_R2, POSITION_COLORS, TIERS
from backend.pool import football_pool, tier_shares, CAP_YEAR
from ui.components import page_header


def render_about():
    page_header(
        title="About the Model",
        subtitle="Methodology, research findings, and platform documentation.",
    )

    # ── Section 1: How It Works ──────────────
    st.markdown("""
<div style="font-size:11px; font-weight:700; letter-spacing:0.12em;
            text-transform:uppercase; color:#8b7f72; margin-bottom:16px;">
    How It Works
</div>
""", unsafe_allow_html=True)

    steps = [
        ("01", "Player Statistics", "Raw season stats entered for the selected position."),
        ("02", "Percentile Scoring", "Each metric is ranked against real FBS players at the same position."),
        ("03", "PVM Calculation", "Weighted composite, adjusted for the strength of the player's schedule and conference."),
        ("04", "Tier Assignment", "Score mapped to one of five performance tiers."),
        ("05", "NIL Recommendation", "The share of a school's football budget this production would earn."),
    ]

    cols = st.columns(5, gap="small")
    for i, (num, title, desc) in enumerate(steps):
        with cols[i]:
            st.markdown(f"""
<div style="
    background:#ffffff;
    border:1px solid #e8e4de;
    border-radius:10px;
    padding:20px 16px;
    text-align:center;
    height:100%;
">
    <div style="font-size:22px; font-weight:800; color:#e8e4de;
                margin-bottom:8px; letter-spacing:-0.02em;">{num}</div>
    <div style="font-size:13px; font-weight:700; color:#0d0d0d;
                margin-bottom:6px; line-height:1.3;">{title}</div>
    <div style="font-size:12px; color:#8b7f72; line-height:1.5;">{desc}</div>
</div>
""", unsafe_allow_html=True)

    st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)

    # ── Section 2: What You'll Receive ───────
    st.markdown("""
<div style="font-size:11px; font-weight:700; letter-spacing:0.12em;
            text-transform:uppercase; color:#8b7f72; margin-bottom:16px;">
    What You'll Receive
</div>
""", unsafe_allow_html=True)

    features = [
        ("PVM Score", "A normalized composite score from 0.000 to 1.000 reflecting overall production relative to position peers."),
        ("Tier Classification", "One of five performance tiers — Elite, High-Level Starter, Starter, Contributor, or Below NIL Threshold — based on PVM score."),
        ("NIL Recommendation", "Annual valuation range and estimated deal value derived from tier placement and score position within that tier."),
        ("Analytics Dashboard", "Interactive Plotly gauge and radar chart visualizing performance across all tracked metrics."),
        ("Downloadable Report", "Structured .txt valuation report including raw stats, normalized values, tier, and NIL recommendation."),
    ]

    col1, col2 = st.columns(2, gap="medium")
    for i, (title, desc) in enumerate(features):
        with (col1 if i % 2 == 0 else col2):
            st.markdown(f"""
<div class="nil-card" style="margin-bottom:12px;">
    <div style="font-size:14px; font-weight:700; color:#0d0d0d;
                margin-bottom:6px;">{title}</div>
    <div style="font-size:13px; color:#6b5f52; line-height:1.6;">{desc}</div>
</div>
""", unsafe_allow_html=True)

    st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)

    # ── Section 3: Research Findings ─────────
    st.markdown("""
<div style="font-size:11px; font-weight:700; letter-spacing:0.12em;
            text-transform:uppercase; color:#8b7f72; margin-bottom:16px;">
    Research Findings
</div>
""", unsafe_allow_html=True)

    r2_cols = st.columns(3, gap="medium")
    positions = ["QB", "RB", "WR"]
    summaries = [
        "Weak relationship between statistical production and NIL valuation.",
        "Weak relationship between statistical production and NIL valuation.",
        "Strongest correlation in the study — receiving production shows meaningful predictive value.",
    ]

    for i, pos in enumerate(positions):
        r2 = RESEARCH_R2[pos]
        color = POSITION_COLORS[pos]
        with r2_cols[i]:
            st.markdown(f"""
<div class="nil-card" style="border-top:3px solid {color}; text-align:center;">
    <div style="font-size:11px; font-weight:700; letter-spacing:0.12em;
                text-transform:uppercase; color:{color}; margin-bottom:10px;">
        {pos}
    </div>
    <div style="font-size:36px; font-weight:800; color:#0d0d0d;
                letter-spacing:-0.03em; margin-bottom:6px;">
        R² = {r2}
    </div>
    <div style="font-size:12px; color:#8b7f72; line-height:1.5;">
        {summaries[i]}
    </div>
</div>
""", unsafe_allow_html=True)

    st.markdown("""
<div class="nil-card" style="margin-top:16px; background:#f9f7f4;">
    <div style="font-size:13px; font-weight:700; color:#0d0d0d; margin-bottom:10px;">
        Key Takeaway
    </div>
    <div style="font-size:13px; color:#4a4035; line-height:1.7;">
        Across all three positions, statistical production alone is a weak predictor of NIL value.
        School brand equity, recruiting reputation, social media reach, and marketability
        remain dominant drivers of NIL deal size — factors this model intentionally excludes
        to isolate pure on-field performance value.
    </div>
</div>
""", unsafe_allow_html=True)

    # ── Tier Reference ────────────────────────
    st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)
    st.markdown("""
<div style="font-size:11px; font-weight:700; letter-spacing:0.12em;
            text-transform:uppercase; color:#8b7f72; margin-bottom:16px;">
    Tier Reference
</div>
""", unsafe_allow_html=True)

    # badge colors per tier (background, text)
    tier_styles = {
        "Elite":               ("#0d0d0d", "#ffffff"),
        "High-Level Starter":  ("#dbeafe", "#1d4ed8"),
        "Starter":             ("#dcfce7", "#16a34a"),
        "Contributor":         ("#fef3c7", "#d97706"),
        "Below NIL Threshold": ("#fee2e2", "#dc2626"),
    }
    shares = tier_shares()   # share of starters in each tier, from the real data

    # highest tier first
    for tier_name, bounds in sorted(TIERS.items(), key=lambda kv: kv[1]["min"], reverse=True):
        bg, tc = tier_styles.get(tier_name, ("#f4f2ee", "#4a4035"))
        if tier_name == "Below NIL Threshold":
            score_range = f"< {bounds['min'] + (bounds['max'] - bounds['min']):.2f}"
            right_text = "No allocation"
        else:
            score_range = f"{bounds['min']:.2f} – {min(bounds['max'], 1.0):.2f}"
            right_text = f"about {shares[tier_name]:.0%} of starters" if shares else ""
        st.markdown(f"""
<div style="
    display:flex; align-items:center; justify-content:space-between;
    background:#ffffff; border:1px solid #e8e4de; border-radius:8px;
    padding:14px 20px; margin-bottom:8px;
">
    <div style="display:flex; align-items:center; gap:14px;">
        <span style="background:{bg}; color:{tc}; font-size:12px; font-weight:700;
                     padding:4px 10px; border-radius:5px; white-space:nowrap;">
            {tier_name}
        </span>
        <span style="font-size:13px; color:#4a4035;">PVM {score_range}</span>
    </div>
    <span style="font-size:13px; font-weight:600; color:#0d0d0d;">{right_text}</span>
</div>
""", unsafe_allow_html=True)

    # ── How dollar values and schedule strength work ──
    pool_m = football_pool() / 1_000_000
    st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)
    st.markdown(f"""
<div style="font-size:11px; font-weight:700; letter-spacing:0.12em;
            text-transform:uppercase; color:#8b7f72; margin-bottom:16px;">
    How We Estimate Dollar Value
</div>
<div class="nil-card" style="background:#f9f7f4;">
    <div style="font-size:13px; color:#4a4035; line-height:1.7;">
        We don't try to predict what the market will pay. We ask a different question:
        if a school had a fixed football budget, about ${pool_m:.1f}M for {CAP_YEAR}, how much of it
        would this player's production earn?
        <br><br>
        Each starting spot (quarterback, running back, receiver) gets a share of that budget.
        A player with average production at his position earns exactly that share. Players who
        produce more earn more, and the best earn disproportionately more. The budget comes from
        the NCAA revenue-sharing cap, so the estimates update when the cap changes and when new
        season stats are loaded.
        <br><br>
        <b>Schedule strength.</b> The same stats mean more against tougher competition. When you
        pick a team, the score is nudged up or down based on how strong that team's schedule and
        conference were that season, using team ratings from CollegeFootballData.
        <br><br>
        <b>Era-adjusted scoring.</b> Every stat is first measured against the average and spread of
        its own season, then ranked against all players from every season loaded. That keeps the
        pool large without letting high- or low-scoring years distort the ranking.
        <br><br>
        <b>Closest comparable seasons.</b> The results page lists past player-seasons whose
        percentile profile most resembles the player's, so you can see who he looked like.
    </div>
</div>
""", unsafe_allow_html=True)

    st.markdown("<div style='height:48px;'></div>", unsafe_allow_html=True)
