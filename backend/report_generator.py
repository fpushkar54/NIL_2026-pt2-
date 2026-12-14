from datetime import datetime
from io import BytesIO
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PAGE_W, PAGE_H = landscape(letter)

# Three-color palette: Warm Cream, Forest Emerald, Burnished Copper
CREAM_HEX = "#f7f4eb"
CREAM_ALT_HEX = "#efe9d8"
EMERALD_HEX = "#14452f"
COPPER_HEX = "#a65e2e"
INK_HEX = "#17201c"
MUTED_HEX = "#526059"
RULE_HEX = "#cfc5b0"

CREAM = HexColor(CREAM_HEX)
CREAM_ALT = HexColor(CREAM_ALT_HEX)
EMERALD = HexColor(EMERALD_HEX)
COPPER = HexColor(COPPER_HEX)
INK = HexColor(INK_HEX)
MUTED = HexColor(MUTED_HEX)
RULE = HexColor(RULE_HEX)

LABEL_MAP = {
    "passing_yards": "Pass Yds",
    "passing_tds": "Pass TDs",
    "completion_pct": "Comp %",
    "int_pct": "INT %",
    "rushing_yards": "Rush Yds",
    "rushing_tds": "Rush TDs",
    "total_tds": "Total TDs",
    "ypc": "YPC",
    "receiving_yards": "Rec Yds",
    "receiving_tds": "Rec TDs",
    "receptions": "Receptions",
    "ypr": "YPR",
}


def _fmt_raw(val) -> str:
    if val is None:
        return "—"
    s = str(val).strip()
    if s in ("", "-", "—", "None", "nan", "NaN"):
        return "—"
    return s


def _styles() -> dict[str, ParagraphStyle]:
    return {
        "banner_title": ParagraphStyle(
            "banner_title",
            fontName="Helvetica-Bold",
            fontSize=11.5,
            textColor=white,
            leading=14,
        ),
        "banner_sub": ParagraphStyle(
            "banner_sub",
            fontName="Helvetica",
            fontSize=8.0,
            textColor=HexColor("#dce8e1"),
            leading=10.5,
        ),
        "sec": ParagraphStyle(
            "sec",
            fontName="Helvetica-Bold",
            fontSize=9.0,
            textColor=white,
            leading=11.5,
        ),
        "k": ParagraphStyle(
            "k",
            fontName="Helvetica-Bold",
            fontSize=8.8,
            textColor=INK,
            leading=11.5,
        ),
        "v": ParagraphStyle(
            "v",
            fontName="Helvetica",
            fontSize=8.8,
            textColor=INK,
            leading=11.5,
        ),
        "v_em": ParagraphStyle(
            "v_em",
            fontName="Helvetica-Bold",
            fontSize=9.2,
            textColor=EMERALD,
            leading=12.0,
        ),
        "v_co": ParagraphStyle(
            "v_co",
            fontName="Helvetica-Bold",
            fontSize=9.2,
            textColor=COPPER,
            leading=12.0,
        ),
        "th": ParagraphStyle(
            "th",
            fontName="Helvetica-Bold",
            fontSize=8.4,
            textColor=INK,
            leading=11.0,
        ),
        "td": ParagraphStyle(
            "td",
            fontName="Helvetica",
            fontSize=8.5,
            textColor=INK,
            leading=11.0,
        ),
        "td_num": ParagraphStyle(
            "td_num",
            fontName="Helvetica-Bold",
            fontSize=8.5,
            textColor=EMERALD,
            leading=11.0,
        ),
        "note_body": ParagraphStyle(
            "note_body",
            fontName="Helvetica",
            fontSize=8.3,
            textColor=INK,
            leading=11.0,
        ),
    }


def _make_radar_png(labels: list[str], values: list[float], pvm: float) -> BytesIO:
    buf = BytesIO()
    n = len(labels)
    if n < 3:
        fig, ax = plt.subplots(figsize=(4.6, 2.25), dpi=220)
        fig.patch.set_facecolor(CREAM_HEX)
        ax.set_facecolor(CREAM_HEX)
        y_pos = np.arange(max(1, n))
        vals = values if n > 0 else [pvm]
        lbls = labels if n > 0 else ["PVM"]
        ax.barh(y_pos, vals, color=EMERALD_HEX, height=0.55)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(lbls, fontsize=7.5, color=INK_HEX)
        ax.set_xlim(0, 1.0)
        ax.set_title(f"Normalized Profile (PVM {pvm:.3f})", fontsize=8.5, fontweight="bold", color=EMERALD_HEX)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        fig.tight_layout(pad=0.5)
        fig.savefig(buf, format="png", facecolor=CREAM_HEX)
        plt.close(fig)
        buf.seek(0)
        return buf

    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    vals = [max(0.0, min(1.0, float(v))) for v in values]
    angles_closed = angles + angles[:1]
    vals_closed = vals + vals[:1]

    fig = plt.figure(figsize=(4.6, 2.30), dpi=220)
    fig.patch.set_facecolor(CREAM_HEX)
    ax = fig.add_subplot(111, polar=True)
    ax.set_facecolor(CREAM_ALT_HEX)

    ax.plot(angles_closed, vals_closed, color=COPPER_HEX, linewidth=1.8)
    ax.fill(angles_closed, vals_closed, color=EMERALD_HEX, alpha=0.35)

    ax.set_ylim(0, 1.0)
    ax.set_yticks([0.25, 0.50, 0.75, 1.00])
    ax.set_yticklabels(["0.25", "0.50", "0.75", "1.00"], fontsize=6, color=MUTED_HEX)
    ax.set_xticks(angles)
    ax.set_xticklabels(labels, fontsize=7.2, fontweight="bold", color=INK_HEX)
    ax.grid(color=RULE_HEX, linewidth=0.6)
    ax.spines["polar"].set_color(RULE_HEX)
    ax.set_title(f"Skill Profile Radar  ·  PVM {pvm:.3f}", fontsize=8.5, fontweight="bold", color=EMERALD_HEX, pad=10)

    fig.tight_layout(pad=0.4)
    fig.savefig(buf, format="png", facecolor=CREAM_HEX)
    plt.close(fig)
    buf.seek(0)
    return buf


def _make_bars_png(labels: list[str], values: list[float]) -> BytesIO:
    buf = BytesIO()
    fig, ax = plt.subplots(figsize=(4.6, 2.30), dpi=220)
    fig.patch.set_facecolor(CREAM_HEX)
    ax.set_facecolor(CREAM_ALT_HEX)

    if not labels:
        labels = ["Composite"]
        values = [0.0]

    y = np.arange(len(labels))
    vals = [max(0.0, min(1.0, float(v))) for v in values]
    colors = [COPPER_HEX if v >= 0.80 else EMERALD_HEX for v in vals]

    ax.barh(y, vals, color=colors, height=0.58, edgecolor="none")
    ax.axvline(0.50, color=COPPER_HEX, linestyle="--", linewidth=0.9, label="0.50 Benchmark")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=7.2, fontweight="bold", color=INK_HEX)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.05)
    ax.set_xlabel("Normalized Score (0.0 – 1.0)", fontsize=7, color=MUTED_HEX)
    ax.tick_params(axis="x", labelsize=6.8, colors=MUTED_HEX)
    ax.set_title("Normalized Metric Breakdown", fontsize=8.5, fontweight="bold", color=EMERALD_HEX, pad=7)
    ax.grid(axis="x", color=RULE_HEX, linewidth=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(RULE_HEX)
    ax.spines["bottom"].set_color(RULE_HEX)
    ax.legend(loc="lower right", fontsize=6.5, frameon=True, facecolor=CREAM_HEX, edgecolor=RULE_HEX)

    fig.tight_layout(pad=0.45)
    fig.savefig(buf, format="png", facecolor=CREAM_HEX)
    plt.close(fig)
    buf.seek(0)
    return buf


def generate_pdf_report(result: dict) -> bytes:
    buffer = BytesIO()
    name = result.get("player_name", "Unknown Player")
    position = result.get("position", "QB")
    pvm = float(result.get("pvm_score", 0.0) or 0.0)
    tier = result.get("tier", "Contributor")
    nil_rec = result.get("nil_rec", {}) or {}
    inputs = result.get("inputs", {}) or {}
    norms = result.get("normalized", {}) or {}
    now = datetime.now().strftime("%B %d, %Y")

    eligible = bool(nil_rec.get("eligible", False))
    estimated = nil_rec.get("estimated", 0) if eligible else None
    nil_range = nil_rec.get("range_display", "—") if eligible else "N/A"
    nil_desc = nil_rec.get("description", "")
    est_str = f"${estimated:,.0f}" if eligible and estimated is not None else "No Allocation"

    S = _styles()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        leftMargin=0.42 * inch,
        rightMargin=0.42 * inch,
        topMargin=0.38 * inch,
        bottomMargin=0.34 * inch,
        title=f"{name} ({position}) — NIL Scouting Report",
        author="NIL Valuation Engine",
    )
    total_w = PAGE_W - 0.84 * inch
    left_w = total_w * 0.47
    gap_w = total_w * 0.02
    right_w = total_w * 0.51

    def draw_bg(canvas, _doc):
        canvas.saveState()
        canvas.setFillColor(CREAM)
        canvas.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
        canvas.restoreState()

    # ── Top Title Banner ────────────────────
    title_banner = Table(
        [[
            Paragraph(f"{name.upper()}  ·  {position} SCOUTING & NIL WORKSHEET", S["banner_title"]),
            Paragraph(f"{tier}  ·  {now}", S["banner_sub"]),
        ]],
        colWidths=[total_w * 0.72, total_w * 0.28],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), EMERALD),
            ("LINEBELOW", (0, 0), (-1, -1), 2.0, COPPER),
            ("ALIGN", (0, 0), (0, 0), "LEFT"),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]),
    )

    # ── Left Column Tables ────────────────────
    info_rows = [
        [Paragraph("Player Information", S["sec"]), Paragraph("", S["sec"])],
        [Paragraph("Player Name", S["k"]), Paragraph(name, S["v_em"])],
        [Paragraph("Position", S["k"]), Paragraph(position, S["v"])],
        [Paragraph("Tier", S["k"]), Paragraph(tier, S["v_co"])],
        [Paragraph("NIL Status", S["k"]), Paragraph("Eligible" if eligible else "Not Eligible", S["v"])],
        [Paragraph("PVM Score", S["k"]), Paragraph(f"{pvm:.3f} / 1.000", S["v_em"])],
        [Paragraph("Est. Annual NIL", S["k"]), Paragraph(est_str, S["v_co"])],
        [Paragraph("Peer Range", S["k"]), Paragraph(nil_range, S["v"])],
    ]
    info_tbl = Table(
        info_rows,
        colWidths=[left_w * 0.36, left_w * 0.64],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), EMERALD),
            ("SPAN", (0, 0), (-1, 0)),
            ("TOPPADDING", (0, 0), (-1, 0), 4),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 1), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 3),
            *[("BACKGROUND", (0, i), (-1, i), CREAM_ALT) for i in range(2, len(info_rows), 2)],
            ("LINEBELOW", (0, 0), (-1, -1), 0.35, RULE),
            ("LINEAFTER", (0, 1), (0, -1), 0.35, RULE),
            ("BOX", (0, 0), (-1, -1), 0.6, EMERALD),
        ]),
    )

    keyed_inputs = {}
    for k, v in (inputs or {}).items():
        keyed_inputs[str(k)] = v
        canon_k = str(k).strip().lower().replace(" ", "_").replace("%", "pct")
        keyed_inputs[canon_k] = v

    raw_vals = list((inputs or {}).values())
    norm_items = list((norms or {}).items())
    stat_rows = [
        [Paragraph("Stat Breakdown", S["sec"]), Paragraph("", S["sec"]), Paragraph("", S["sec"])],
        [Paragraph("Metric", S["th"]), Paragraph("Raw", S["th"]), Paragraph("Norm", S["th"])],
    ]
    chart_labels: list[str] = []
    chart_vals: list[float] = []

    for idx, (nk, nv) in enumerate(norm_items):
        canon_nk = str(nk).strip().lower().replace(" ", "_").replace("%", "pct")
        if nk in keyed_inputs:
            raw_src = keyed_inputs[nk]
        elif canon_nk in keyed_inputs:
            raw_src = keyed_inputs[canon_nk]
        elif idx < len(raw_vals):
            raw_src = raw_vals[idx]
        else:
            raw_src = 0
        raw = _fmt_raw(raw_src)
        if raw == "—":
            raw = "0"
        lbl = LABEL_MAP.get(nk, nk.replace("_", " ").title())
        f_nv = float(nv or 0.0)
        chart_labels.append(lbl)
        chart_vals.append(f_nv)
        stat_rows.append([
            Paragraph(lbl, S["td"]),
            Paragraph(raw, S["td"]),
            Paragraph(f"{f_nv:.3f}", S["td_num"]),
        ])

    stat_tbl = Table(
        stat_rows,
        colWidths=[left_w * 0.48, left_w * 0.26, left_w * 0.26],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), EMERALD),
            ("SPAN", (0, 0), (-1, 0)),
            ("BACKGROUND", (0, 1), (-1, 1), CREAM_ALT),
            ("TOPPADDING", (0, 0), (-1, 0), 4),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
            ("TOPPADDING", (0, 1), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            *[("BACKGROUND", (0, i), (-1, i), CREAM_ALT) for i in range(3, len(stat_rows), 2)],
            ("LINEBELOW", (0, 0), (-1, -1), 0.35, RULE),
            ("LINEAFTER", (0, 1), (1, -1), 0.35, RULE),
            ("ALIGN", (1, 1), (-1, -1), "CENTER"),
            ("BOX", (0, 0), (-1, -1), 0.6, EMERALD),
        ]),
    )

    note_txt = (
        f"{nil_desc} " if nil_desc else ""
    ) + f"Range ({nil_range}) frames peer starter value; {est_str} reflects share of a $16.2M cap ({now})."

    note_tbl = Table(
        [
            [Paragraph("Valuation Note", S["sec"])],
            [Paragraph(note_txt, S["note_body"])],
        ],
        colWidths=[left_w],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), COPPER),
            ("TOPPADDING", (0, 0), (-1, 0), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 3.5),
            ("TOPPADDING", (0, 1), (-1, 1), 4),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("BOX", (0, 0), (-1, -1), 0.6, COPPER),
        ]),
    )

    left_stack = Table(
        [
            [info_tbl],
            [Spacer(1, 5)],
            [stat_tbl],
            [Spacer(1, 5)],
            [note_tbl],
        ],
        colWidths=[left_w],
        style=TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]),
    )

    # ── Right Column Charts ───────────────────
    radar_png = _make_radar_png(chart_labels, chart_vals, pvm)
    bars_png = _make_bars_png(chart_labels, chart_vals)

    radar_img = Image(radar_png, width=right_w, height=3.15 * inch, kind="bound")
    bars_img = Image(bars_png, width=right_w, height=3.15 * inch, kind="bound")

    top_chart_card = Table(
        [
            [Paragraph(f"{position} Radar & Composite", S["sec"])],
            [radar_img],
        ],
        colWidths=[right_w],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), EMERALD),
            ("TOPPADDING", (0, 0), (-1, 0), 4),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
            ("TOPPADDING", (0, 1), (-1, 1), 3),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("ALIGN", (0, 1), (-1, 1), "CENTER"),
            ("BOX", (0, 0), (-1, -1), 0.6, EMERALD),
        ]),
    )

    bot_chart_card = Table(
        [
            [Paragraph("Normalized vs. 0.50 Benchmark", S["sec"])],
            [bars_img],
        ],
        colWidths=[right_w],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), COPPER),
            ("TOPPADDING", (0, 0), (-1, 0), 4),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
            ("TOPPADDING", (0, 1), (-1, 1), 3),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("ALIGN", (0, 1), (-1, 1), "CENTER"),
            ("BOX", (0, 0), (-1, -1), 0.6, COPPER),
        ]),
    )

    right_stack = Table(
        [
            [top_chart_card],
            [Spacer(1, 5)],
            [bot_chart_card],
        ],
        colWidths=[right_w],
        style=TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]),
    )

    board = Table(
        [[left_stack, Spacer(gap_w, 1), right_stack]],
        colWidths=[left_w, gap_w, right_w],
        style=TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]),
    )

    doc.build([title_banner, Spacer(1, 6), board], onFirstPage=draw_bg, onLaterPages=draw_bg)
    return buffer.getvalue()


def generate_txt_report(result: dict) -> str:
    now     = datetime.now().strftime("%B %d, %Y  %I:%M %p")
    name    = result.get("player_name", "Unknown Player")
    pos     = result.get("position", "—")
    pvm     = result.get("pvm_score", 0.0)
    tier    = result.get("tier", "—")
    nil_rec = result.get("nil_rec", {})
    inputs  = result.get("inputs", {})
    norms   = result.get("normalized", {})

    nil_line  = nil_rec.get("display", "No Recommended NIL Allocation")
    nil_desc  = nil_rec.get("description", "")
    nil_range = nil_rec.get("range_display", "—") if nil_rec.get("eligible") else "N/A"

    lines = [
        "=" * 60,
        "  COLLEGE FOOTBALL NIL VALUATION ENGINE",
        "  Performance-Based Athlete Valuation Report",
        "=" * 60, "",
        f"  Report Generated: {now}", "",
        "-" * 60, "  PLAYER PROFILE", "-" * 60,
        f"  Name:      {name}",
        f"  Position:  {pos}",
        f"  PVM Score: {pvm:.4f}  ({pvm * 100:.1f} / 100)",
        f"  Tier:      {tier}", "",
        "-" * 60, "  NIL RECOMMENDATION", "-" * 60,
        f"  {nil_line}", f"  Range:     {nil_range}", "",
        f"  {nil_desc}", "",
        "-" * 60, "  INPUT STATISTICS", "-" * 60,
    ]
    for k, v in inputs.items():
        lines.append(f"  {str(k):<30} {v}")
    lines += ["", "-" * 60, "  NORMALIZED STATISTICS", "-" * 60]
    for k, v in norms.items():
        lines.append(f"  {k.replace('_', ' ').title():<30} {v:.4f}")
    lines += [
        "", "=" * 60,
        "  NIL Valuation Engine  |  Confidential",
        "=" * 60,
    ]
    return "\n".join(lines)