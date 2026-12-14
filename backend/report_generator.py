from datetime import datetime
from io import BytesIO
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PAGE_W, PAGE_H = letter

# Three-color palette: Warm Cream/Ivory, Forest Emerald, Burnished Copper
CREAM = HexColor("#f7f4eb")
CREAM_ALT = HexColor("#efe9d8")
EMERALD = HexColor("#14452f")
EMERALD_SOFT = HexColor("#e6efe9")
COPPER = HexColor("#a65e2e")
COPPER_SOFT = HexColor("#f5ebe3")
INK = HexColor("#18221e")
MUTED = HexColor("#4e5d56")
BORDER = HexColor("#d6ccb8")

TIER_COLORS = {
    "Elite": COPPER,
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
        "kicker": ParagraphStyle(
            "kicker",
            fontName="Helvetica-Bold",
            fontSize=7.5,
            textColor=COPPER,
            leading=10,
        ),
        "section": ParagraphStyle(
            "section",
            fontName="Helvetica-Bold",
            fontSize=8.5,
            textColor=EMERALD,
            leading=11,
        ),
        "player_name": ParagraphStyle(
            "player_name",
            fontName="Helvetica-Bold",
            fontSize=17,
            textColor=INK,
            leading=20,
        ),
        "sub_meta": ParagraphStyle(
            "sub_meta",
            fontName="Helvetica-Bold",
            fontSize=9,
            textColor=EMERALD,
            leading=12,
        ),
        "kpi_label": ParagraphStyle(
            "kpi_label",
            fontName="Helvetica-Bold",
            fontSize=7,
            textColor=MUTED,
            leading=9,
        ),
        "kpi_big": ParagraphStyle(
            "kpi_big",
            fontName="Helvetica-Bold",
            fontSize=15,
            textColor=EMERALD,
            leading=18,
        ),
        "kpi_copper": ParagraphStyle(
            "kpi_copper",
            fontName="Helvetica-Bold",
            fontSize=15,
            textColor=COPPER,
            leading=18,
        ),
        "kpi_sub": ParagraphStyle(
            "kpi_sub",
            fontName="Helvetica",
            fontSize=7.5,
            textColor=MUTED,
            leading=10,
        ),
        "body": ParagraphStyle(
            "body",
            fontName="Helvetica",
            fontSize=8.2,
            textColor=INK,
            leading=11.5,
        ),
        "body_bold": ParagraphStyle(
            "body_bold",
            fontName="Helvetica-Bold",
            fontSize=8.2,
            textColor=INK,
            leading=11.5,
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
            fontSize=8,
            textColor=INK,
            leading=10.5,
        ),
        "td_bold": ParagraphStyle(
            "td_bold",
            fontName="Helvetica-Bold",
            fontSize=8,
            textColor=EMERALD,
            leading=10.5,
        ),
        "footer": ParagraphStyle(
            "footer",
            fontName="Helvetica",
            fontSize=7,
            textColor=MUTED,
            leading=9.5,
        ),
    }


def _build_pvm_gauge(pvm: float, width: float, height: float = 42.0) -> Drawing:
    clamped = max(0.0, min(1.0, float(pvm or 0.0)))
    d = Drawing(width, height)

    pad_x = 6.0
    bar_w = width - 2 * pad_x
    bar_y = 18.0
    bar_h = 9.0

    # Background cream/sand track
    d.add(Rect(pad_x, bar_y, bar_w, bar_h, rx=4, ry=4, fillColor=CREAM_ALT, strokeColor=BORDER, strokeWidth=0.6))

    # Active emerald fill
    fill_w = max(4.0, bar_w * clamped)
    d.add(Rect(pad_x, bar_y, fill_w, bar_h, rx=4, ry=4, fillColor=EMERALD, strokeColor=None))

    # Scale ticks
    for frac, lbl in [(0.0, "0.00"), (0.5, "0.50"), (0.85, "0.85"), (1.0, "1.00")]:
        tx = pad_x + bar_w * frac
        d.add(Line(tx, bar_y - 2.5, tx, bar_y + bar_h + 2.5, strokeColor=COPPER if frac == 0.85 else BORDER, strokeWidth=0.7))
        d.add(String(tx, 5.0, lbl, fontName="Helvetica", fontSize=6.5, fillColor=MUTED, textAnchor="middle"))

    # Copper marker pin on current PVM
    mx = pad_x + bar_w * clamped
    d.add(Polygon(
        [mx - 4.0, bar_y + bar_h + 6.5, mx + 4.0, bar_y + bar_h + 6.5, mx, bar_y + bar_h + 1.0],
        fillColor=COPPER,
        strokeColor=None,
    ))
    d.add(String(mx, bar_y + bar_h + 8.0, f"{clamped:.3f}", fontName="Helvetica-Bold", fontSize=7.0, fillColor=COPPER, textAnchor="middle"))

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
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.92 * inch,
        bottomMargin=0.45 * inch,
        title="NIL Valuation Report",
        author="NIL Valuation Engine",
    )
    content_w = PAGE_W - 1.10 * inch

    def draw_canvas(canvas, _doc):
        canvas.saveState()
        # Full warm cream page background
        canvas.setFillColor(CREAM)
        canvas.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

        # Forest emerald masthead with copper accent stripe
        hdr_h = 0.72 * inch
        canvas.setFillColor(EMERALD)
        canvas.rect(0, PAGE_H - hdr_h, PAGE_W, hdr_h, fill=1, stroke=0)
        canvas.setFillColor(COPPER)
        canvas.rect(0, PAGE_H - hdr_h - 3, PAGE_W, 3, fill=1, stroke=0)

        canvas.setFont("Helvetica-Bold", 11.5)
        canvas.setFillColor(white)
        canvas.drawString(0.55 * inch, PAGE_H - 0.30 * inch, "NIL VALUATION ENGINE")

        canvas.setFont("Helvetica", 7.8)
        canvas.setFillColor(HexColor("#d8e6df"))
        canvas.drawString(0.55 * inch, PAGE_H - 0.46 * inch, "Performance-Based Athlete Valuation")

        canvas.setFont("Helvetica", 7.8)
        canvas.setFillColor(HexColor("#e7d3c2"))
        canvas.drawRightString(PAGE_W - 0.55 * inch, PAGE_H - 0.30 * inch, now)

        canvas.setFont("Helvetica-Bold", 8.0)
        canvas.setFillColor(COPPER)
        canvas.drawRightString(PAGE_W - 0.55 * inch, PAGE_H - 0.46 * inch, f"{position} VALUATION REPORT")

        canvas.restoreState()

    story = []

    # ── Player Header + PVM Gauge Row ─────────
    left_info = Table(
        [
            [Paragraph("PLAYER SUMMARY", S["kicker"])],
            [Paragraph(name, S["player_name"])],
            [Paragraph(f"{position}  ·  <font color=\"{tier_color.hexval()}\">{tier}</font>  ·  {"Eligible" if eligible else "Not Eligible"}", S["sub_meta"])],
        ],
        colWidths=[content_w * 0.54],
        style=TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]),
    )

    gauge_box = Table(
        [
            [Paragraph("PVM PERFORMANCE GAUGE", S["kicker"])],
            [_build_pvm_gauge(pvm, width=content_w * 0.43, height=38.0)],
        ],
        colWidths=[content_w * 0.46],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), CREAM_ALT),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]),
    )

    top_row = Table(
        [[left_info, gauge_box]],
        colWidths=[content_w * 0.54, content_w * 0.46],
        style=TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]),
    )
    story.append(top_row)
    story.append(Spacer(1, 0.10 * inch))

    # ── Key Metric Cards ──────────────────────
    est_str = f"${estimated:,.0f}" if eligible and estimated is not None else "No Allocation"
    card_w = (content_w - 0.16 * inch) / 3.0

    cards = Table(
        [[
            Table(
                [
                    [Paragraph("PVM COMPOSITE SCORE", S["kpi_label"])],
                    [Paragraph(f"{pvm:.3f}", S["kpi_big"])],
                    [Paragraph("Scale: 0.000 to 1.000", S["kpi_sub"])],
                ],
                colWidths=[card_w],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), EMERALD_SOFT),
                    ("LINEABOVE", (0, 0), (-1, 0), 2.2, EMERALD),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]),
            ),
            Table(
                [
                    [Paragraph("ESTIMATED ANNUAL NIL", S["kpi_label"])],
                    [Paragraph(est_str, S["kpi_copper"])],
                    [Paragraph(f"Range: {nil_range}", S["kpi_sub"])],
                ],
                colWidths=[card_w],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), COPPER_SOFT),
                    ("LINEABOVE", (0, 0), (-1, 0), 2.2, COPPER),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]),
            ),
            Table(
                [
                    [Paragraph("TIER & STATUS", S["kpi_label"])],
                    [Paragraph(tier, S["kpi_big"])],
                    [Paragraph("Eligible for NIL share" if eligible else "Ineligible for NIL share", S["kpi_sub"])],
                ],
                colWidths=[card_w],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), CREAM_ALT),
                    ("LINEABOVE", (0, 0), (-1, 0), 2.2, EMERALD),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]),
            ),
        ]],
        colWidths=[card_w, card_w, card_w],
        style=TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]),
    )
    story.append(cards)
    story.append(Spacer(1, 0.11 * inch))

    # ── Valuation Range & Budget Context ──────
    story.append(Paragraph("VALUATION RANGE & BUDGET CONTEXT", S["section"]))
    story.append(HRFlowable(width=content_w, thickness=0.6, color=COPPER, spaceAfter=5))

    explanation_lines = []
    if nil_desc:
        explanation_lines.append(nil_desc)
    explanation_lines.append(
        f"<b>What this means:</b> A PVM score of <b>{pvm:.3f}</b> places this {position} in the <b>{tier}</b> tier. "
        f"The <b>Valuation Range ({nil_range})</b> shows where starter-level production typically lands against positional peers, "
        f"while the <b>Estimated Annual Value ({est_str})</b> reflects projected share of a typical $16.2M school revenue-sharing cap—not a guaranteed contract offer."
    )

    context_box = Table(
        [[Paragraph("<br/>".join(explanation_lines), S["body"])]],
        colWidths=[content_w],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), CREAM_ALT),
            ("LINEBEFORE", (0, 0), (0, -1), 2.5, COPPER),
            ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]),
    )
    story.append(context_box)
    story.append(Spacer(1, 0.11 * inch))

    # ── Statistical Breakdown Table ───────────
    story.append(Paragraph("STATISTICAL BREAKDOWN", S["section"]))
    story.append(HRFlowable(width=content_w, thickness=0.6, color=EMERALD, spaceAfter=5))

    raw_vals = list(inputs.values())
    norm_items = list(norms.items())

    stat_rows = [[
        Paragraph("METRIC", S["th"]),
        Paragraph("VALUE", S["th"]),
        Paragraph("NORMALIZED", S["th"]),
    ]]

    for idx, (nk, nv) in enumerate(norm_items):
        raw = raw_vals[idx] if idx < len(raw_vals) else "—"
        lbl = LABEL_MAP.get(nk, nk.replace("_", " ").title())
        stat_rows.append([
            Paragraph(lbl, S["td"]),
            Paragraph(str(raw), S["td"]),
            Paragraph(f"{float(nv):.3f}", S["td_bold"]),
        ])

    stat_table = Table(
        stat_rows,
        colWidths=[content_w * 0.48, content_w * 0.26, content_w * 0.26],
        repeatRows=1,
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), EMERALD),
            ("TOPPADDING", (0, 0), (-1, 0), 5),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("TOPPADDING", (0, 1), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
            *[("BACKGROUND", (0, i), (-1, i), CREAM_ALT) for i in range(2, len(stat_rows), 2)],
            ("LINEBELOW", (0, 0), (-1, -1), 0.35, BORDER),
            ("LINEAFTER", (0, 0), (-1, -1), 0.35, BORDER),
            ("LINEBEFORE", (0, 0), (0, -1), 0.35, BORDER),
            ("BOX", (0, 0), (-1, -1), 0.6, EMERALD),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]),
    )
    story.append(stat_table)

    doc.build(story, onFirstPage=draw_canvas, onLaterPages=draw_canvas)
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