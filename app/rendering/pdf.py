"""PDF export with ReportLab: one column, standard headings and selectable text."""

import io
from xml.sax.saxutils import escape

from pypdf import PdfReader
from reportlab.lib.colors import HexColor, black
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer

from app.rendering.document import shorten_once
from app.rendering.fonts import register_fonts
from app.schemas import CVDocument, CVEntry

# Two looks, one structure. Both are single column, so both are safe for ATS software.
TEMPLATES = {
    "classic": {"font": "serif", "color": black, "align": TA_CENTER, "rule": True},
    "modern": {"font": "sans", "color": HexColor("#1f4e79"), "align": 0, "rule": False},
}


def _styles(template: str) -> dict[str, ParagraphStyle]:
    """Build the text styles for one template."""
    look = TEMPLATES[template]
    regular, bold = register_fonts(look["font"])
    base = ParagraphStyle("base", fontName=regular, fontSize=10.5, leading=14)
    return {
        "name": ParagraphStyle("name", base, fontName=bold, fontSize=19, leading=24, textColor=look["color"], alignment=look["align"]),
        "contact": ParagraphStyle("contact", base, fontSize=9.5, alignment=look["align"], spaceAfter=4),
        "section": ParagraphStyle("section", base, fontName=bold, fontSize=12, leading=15, textColor=look["color"], spaceBefore=9, spaceAfter=3),
        "entry": ParagraphStyle("entry", base, fontName=bold, spaceBefore=4),
        "body": base,
        "bullet": ParagraphStyle("bullet", base, leftIndent=12, bulletIndent=2, spaceAfter=1),
    }


def _entry(entry: CVEntry, styles: dict) -> list:
    """Lay out one job, degree or certificate."""
    # Title, employer and dates sit in one line of plain text, with no table, so ATS software reads them in order.
    second = " | ".join(escape(t) for t in (entry.subheading, entry.dates) if t)
    head = [Paragraph(escape(entry.heading), styles["entry"])]
    if second:
        head.append(Paragraph(second, styles["body"]))
    points = [Paragraph(escape(b.text), styles["bullet"], bulletText="•") for b in entry.bullets]
    return [KeepTogether(head + points[:1]), *points[1:]]  # a job heading never sits alone at a page end


def render_pdf(document: CVDocument, template: str = "classic") -> bytes:
    """Return the CV as PDF bytes."""
    styles, contact, story = _styles(template), document.contact, []
    story.append(Paragraph(escape(contact.name or "Curriculum Vitae"), styles["name"]))
    details = [contact.email, contact.phone, contact.location, *contact.links]
    if any(details):
        story.append(Paragraph(" | ".join(escape(d) for d in details if d), styles["contact"]))
    if contact.personal_details:
        story.append(Paragraph(escape(contact.personal_details), styles["contact"]))
    for section in document.sections:
        story.append(Paragraph(escape(section.title), styles["section"]))
        if TEMPLATES[template]["rule"]:
            story.append(HRFlowable(width="100%", thickness=0.6, color=black, spaceAfter=3))
        if section.name == "skills":
            story.append(Paragraph(escape(", ".join(line.text for line in section.lines)), styles["body"]))
        elif section.name == "summary":
            story.append(Paragraph(escape(" ".join(line.text for line in section.lines)), styles["body"]))
        else:
            story += [Paragraph(escape(line.text), styles["bullet"], bulletText="•") for line in section.lines]
        for entry in section.entries:
            story += _entry(entry, styles)
    story.append(Spacer(1, 1))
    buffer = io.BytesIO()
    margins = {"leftMargin": 18 * mm, "rightMargin": 18 * mm, "topMargin": 15 * mm, "bottomMargin": 15 * mm}
    SimpleDocTemplate(buffer, pagesize=A4, title=f"CV {contact.name}".strip(), author=contact.name, **margins).build(story)
    return buffer.getvalue()


def count_pages(pdf: bytes) -> int:
    """Count the real pages of a PDF."""
    return len(PdfReader(io.BytesIO(pdf)).pages)


def fit_to_pages(document: CVDocument, limit: int) -> int:
    """Drop the least important bullets until the CV fits. Returns the final page count."""
    pages = count_pages(render_pdf(document))
    while pages > limit and shorten_once(document):  # stops: every round removes one bullet
        pages = count_pages(render_pdf(document))
    return pages
