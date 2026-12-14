from datetime import datetime
from io import BytesIO
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PAGE_W, PAGE_H = letter

# Three-color palette: Warm Cream, Forest Emerald, Burnished Copper
CREAM = HexColor("#f7f4eb")
CREAM_ROW = HexColor("#efe9d8")
EMERALD = HexColor("#14452f")
COPPER = HexColor("#a65e2e")
INK = HexColor("#18221e")
MUTED = HexColor("#526059")
RULE = HexColor("#cfc5b0")

TIER_COLORS = {
    "Elite": COPPER,
    "High-Level Starter": EMERALD,
    "Starter": EMERALD,
    "Rotation": HexColor("#2b5b47"),
    "Contributor": MUTED,
}

LABEL_MAP = {
    "passing_yards": "Passing Yards",
    "passing_tds": "Passing TDs",
    "completion_pct": "Completion %",
    "int_pct": "Interception %",
    "rushing_yards": "Rushing Yards",
    "rushing_tds": "Rushing TDs",
    "total_tds": "Total TDs",
    "ypc": "Yards Per Carry",
    "receiving_yards": "Receiving Yards",
    "receiving_tds": "Receiving TDs",
    "receptions": "Receptions",
    "ypr": "Yards Per Reception",
}


def _styles() -> dict[str, ParagraphStyle]:
    return {
        "eyebrow": ParagraphStyle(
            "eyebrow",
            fontName="Helvetica-Bold",
            fontSize=7.5,
            textColor=COPPER,
            leading=10,
        ),
        "sec_head": ParagraphStyle(
            "sec_head",
            fontName="Helvetica-Bold",
            fontSize=8.5,
            textColor=EMERALD,
            leading=11,
        ),
        "name": ParagraphStyle(
            "name",
            fontName="Helvetica-Bold",
            fontSize=20,
            textColor=INK,
            leading=24,
        ),
        "meta": ParagraphStyle(
            "meta",
            fontName="Helvetica-Bold",
            fontSize=9,
            textColor=MUTED,
            leading=12,
        ),
        "stat_hero": ParagraphStyle(
            "stat_hero",
            fontName="Helvetica-Bold",
            fontSize=18,
            textColor=EMERALD,
            leading=22,
        ),
        "nil_hero": ParagraphStyle(
            "nil_hero",
            fontName="Helvetica-Bold",
            fontSize=18,
            textColor=COPPER,
            leading=22,
        ),
        "note": ParagraphStyle(
            "note",
            fontName="Helvetica",
            fontSize=8.5,
            textColor=INK,
            leading=12,
        ),
        "th": ParagraphStyle(
            "th",
            fontName="Helvetica-Bold",
            fontSize=7.5,
            textColor=white,
            leading=10,
        ),
        "td": ParagraphStyle(
            "td",
            fontName="Helvetica",
            fontSize=8.2,
            textColor=INK,
            leading=11,
        ),
        "td_num": ParagraphStyle(
            "td_num",
            fontName="Helvetica-Bold",
            fontSize=8.2,
            textColor=EMERALD,
            leading=11,
        ),
    }


def _scouting_gauge(pvm: float, width: float, height: float = 34.0) -> Drawing:
    val = max(0.0, min(1.0, float(pvm or 0.0)))
    d = Drawing(width, height)

    pad = 4.0
    track_w = width - 2 * pad
    track_y = 14.0
    track_h = 7.0

    # Base track
    d.add(Rect(pad, track_y, track_w, track_h, rx=3, ry=3, fillColor=CREAM_ROW, strokeColor=RULE, strokeWidth=0.6))

    # Emerald progress fill
    fill_w = max(3.0, track_w * val)
    d.add(Rect(pad, track_y, fill_w, track_h, rx=3, ry=3, fillColor=EMERALD, strokeColor=None))

    # Copper marker bar on score (no overlapping floating text)
    marker_x = pad + track_w * val
    d.add(Line(marker_x, track_y - 3.0, marker_x, track_y + track_h + 3.0, strokeColor=COPPER, strokeWidth=2.0))

    # Clean scale endpoints & midpoint
    for frac, txt, anchor in [
        (0.0, "0.00", "start"),
        (0.5, "0.50", "middle"),
        (1.0, "1.00", "end"),
    ]:
        tx = pad + track_w * frac
        d.add(String(tx, 2.5, txt, fontName="Helvetica", fontSize=6.8, fillColor=MUTED, textAnchor=anchor))

    return d


def generate_pdf_report(result: dict) -> bytes:
    buffer = BytesIO()
    name = result.get("player_name", "Unknown Player")
    position = result.get("position", "QB")
    pvm = float(result.get("pvm_score", 0.0) or 0.0)
    tier = result.get("tier", "Contributor")
    nil_rec = result.get("nil_rec", {}) or {}
    inputs = result.get("inputs", {}) or {}
    norms = result.get("normalized", {}) or {}
    tier_color = TIER_COLORS.get(tier, EMERALD)
    now = datetime.now().strftime("%B %d, %Y")

    eligible = bool(nil_rec.get("eligible", False))
    estimated = nil_rec.get("estimated", 0) if eligible else None
    nil_range = nil_rec.get("range_display", "—") if eligible else "N/A"
    nil_desc = nil_rec.get("description", "")

    S = _styles()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.60 * inch,
        rightMargin=0.60 * inch,
        topMargin=0.88 * inch,
        bottomMargin=0.50 * inch,
        title="NIL Scouting Sheet",
        author="NIL Valuation Engine",
    )
    content_w = PAGE_W - 1.20 * inch

    def on_page(canvas, _doc):
        canvas.saveState()
        canvas.setFillColor(CREAM)
        canvas.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

        # Top scouting banner
        hdr_h = 0.68 * inch
        canvas.setFillColor(EMERALD)
        canvas.rect(0, PAGE_H - hdr_h, PAGE_W, hdr_h, fill=1, stroke=0)
        canvas.setFillColor(COPPER)
        canvas.rect(0, PAGE_H - hdr_h - 2.5, PAGE_W, 2.5, fill=1, stroke=0)

        canvas.setFont("Helvetica-Bold", 11)
        canvas.setFillColor(white)
        canvas.drawString(0.60 * inch, PAGE_H - 0.29 * inch, "SCOUTING & NIL EVALUATION SHEET")

        canvas.setFont("Helvetica", 7.8)
        canvas.setFillColor(HexColor("#d6e4dc"))
        canvas.drawString(0.60 * inch, PAGE_H - 0.45 * inch, f"{position} Evaluation  ·  {now}")

        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(COPPER)
        canvas.drawRightString(PAGE_W - 0.60 * inch, PAGE_H - 0.36 * inch, f"TIER: {tier.upper()}")

        canvas.restoreState()

    story = []

    # ── Player Header Line ────────────────────
    story.append(Paragraph(name, S["name"]))
    elig_txt = "Eligible" if eligible else "Not Eligible"
    story.append(
        Paragraph(
            f"Position: <b>{position}</b>  |  Tier: <font color=\"{tier_color.hexval()}\"><b>{tier}</b></font>  |  Status: <b>{elig_txt}</b>",
            S["meta"],
        )
    )
    story.append(Spacer(1, 0.12 * inch))
    story.append(HRFlowable(width=content_w, thickness=0.8, color=RULE, spaceAfter=10))

    # ── Two-Column Scouting Readout ───────────
    est_display = f"${estimated:,.0f}" if eligible and estimated is not None else "No Allocation"
    col_l_w = content_w * 0.48
    col_r_w = content_w * 0.52

    left_col = Table(
        [
            [Paragraph("PVM RATING (0.000 – 1.000)", S["eyebrow"])],
            [Paragraph(f"{pvm:.3f}", S["stat_hero"])],
            [_scouting_gauge(pvm, width=col_l_w - 12, height=32.0)],
        ],
        colWidths=[col_l_w],
        style=TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]),
    )

    right_col = Table(
        [
            [Paragraph("PROJECTED ANNUAL NIL SHARE", S["eyebrow"])],
            [Paragraph(est_display, S["nil_hero"])],
            [Paragraph(f"<b>Peer Range:</b> {nil_range}", S["note"])],
        ],
        colWidths=[col_r_w],
        style=TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]),
    )

    two_col = Table(
        [[left_col, right_col]],
        colWidths=[col_l_w, col_r_w],
        style=TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEAFTER", (0, 0), (0, -1), 0.7, RULE),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]),
    )
    story.append(two_col)
    story.append(Spacer(1, 0.12 * inch))
    story.append(HRFlowable(width=content_w, thickness=0.8, color=RULE, spaceAfter=10))

    # ── Scouting Note (Plain-Language Meaning) ─
    story.append(Paragraph("SCOUTING & CAP CONTEXT", S["sec_head"]))
    story.append(Spacer(1, 0.04 * inch))

    note_parts = []
    if nil_desc:
        note_parts.append(nil_desc)
    note_parts.append(
        f"The <b>{nil_range}</b> band frames starter-tier compensation across {position} peers, "
        f"while <b>{est_display}</b> estimates annual value relative to a standard $16.2M revenue-sharing pool."
    )
    story.append(Paragraph(" ".join(note_parts), S["note"]))
    story.append(Spacer(1, 0.14 * inch))

    # ── Statistical Breakdown ───────────────
    story.append(Paragraph("PRODUCTION & NORMALIZED METRICS", S["sec_head"]))
    story.append(Spacer(1, 0.06 * inch))

    raw_vals = list(inputs.values())
    norm_items = list(norms.items())

    rows = [[
        Paragraph("METRIC", S["th"]),
        Paragraph("STAT", S["th"]),
        Paragraph("NORMALIZED", S["th"]),
    ]]

    for idx, (nk, nv) in enumerate(norm_items):
        raw = raw_vals[idx] if idx < len(raw_vals) else "—"
        label = LABEL_MAP.get(nk, nk.replace("_", " ").title())
        rows.append([
            Paragraph(label, S["td"]),
            Paragraph(str(raw), S["td"]),
            Paragraph(f"{float(nv):.3f}", S["td_num"]),
        ])

    tbl = Table(
        rows,
        colWidths=[content_w * 0.50, content_w * 0.25, content_w * 0.25],
        repeatRows=1,
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), EMERALD),
            ("TOPPADDING", (0, 0), (-1, 0), 6),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 1), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
            *[("BACKGROUND", (0, i), (-1, i), CREAM_ROW) for i in range(2, len(rows), 2)],
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
            ("BOX", (0, 0), (-1, -1), 0.7, EMERALD),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]),
    )
    story.append(tbl)

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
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