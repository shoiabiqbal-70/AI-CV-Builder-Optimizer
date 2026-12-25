"""DOCX export with python-docx: real Word headings and bullets, so the file is easy to edit."""

import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from app.schemas import CVDocument

_LOOKS = {
    "classic": {"font": "Georgia", "color": RGBColor(0, 0, 0), "align": WD_ALIGN_PARAGRAPH.CENTER},
    "modern": {"font": "Arial", "color": RGBColor(0x1F, 0x4E, 0x79), "align": WD_ALIGN_PARAGRAPH.LEFT},
}


def _set_font(style, name: str, size: float, color: RGBColor) -> None:
    """Set a style's font. Word headings ignore the simple setting unless the theme font is replaced too."""
    style.font.name, style.font.size, style.font.color.rgb = name, Pt(size), color
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for attribute in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn(f"w:{attribute}"), None)
    fonts.set(qn("w:hAnsi"), name)


def render_docx(document: CVDocument, template: str = "classic") -> bytes:
    """Return the CV as DOCX bytes, with the same content as the PDF."""
    look, black = _LOOKS[template], RGBColor(0, 0, 0)
    file = Document()
    page = file.sections[0]
    page.page_width, page.page_height = Mm(210), Mm(297)  # A4
    page.left_margin = page.right_margin = Mm(18)
    page.top_margin = page.bottom_margin = Mm(15)
    _set_font(file.styles["Normal"], look["font"], 10.5, black)
    file.styles["Normal"].paragraph_format.space_after = Pt(2)
    _set_font(file.styles["Title"], look["font"], 19, look["color"])
    _set_font(file.styles["Heading 1"], look["font"], 12, look["color"])
    _set_font(file.styles["Heading 2"], look["font"], 10.5, black)
    for heading, space in (("Heading 1", 10), ("Heading 2", 5)):
        file.styles[heading].paragraph_format.space_before = Pt(space)
        file.styles[heading].paragraph_format.space_after = Pt(2)

    contact = document.contact
    file.core_properties.title, file.core_properties.author = f"CV {contact.name}".strip(), contact.name
    file.add_paragraph(contact.name or "Curriculum Vitae", style="Title").alignment = look["align"]
    details = " | ".join(d for d in [contact.email, contact.phone, contact.location, *contact.links] if d)
    for line in (details, contact.personal_details):
        if line:
            file.add_paragraph(line).alignment = look["align"]

    for section in document.sections:
        file.add_paragraph(section.title, style="Heading 1")
        if section.name == "skills":
            file.add_paragraph(", ".join(line.text for line in section.lines))
        elif section.name == "summary":
            file.add_paragraph(" ".join(line.text for line in section.lines))
        else:
            for line in section.lines:
                file.add_paragraph(line.text, style="List Bullet")
        for entry in section.entries:
            file.add_paragraph(entry.heading, style="Heading 2")
            second = " | ".join(t for t in (entry.subheading, entry.dates) if t)
            if second:
                file.add_paragraph(second)
            for bullet in entry.bullets:
                file.add_paragraph(bullet.text, style="List Bullet")
    buffer = io.BytesIO()
    file.save(buffer)
    return buffer.getvalue()
