"""PDF export for stored candidate analysis reports."""

import html
import math
import os
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOGO_PATH = PROJECT_ROOT / "assets" / "logo" / "scamlens_logo.png"

JOB_FIELD_LABELS = {
    "industry": "Industry",
    "job_location": "Location",
    "work_arrangement": "Work arrangement",
    "employment_type": "Employment type",
    "experience_level": "Experience level",
    "responsibilities": "Responsibilities",
    "job_requirements": "Requirements",
    "required_skills": "Required skills",
    "company_profile": "Company profile",
    "company_website": "Company website",
    "recruiter_email": "Recruiter email",
    "company_size": "Company size",
    "minimum_salary": "Minimum salary",
    "maximum_salary": "Maximum salary",
    "salary_currency": "Salary currency",
    "salary_period": "Salary period",
    "job_benefits": "Benefits",
}
USER_REVIEW_FLAGS = {
    "flag_payment": "Payment requested",
    "flag_training": "Training fee",
    "flag_equipment": "Equipment fee",
    "flag_no_interview": "No interview process",
    "flag_salary": "Unrealistic salary",
    "flag_urgent": "Urgent hiring pressure",
    "flag_too_good": "Too-good-to-be-true offer",
    "flag_missing_company": "Missing company information",
    "flag_suspicious_contact": "Suspicious communication method",
    "flag_other": "Other red flags",
}
SAFETY_RECOMMENDATIONS = (
    "Verify the employer through its official website or a trusted contact.",
    "Never pay application, registration, training, equipment, or security fees.",
    "Do not share passwords, OTPs, bank details, or identity documents prematurely.",
    "Treat model output and rule-based indicators as review signals, not proof.",
)


def _unicode_font_name():
    registered = set(pdfmetrics.getRegisteredFontNames())
    if "ScamLensUnicode" in registered:
        return "ScamLensUnicode"

    windows = Path(os.environ.get("WINDIR", "C:\\Windows")) / "Fonts"
    candidates = (
        (windows / "Nirmala.ttc", 0),
        (Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"), None),
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), None),
        (Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"), None),
        (Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"), None),
    )
    for path, subfont_index in candidates:
        if not path.is_file():
            continue
        try:
            if subfont_index is None:
                font = TTFont("ScamLensUnicode", str(path))
            else:
                font = TTFont("ScamLensUnicode", str(path), subfontIndex=subfont_index)
            pdfmetrics.registerFont(font)
            return "ScamLensUnicode"
        except (OSError, ValueError):
            continue
    return "Helvetica"


def _plain_text(value):
    text = str(value)
    text = "".join(character for character in text if ord(character) >= 32 or character in "\t\n\r")
    return html.escape(text, quote=False).replace("\r\n", "\n").replace("\n", "<br/>")


def _value_text(value):
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item) for item in value)
    return str(value)


def _add_section(story, title, styles):
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph(html.escape(title), styles["section"]))
    story.append(Spacer(1, 2 * mm))


def _page_footer(canvas, document):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#D7DCE5"))
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 14 * mm, A4[0] - 18 * mm, 14 * mm)
    canvas.setFillColor(colors.HexColor("#596579"))
    canvas.setFont("Helvetica", 8)
    canvas.drawString(18 * mm, 9 * mm, "ScamLens_AI · Historical analysis report")
    canvas.drawRightString(A4[0] - 18 * mm, 9 * mm, f"Page {document.page}")
    canvas.restoreState()


def build_analysis_pdf(report):
    """Build a multipage PDF using only the supplied stored report fields."""
    if not isinstance(report, dict):
        raise ValueError("A stored analysis report is required.")
    try:
        probability = float(report["probability"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("The stored report has no valid fraud probability.") from error
    if not math.isfinite(probability) or not 0 <= probability <= 1:
        raise ValueError("The stored report has no valid fraud probability.")

    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=17 * mm,
        bottomMargin=20 * mm,
        title=f"ScamLens_AI analysis report #{report.get('id', '')}",
        author="ScamLens_AI",
    )
    font_name = _unicode_font_name()
    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle(
            "ReportTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=23,
            textColor=colors.HexColor("#20283A"),
            alignment=TA_CENTER,
            spaceAfter=5 * mm,
        ),
        "subtitle": ParagraphStyle(
            "ReportSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#596579"),
            alignment=TA_CENTER,
            spaceAfter=4 * mm,
        ),
        "section": ParagraphStyle(
            "ReportSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#26344B"),
            spaceBefore=1 * mm,
            spaceAfter=1 * mm,
        ),
        "body": ParagraphStyle(
            "ReportBody",
            parent=base["BodyText"],
            fontName=font_name,
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#293244"),
            wordWrap="CJK",
            splitLongWords=True,
        ),
        "label": ParagraphStyle(
            "ReportLabel",
            parent=base["BodyText"],
            fontName=font_name,
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#596579"),
        ),
        "value": ParagraphStyle(
            "ReportValue",
            parent=base["BodyText"],
            fontName=font_name,
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#20283A"),
            wordWrap="CJK",
            splitLongWords=True,
        ),
    }

    story = []
    if LOGO_PATH.is_file():
        logo = Image(str(LOGO_PATH), width=48 * mm, height=13 * mm, kind="proportional")
        logo.hAlign = "CENTER"
        story.extend((logo, Spacer(1, 3 * mm)))
    story.append(Paragraph("Historical Job Analysis Report", styles["title"]))
    story.append(Paragraph("Generated from the saved analysis record; no new prediction was run.", styles["subtitle"]))

    metadata_rows = [
        [Paragraph("Job title", styles["label"]), Paragraph(_plain_text(report.get("title", "Unavailable")), styles["value"])],
        [Paragraph("Company", styles["label"]), Paragraph(_plain_text(report.get("company", "Unavailable")), styles["value"])],
        [Paragraph("Prediction", styles["label"]), Paragraph(_plain_text(report.get("prediction", "Unavailable")), styles["value"])],
        [Paragraph("Fraud probability", styles["label"]), Paragraph(f"{probability:.1%}", styles["value"])],
        [Paragraph("Analysis date", styles["label"]), Paragraph(_plain_text(report.get("timestamp", "Unavailable")), styles["value"])],
        [Paragraph("Detection mode", styles["label"]), Paragraph(_plain_text(report.get("mode", "Unavailable")), styles["value"])],
    ]
    threshold = report.get("threshold")
    if threshold is not None:
        metadata_rows.append(
            [Paragraph("Classification threshold", styles["label"]), Paragraph(_plain_text(threshold), styles["value"])]
        )
    metadata = Table(metadata_rows, colWidths=(43 * mm, 131 * mm), hAlign="LEFT")
    metadata.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F3F5F9")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D7DCE5")),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D7DCE5")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(metadata)

    inputs = report.get("inputs") if isinstance(report.get("inputs"), dict) else {}
    _add_section(story, "Job information", styles)
    description = inputs.get("job_description")
    if description:
        story.append(Paragraph("Job description", styles["section"]))
        story.append(Paragraph(_plain_text(description), styles["body"]))
        story.append(Spacer(1, 3 * mm))

    job_rows = []
    salary_values_present = bool(inputs.get("minimum_salary") or inputs.get("maximum_salary"))
    for key, label in JOB_FIELD_LABELS.items():
        if key in {"salary_currency", "salary_period"} and not salary_values_present:
            continue
        value = inputs.get(key)
        if value is None or value == "" or value is False or value == 0:
            continue
        job_rows.append(
            [Paragraph(html.escape(label), styles["label"]), Paragraph(_plain_text(_value_text(value)), styles["value"])]
        )
    if job_rows:
        details_table = Table(job_rows, colWidths=(43 * mm, 131 * mm), hAlign="LEFT")
        details_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.white),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D7DCE5")),
            ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D7DCE5")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(details_table)

    marked_flags = [
        label for key, label in USER_REVIEW_FLAGS.items()
        if inputs.get(key) is True
    ]
    if marked_flags:
        _add_section(story, "User-marked review observations", styles)
        for label in marked_flags:
            story.append(Paragraph(f"• {_plain_text(label)}", styles["body"]))

    indicators = report.get("indicators")
    if isinstance(indicators, list) and indicators:
        _add_section(story, "Stored warning indicators", styles)
        for indicator in indicators:
            story.append(Paragraph(f"• {_plain_text(indicator)}", styles["body"]))

    _add_section(story, "Safety recommendations", styles)
    for recommendation in SAFETY_RECOMMENDATIONS:
        story.append(Paragraph(f"• {_plain_text(recommendation)}", styles["body"]))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "Model predictions are estimates, not proof of fraud or legitimacy. Verify employers independently.",
        styles["subtitle"],
    ))
    document.build(story, onFirstPage=_page_footer, onLaterPages=_page_footer)
    return output.getvalue()
