# ─────────────────────────────────────────────
#  NIL Valuation Engine · QB Calculator
# ─────────────────────────────────────────────

import streamlit as st
from backend.pvm_models import calculate_qb_pvm
from backend.tiers import classify_tier
from backend.nil_recommendations import get_nil_recommendation
from backend.schedule import (
    apply_schedule,
    available as schedule_available,
    teams as schedule_teams,
    seasons as schedule_seasons,
    NO_ADJUSTMENT,
)
from ui.components import page_header


def render_qb():
    page_header(
        title="Quarterback Evaluator",
        subtitle="Enter season statistics to generate a PVM score and NIL valuation.",
        position="QB",
    )

    with st.form("qb_form", clear_on_submit=False):
        st.markdown("""
<div style="font-size:11px; font-weight:700; letter-spacing:0.12em;
            text-transform:uppercase; color:#8b7f72; margin-bottom:16px;">
    Player Information
</div>
""", unsafe_allow_html=True)

        player_name = st.text_input(
            "Player Name",
            placeholder="e.g. Ryan Leaf",
            key="qb_name",
        )

        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        st.markdown("""
<div style="font-size:11px; font-weight:700; letter-spacing:0.12em;
            text-transform:uppercase; color:#8b7f72; margin:8px 0 16px 0;">
    Season Statistics
</div>
""", unsafe_allow_html=True)

        col1, col2 = st.columns(2, gap="medium")

        with col1:
            passing_yards = st.number_input(
                "Passing Yards",
                min_value=0, max_value=6000, value=3500, step=50,
                help="Season passing yards (range: 0 – 5,000+)",
                key="qb_yards",
            )
            completion_pct = st.number_input(
                "Completion %",
                min_value=0.0, max_value=100.0, value=65.0, step=0.5,
                help="Completion percentage (range: 40 – 80%)",
                key="qb_comp",
            )
            rushing_yards = st.number_input(
                "Rushing Yards",
                min_value=0, max_value=2500, value=250, step=25,
                help="Season rushing yards (range: 0 – 1,200+)",
                key="qb_rush_yards",
            )

        with col2:
            passing_tds = st.number_input(
                "Passing TDs",
                min_value=0, max_value=60, value=28, step=1,
                help="Season passing touchdowns (range: 0 – 50)",
                key="qb_tds",
            )
            int_pct = st.number_input(
                "INT %",
                min_value=0.0, max_value=15.0, value=2.5, step=0.1,
                help="Interception percentage – lower is better (range: 0 – 10%)",
                key="qb_int",
            )
            rushing_tds = st.number_input(
                "Rushing TDs",
                min_value=0, max_value=30, value=3, step=1,
                help="Season rushing touchdowns (range: 0 – 15)",
                key="qb_rush_tds",
            )

        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

        # Weight reference
        # ── Competition level (optional) ──────────
        team_choice, season_choice = None, None
        if schedule_available():
            st.markdown("""
<div style="font-size:11px; font-weight:700; letter-spacing:0.12em;
            text-transform:uppercase; color:#8b7f72; margin:8px 0 16px 0;">
    Season &amp; Competition
</div>
""", unsafe_allow_html=True)
            sched_col1, sched_col2 = st.columns(2, gap="medium")
            with sched_col1:
                team_choice = st.selectbox(
                    "Team (optional)",
                    [NO_ADJUSTMENT] + schedule_teams(),
                    help="Optional. Adjusts the score for how tough the team's schedule and conference were.",
                    key="qb_team",
                )
            with sched_col2:
                season_choice = st.selectbox(
                    "Season",
                    schedule_seasons(),
                    help="Scores are ranked against players from this same season.",
                    key="qb_season",
                )
            st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

        with st.expander("Model Weights", expanded=False):
            st.markdown("""
<div style="font-size:13px; color:#4a4035; line-height:2.0;">
    <b>Passing Yards</b> — 28%<br>
    <b>Passing TDs</b> — 28%<br>
    <b>Completion %</b> — 16%<br>
    <b>INT %</b> — 8% <em>(inverted)</em><br>
    <b>Rushing Yards</b> — 12%<br>
    <b>Rushing TDs</b> — 8%
</div>
""", unsafe_allow_html=True)

        submitted = st.form_submit_button(
            "Calculate PVM Score →",
            use_container_width=True,
            type="primary",
        )

    if submitted:
        if not player_name.strip():
            st.warning("Please enter a player name.")
            return

        raw_score, norms = calculate_qb_pvm(
            passing_yards, passing_tds, completion_pct, int_pct,
            rushing_yards=rushing_yards, rushing_tds=rushing_tds,
            season=season_choice,
        )
        sched     = apply_schedule(raw_score, team_choice, season_choice)
        pvm_score = sched["score"]
        tier    = classify_tier(pvm_score)
        nil_rec = get_nil_recommendation(tier, pvm_score, "QB", season_choice)

        st.session_state.result = {
            "player_name": player_name.strip(),
            "position":    "QB",
            "pvm_score":   pvm_score,
            "tier":        tier,
            "nil_rec":     nil_rec,
            "normalized":  norms,
            "schedule":    sched,
            "inputs": {
                "Passing Yards":  passing_yards,
                "Passing TDs":    passing_tds,
                "Completion %":   f"{completion_pct:.1f}%",
                "INT %":          f"{int_pct:.1f}%",
                "Rushing Yards":  rushing_yards,
                "Rushing TDs":    rushing_tds,
            },
        }
        st.session_state.page = "results"
        st.rerun()
