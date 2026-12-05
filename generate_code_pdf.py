"""
generate_code_pdf.py
====================
Generates a professional PDF containing all source code files
of the Vehicle Service Reminder System (AutoKeep).
"""

import os
import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Preformatted,
    Table, TableStyle, HRFlowable, PageBreak, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ─── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
OUTPUT_PDF = os.path.join(BASE_DIR, "AutoKeep_Source_Code.pdf")

FILES = [
    ("app.py",           "Python",      "Flask Backend + SQLite + REST APIs + PDF/SMS"),
    ("index.html",       "HTML",        "Frontend Page Structure, Forms & Tabs"),
    ("styles.css",       "CSS",         "Glassmorphism Design, 3D Effects & Animations"),
    ("app.js",           "JavaScript",  "Three.js 3D Car Model + API Calls + UI Logic"),
    ("requirements.txt", "Text",        "Python Package Dependencies"),
]

# ─── Colors ───────────────────────────────────────────────────────────────────
C_DARK_BG    = colors.HexColor("#0D1117")
C_BLUE       = colors.HexColor("#3A86FF")
C_LIGHT_BLUE = colors.HexColor("#EBF4FF")
C_GREEN      = colors.HexColor("#06D6A0")
C_ORANGE     = colors.HexColor("#FFB703")
C_RED        = colors.HexColor("#EF476F")
C_GRAY_TEXT  = colors.HexColor("#6B7280")
C_BORDER     = colors.HexColor("#E2E8F0")
C_CODE_BG    = colors.HexColor("#F8FAFC")
C_CODE_NUM   = colors.HexColor("#94A3B8")
C_WHITE      = colors.white
C_HEADING    = colors.HexColor("#1E293B")
C_SUBHEADING = colors.HexColor("#334155")

LANG_COLORS = {
    "Python":     colors.HexColor("#3572A5"),
    "HTML":       colors.HexColor("#E34F26"),
    "CSS":        colors.HexColor("#563D7C"),
    "JavaScript": colors.HexColor("#F7DF1E"),
    "Text":       colors.HexColor("#6B7280"),
}

LANG_BG = {
    "Python":     colors.HexColor("#EBF4FF"),
    "HTML":       colors.HexColor("#FFF0EB"),
    "CSS":        colors.HexColor("#F3EBFF"),
    "JavaScript": colors.HexColor("#FFFBEB"),
    "Text":       colors.HexColor("#F3F4F6"),
}

# ─── Page template with header/footer ─────────────────────────────────────────
def on_page(canvas, doc):
    canvas.saveState()
    W, H = A4

    # Top header bar
    canvas.setFillColor(C_DARK_BG)
    canvas.rect(0, H - 38, W, 38, fill=1, stroke=0)

    canvas.setFillColor(C_BLUE)
    canvas.rect(0, H - 38, 6, 38, fill=1, stroke=0)

    canvas.setFillColor(C_WHITE)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(20, H - 24, "AutoKeep")
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.HexColor("#9CA3AF"))
    canvas.drawString(78, H - 24, "Vehicle Service Reminder System — Source Code Reference")

    # Page number (top right)
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.HexColor("#9CA3AF"))
    canvas.drawRightString(W - 20, H - 24, f"Page {doc.page}")

    # Bottom footer bar
    canvas.setFillColor(colors.HexColor("#F1F5F9"))
    canvas.rect(0, 0, W, 30, fill=1, stroke=0)
    canvas.setStrokeColor(C_BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(0, 30, W, 30)

    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(C_GRAY_TEXT)
    canvas.drawString(20, 10, f"Generated: {datetime.date.today().strftime('%B %d, %Y')}")
    canvas.drawCentredString(W / 2, 10, "AutoKeep — Vehicle Service Reminder System")
    canvas.drawRightString(W - 20, 10, "Confidential Source Code")

    canvas.restoreState()


# ─── Style helpers ─────────────────────────────────────────────────────────────
def make_styles():
    base = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle", parent=base["Normal"],
        fontSize=32, fontName="Helvetica-Bold",
        textColor=C_HEADING, leading=40,
        alignment=TA_CENTER, spaceAfter=8
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle", parent=base["Normal"],
        fontSize=14, fontName="Helvetica",
        textColor=C_GRAY_TEXT, leading=20,
        alignment=TA_CENTER, spaceAfter=4
    )
    section_style = ParagraphStyle(
        "SectionHeader", parent=base["Normal"],
        fontSize=16, fontName="Helvetica-Bold",
        textColor=C_HEADING, leading=22,
        spaceBefore=12, spaceAfter=6
    )
    file_title_style = ParagraphStyle(
        "FileTitle", parent=base["Normal"],
        fontSize=13, fontName="Helvetica-Bold",
        textColor=C_WHITE, leading=18,
    )
    file_desc_style = ParagraphStyle(
        "FileDesc", parent=base["Normal"],
        fontSize=9, fontName="Helvetica",
        textColor=colors.HexColor("#CBD5E0"), leading=13,
    )
    code_style = ParagraphStyle(
        "CodeStyle", parent=base["Normal"],
        fontSize=7.5, fontName="Courier",
        textColor=C_HEADING, leading=11,
        leftIndent=0, spaceAfter=0, spaceBefore=0,
    )
    note_style = ParagraphStyle(
        "NoteStyle", parent=base["Normal"],
        fontSize=9, fontName="Helvetica-Italic",
        textColor=C_GRAY_TEXT, leading=13,
        alignment=TA_CENTER
    )
    toc_title_style = ParagraphStyle(
        "TocTitle", parent=base["Normal"],
        fontSize=11, fontName="Helvetica-Bold",
        textColor=C_HEADING, leading=16,
    )
    toc_item_style = ParagraphStyle(
        "TocItem", parent=base["Normal"],
        fontSize=10, fontName="Helvetica",
        textColor=C_SUBHEADING, leading=16,
        leftIndent=15
    )
    return {
        "title": title_style,
        "subtitle": subtitle_style,
        "section": section_style,
        "file_title": file_title_style,
        "file_desc": file_desc_style,
        "code": code_style,
        "note": note_style,
        "toc_title": toc_title_style,
        "toc_item": toc_item_style,
    }


# ─── Cover Page ────────────────────────────────────────────────────────────────
def build_cover(story, styles):
    story.append(Spacer(1, 1.2 * inch))

    # Main title block
    cover_data = [[
        Paragraph("🚗  AutoKeep", styles["title"]),
    ]]
    cover_table = Table(cover_data, colWidths=[6.5 * inch])
    cover_table.setStyle(TableStyle([
        ("ALIGN",       (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND",  (0, 0), (-1, -1), C_LIGHT_BLUE),
        ("ROUNDEDCORNERS", [12]),
        ("TOPPADDING",  (0, 0), (-1, -1), 20),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 20),
    ]))
    story.append(cover_table)
    story.append(Spacer(1, 0.25 * inch))

    story.append(Paragraph("Vehicle Service Reminder System", styles["subtitle"]))
    story.append(Paragraph("Complete Source Code Reference", styles["subtitle"]))
    story.append(Spacer(1, 0.5 * inch))

    # Stats row
    stats = [
        ["5", "3", "2", "7"],
        ["Source Files", "Languages", "Libraries", "REST APIs"],
    ]
    stats_table = Table(stats, colWidths=[1.5 * inch] * 4)
    stats_table.setStyle(TableStyle([
        ("ALIGN",       (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, 0), 28),
        ("TEXTCOLOR",   (0, 0), (-1, 0), C_BLUE),
        ("FONTNAME",    (0, 1), (-1, 1), "Helvetica"),
        ("FONTSIZE",    (0, 1), (-1, 1), 10),
        ("TEXTCOLOR",   (0, 1), (-1, 1), C_GRAY_TEXT),
        ("TOPPADDING",  (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW",   (0, 0), (-1, 0), 0.5, C_BORDER),
    ]))
    story.append(stats_table)
    story.append(Spacer(1, 0.5 * inch))

    # Tech stack badges
    tech_items = [
        ("Python 3", C_BLUE, C_LIGHT_BLUE),
        ("Flask", colors.HexColor("#3572A5"), colors.HexColor("#EBF4FF")),
        ("SQLite", colors.HexColor("#106B9C"), colors.HexColor("#E0F2FE")),
        ("HTML5", colors.HexColor("#E34F26"), colors.HexColor("#FFF0EB")),
        ("CSS3", colors.HexColor("#563D7C"), colors.HexColor("#F3EBFF")),
        ("JavaScript", colors.HexColor("#B45309"), colors.HexColor("#FFFBEB")),
        ("Three.js", colors.HexColor("#2D5E2D"), colors.HexColor("#F0FDF4")),
        ("ReportLab", colors.HexColor("#7C3AED"), colors.HexColor("#F5F3FF")),
    ]
    badge_data = [[Paragraph(t[0], ParagraphStyle("badge", fontName="Helvetica-Bold", fontSize=9, textColor=t[1], alignment=TA_CENTER)) for t in tech_items]]
    badge_table = Table(badge_data, colWidths=[0.85 * inch] * 8)
    badge_style = [("ALIGN", (0,0), (-1,-1), "CENTER"), ("VALIGN", (0,0), (-1,-1), "MIDDLE")]
    for i, t in enumerate(tech_items):
        badge_style += [
            ("BACKGROUND", (i, 0), (i, 0), t[2]),
            ("ROUNDEDCORNERS", [6]),
            ("TOPPADDING", (i, 0), (i, 0), 5),
            ("BOTTOMPADDING", (i, 0), (i, 0), 5),
        ]
    badge_table.setStyle(TableStyle(badge_style))
    story.append(badge_table)
    story.append(Spacer(1, 0.8 * inch))

    # Generation info
    info_data = [
        ["Generated Date", datetime.date.today().strftime("%B %d, %Y")],
        ["Project Name",   "AutoKeep — Vehicle Service Reminder System"],
        ["Backend",        "Python Flask + SQLite3"],
        ["Frontend",       "HTML + CSS + JavaScript (Three.js)"],
        ["PDF Library",    "ReportLab"],
    ]
    info_table = Table(info_data, colWidths=[2 * inch, 4 * inch])
    info_table.setStyle(TableStyle([
        ("FONTNAME",    (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME",    (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE",    (0, 0), (-1, -1), 10),
        ("TEXTCOLOR",   (0, 0), (0, -1), C_HEADING),
        ("TEXTCOLOR",   (1, 0), (1, -1), C_SUBHEADING),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [C_WHITE, colors.HexColor("#F8FAFC")]),
        ("GRID",        (0, 0), (-1, -1), 0.5, C_BORDER),
        ("TOPPADDING",  (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(info_table)
    story.append(PageBreak())


# ─── Table of Contents ─────────────────────────────────────────────────────────
def build_toc(story, styles):
    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("Table of Contents", styles["section"]))
    story.append(HRFlowable(width="100%", thickness=1.5, color=C_BLUE, spaceAfter=15))

    toc_data = []
    for i, (fname, lang, desc) in enumerate(FILES, start=1):
        row = [
            Paragraph(f"{i}.", ParagraphStyle("TocNum", fontName="Helvetica-Bold", fontSize=11, textColor=C_BLUE)),
            Paragraph(fname, ParagraphStyle("TocFile", fontName="Courier-Bold", fontSize=10, textColor=C_HEADING)),
            Paragraph(lang, ParagraphStyle("TocLang", fontName="Helvetica", fontSize=9, textColor=LANG_COLORS.get(lang, C_GRAY_TEXT))),
            Paragraph(desc, ParagraphStyle("TocDesc", fontName="Helvetica", fontSize=9, textColor=C_GRAY_TEXT)),
        ]
        toc_data.append(row)

    toc_table = Table(toc_data, colWidths=[0.35*inch, 1.3*inch, 1.0*inch, 3.8*inch])
    toc_table.setStyle(TableStyle([
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [C_WHITE, colors.HexColor("#F8FAFC")]),
        ("TOPPADDING",  (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("GRID",        (0, 0), (-1, -1), 0.4, C_BORDER),
    ]))
    story.append(toc_table)
    story.append(Spacer(1, 0.3 * inch))

    # API reference summary
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("REST API Endpoints", styles["section"]))
    story.append(HRFlowable(width="100%", thickness=1.5, color=C_BLUE, spaceAfter=10))

    api_data = [
        ["Method", "Endpoint", "Description"],
        ["GET",    "/api/vehicles",                    "List all vehicles with computed status"],
        ["POST",   "/api/vehicles",                    "Register a new vehicle (duplicate-safe)"],
        ["POST",   "/api/service",                     "Log a completed service event"],
        ["GET",    "/api/vehicles/<num>/history",      "Get service history for one vehicle"],
        ["POST",   "/api/vehicles/<num>/sms",          "Send SMS reminder via Twilio"],
        ["POST",   "/api/vehicles/<num>/report",       "Generate PDF report for a vehicle"],
        ["GET",    "/reports/<filename>",              "Download a generated PDF report"],
    ]
    method_colors = {"GET": colors.HexColor("#DCFCE7"), "POST": colors.HexColor("#DBEAFE")}
    method_text   = {"GET": colors.HexColor("#166534"), "POST": colors.HexColor("#1D4ED8")}

    api_table = Table(api_data, colWidths=[0.7*inch, 2.7*inch, 3.1*inch])
    api_style = [
        ("BACKGROUND",  (0, 0), (-1, 0), C_DARK_BG),
        ("TEXTCOLOR",   (0, 0), (-1, 0), C_WHITE),
        ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, -1), 9),
        ("FONTNAME",    (0, 1), (-1, -1), "Helvetica"),
        ("FONTNAME",    (1, 1), (1, -1), "Courier"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C_WHITE, colors.HexColor("#F8FAFC")]),
        ("GRID",        (0, 0), (-1, -1), 0.4, C_BORDER),
        ("TOPPADDING",  (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("ALIGN",       (0, 0), (0, -1), "CENTER"),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
    ]
    for row_idx, row in enumerate(api_data[1:], start=1):
        method = row[0]
        bg  = method_colors.get(method, colors.HexColor("#F3F4F6"))
        txt = method_text.get(method, C_HEADING)
        api_style += [
            ("BACKGROUND", (0, row_idx), (0, row_idx), bg),
            ("TEXTCOLOR",  (0, row_idx), (0, row_idx), txt),
            ("FONTNAME",   (0, row_idx), (0, row_idx), "Helvetica-Bold"),
        ]
    api_table.setStyle(TableStyle(api_style))
    story.append(api_table)
    story.append(PageBreak())


# ─── Code Section ──────────────────────────────────────────────────────────────
def build_code_section(story, styles, file_num, fname, lang, desc):
    lang_color = LANG_COLORS.get(lang, C_GRAY_TEXT)
    lang_bg    = LANG_BG.get(lang, colors.HexColor("#F3F4F6"))

    # ── File header banner ──────────────────────────────────────────────────────
    header_data = [[
        Paragraph(f"#{file_num}", ParagraphStyle("FileNum", fontName="Helvetica-Bold", fontSize=14, textColor=colors.HexColor("#9CA3AF"))),
        Paragraph(fname, ParagraphStyle("FName", fontName="Courier-Bold", fontSize=14, textColor=C_WHITE)),
        Paragraph(lang, ParagraphStyle("FLang", fontName="Helvetica-Bold", fontSize=10, textColor=lang_color, alignment=TA_CENTER)),
    ]]
    header_table = Table(header_data, colWidths=[0.4*inch, 4.1*inch, 1.0*inch])
    header_table.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), C_DARK_BG),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("LEFTPADDING",   (0, 0), (-1, -1), 14),
        ("BACKGROUND",    (2, 0), (2, 0), lang_bg),
        ("ALIGN",         (2, 0), (2, 0), "CENTER"),
    ]))
    story.append(header_table)

    # Description strip
    desc_data = [[Paragraph(f"  ✦  {desc}", ParagraphStyle("FDesc", fontName="Helvetica-Italic", fontSize=9, textColor=C_GRAY_TEXT))]]
    desc_table = Table(desc_data, colWidths=[5.5 * inch])
    desc_table.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING",   (0, 0), (-1, -1), 12),
        ("LINEBELOW",     (0, 0), (-1, -1), 1, C_BORDER),
    ]))
    story.append(desc_table)
    story.append(Spacer(1, 0.1 * inch))

    # ── Read source file ────────────────────────────────────────────────────────
    filepath = os.path.join(BASE_DIR, fname)
    if not os.path.isfile(filepath):
        story.append(Paragraph(f"⚠ File not found: {fname}", styles["note"]))
        story.append(PageBreak())
        return

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        source_lines = f.readlines()

    total_lines = len(source_lines)
    story.append(Paragraph(
        f"Lines of code: {total_lines}  |  File size: {os.path.getsize(filepath):,} bytes",
        ParagraphStyle("Meta", fontName="Helvetica", fontSize=8, textColor=C_GRAY_TEXT, spaceAfter=6)
    ))

    # ── Render code in chunks (each chunk = one table row) ─────────────────────
    CHUNK = 60   # lines per block
    for chunk_start in range(0, total_lines, CHUNK):
        chunk_lines = source_lines[chunk_start: chunk_start + CHUNK]

        # Build text: line numbers + code
        code_rows = []
        for rel_idx, line in enumerate(chunk_lines):
            line_num = chunk_start + rel_idx + 1
            # Escape special ReportLab chars
            code_text = (line.rstrip("\n")
                         .replace("&", "&amp;")
                         .replace("<", "&lt;")
                         .replace(">", "&gt;"))
            # Truncate very long lines
            if len(code_text) > 120:
                code_text = code_text[:117] + "..."

            num_para  = Paragraph(
                f"{line_num}",
                ParagraphStyle("LN", fontName="Courier", fontSize=7, textColor=C_CODE_NUM, alignment=TA_LEFT)
            )
            code_para = Paragraph(
                f"<font name='Courier'>{code_text}</font>",
                ParagraphStyle("CL", fontName="Courier", fontSize=7.5, textColor=C_HEADING, leading=11)
            )
            code_rows.append([num_para, code_para])

        code_table = Table(code_rows, colWidths=[0.38 * inch, 5.12 * inch])
        code_table.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), C_CODE_BG),
            ("BACKGROUND",    (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
            ("VALIGN",        (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING",    (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("LEFTPADDING",   (0, 0), (0, -1), 6),
            ("LEFTPADDING",   (1, 0), (1, -1), 8),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 4),
            ("LINEAFTER",     (0, 0), (0, -1), 0.5, C_BORDER),
            ("LINEBEFORE",    (0, 0), (0, -1), 2, lang_color),
        ]))
        story.append(code_table)

    story.append(Spacer(1, 0.15 * inch))

    # End-of-file marker
    eof_data = [[Paragraph(f"─── End of {fname}  ({total_lines} lines) ───", ParagraphStyle("EOF", fontName="Helvetica-Italic", fontSize=8, textColor=C_GRAY_TEXT, alignment=TA_CENTER))]]
    eof_table = Table(eof_data, colWidths=[5.5 * inch])
    eof_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(eof_table)
    story.append(PageBreak())


# ─── Main builder ──────────────────────────────────────────────────────────────
def build_pdf():
    print(f"[PDF] Building: {OUTPUT_PDF}")

    doc = SimpleDocTemplate(
        OUTPUT_PDF,
        pagesize=A4,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.85 * inch,
        bottomMargin=0.7 * inch,
    )

    styles = make_styles()
    story  = []

    # 1. Cover page
    build_cover(story, styles)

    # 2. Table of contents + API reference
    build_toc(story, styles)

    # 3. One section per source file
    for i, (fname, lang, desc) in enumerate(FILES, start=1):
        build_code_section(story, styles, i, fname, lang, desc)

    # Build PDF
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"[PDF] Done! Saved to: {OUTPUT_PDF}")
    print(f"[PDF] File size: {os.path.getsize(OUTPUT_PDF):,} bytes")


if __name__ == "__main__":
    build_pdf()
