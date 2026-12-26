"""The cover letter as PDF and DOCX, with the font and color of the chosen CV design."""

import io
from datetime import datetime
from xml.sax.saxutils import escape

from docx import Document
from docx.shared import Mm, Pt, RGBColor
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from app.rendering.docx import _FONTS, _set_font
from app.rendering.fonts import register_fonts
from app.rendering.templates import TEMPLATES, Template, recolor
from app.schemas import Contact


def letter_paragraphs(lines: list[str]) -> list[str]:
    """An opening, a middle and a closing paragraph."""
    if len(lines) < 3:
        return [" ".join(lines)]
    return [lines[0], " ".join(lines[1:-1]), lines[-1]]


def _look(template: str, accent: str) -> Template:
    """The chosen design, in the user's own color if they picked one."""
    return recolor(TEMPLATES[template], accent) if accent else TEMPLATES[template]


def _parts(contact: Contact, lines: list[str]) -> tuple[str, str, list[str]]:
    """The name, the contact line and the paragraphs, with date, greeting and closing."""
    today = datetime.now()
    details = " | ".join(d for d in (contact.email, contact.phone, contact.location, *contact.links) if d)
    body = [f"{today.day} {today:%B %Y}", "Dear Hiring Manager,", *letter_paragraphs(lines), "Kind regards,"]
    return contact.name, details, [*body, contact.name] if contact.name else body


def letter_pdf(contact: Contact, lines: list[str], template: str = "classic", accent: str = "") -> bytes:
    """Return the letter as PDF bytes."""
    look = _look(template, accent)
    name, details, body = _parts(contact, lines)
    regular, bold = register_fonts(look.font)
    text = ParagraphStyle("text", fontName=regular, fontSize=11, leading=16, spaceAfter=10)
    title = ParagraphStyle("title", fontName=bold, fontSize=20, leading=25, textColor=HexColor(look.accent))
    story = [Paragraph(escape(name), title)] if name else []
    if details:
        story.append(Paragraph(escape(details), ParagraphStyle("details", text, fontSize=9.5, leading=13, spaceAfter=5)))
    story += [HRFlowable(width="100%", thickness=1.2, color=HexColor(look.accent)), Spacer(1, 9 * mm)]
    story += [Paragraph(escape(p), text) for p in body]
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, title=f"Cover letter {name}".strip(), author=name, leftMargin=24 * mm, rightMargin=24 * mm, topMargin=20 * mm, bottomMargin=20 * mm).build(story)
    return buffer.getvalue()


def letter_docx(contact: Contact, lines: list[str], template: str = "classic", accent: str = "") -> bytes:
    """Return the letter as DOCX bytes."""
    look = _look(template, accent)
    name, details, body = _parts(contact, lines)
    file = Document()
    page = file.sections[0]
    page.page_width, page.page_height = Mm(210), Mm(297)
    page.left_margin = page.right_margin = Mm(24)
    page.top_margin = page.bottom_margin = Mm(20)
    _set_font(file.styles["Normal"], _FONTS[look.font], 11, RGBColor(0, 0, 0))
    file.styles["Normal"].paragraph_format.space_after = Pt(10)
    if name:
        run = file.add_paragraph().add_run(name)
        run.font.size, run.font.bold, run.font.color.rgb = Pt(20), True, RGBColor.from_string(look.accent.lstrip("#").upper())
    if details:
        file.add_paragraph(details).paragraph_format.space_after = Pt(24)
    for paragraph in body:
        file.add_paragraph(paragraph)
    file.core_properties.title, file.core_properties.author = f"Cover letter {name}".strip(), name
    buffer = io.BytesIO()
    file.save(buffer)
    return buffer.getvalue()
