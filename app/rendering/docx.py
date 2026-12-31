"""DOCX export with python-docx: real Word headings and bullets, so the file is easy to edit."""

import io

from docx import Document
from docx.document import Document as WordDocument
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.oxml.xmlchemy import BaseOxmlElement
from docx.shared import Mm, Pt, RGBColor
from docx.styles.style import ParagraphStyle
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

from app.parsing.photo import PHOTO_MM
from app.rendering.pdf import is_dark
from app.rendering.templates import TEMPLATES, Template, recolor
from app.schemas import INLINE_SECTIONS, CVDocument, CVEntry, CVSection

Place = WordDocument | _Cell  # text goes straight on the page, or into a table cell
_FONTS = {"serif": "Georgia", "sans": "Arial", "book": "Times New Roman", "humanist": "Calibri"}
_BLACK, _WHITE = RGBColor(0, 0, 0), RGBColor(255, 255, 255)
_WIDTH = 174  # text width in millimetres: A4 without the 18 mm margins
_PANEL, _DATES = 62, 43  # sidebar and date column, in millimetres
_SIDEBAR_SECTIONS = ("skills", "soft_skills", "languages", "education", "certifications", "interests")
# Word insists on this order inside its paragraph settings.
_AFTER_BORDER = ("w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap", "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE")
_AFTER_BORDER += ("w:autoSpaceDN", "w:bidi", "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents")
_AFTER_BORDER += ("w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr")


def _rgb(color: str) -> RGBColor:
    """Turn "#1a2b3c" into a Word color."""
    return RGBColor.from_string(color.lstrip("#").upper())


def _tint(color: str, strength: float) -> str:
    """Mix a color with white, as a hex string for Word."""
    return "".join(f"{round(255 - strength * (255 - part)):02X}" for part in _rgb(color))


def _set_font(style: ParagraphStyle, name: str, size: float, color: RGBColor) -> None:
    """Set a style's font. Word headings ignore the simple setting unless the theme font is replaced too."""
    style.font.name, style.font.size, style.font.color.rgb = name, Pt(size), color
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for attribute in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn(f"w:{attribute}"), None)
    fonts.set(qn("w:hAnsi"), name)


def _shading(color: str) -> BaseOxmlElement:
    """A background color for a paragraph or a cell."""
    shade = OxmlElement("w:shd")
    for key, value in (("val", "clear"), ("color", "auto"), ("fill", color.lstrip("#").upper())):
        shade.set(qn(f"w:{key}"), value)
    return shade


def _borders(tag: str, sides: dict[str, tuple[str, int]], color: str) -> BaseOxmlElement:
    """Border lines. Each side has a style and a width in eighths of a point."""
    box = OxmlElement(tag)
    for side, (kind, width) in sides.items():
        line = OxmlElement(f"w:{side}")
        for key, value in (("val", kind), ("sz", str(width)), ("space", "1"), ("color", color.lstrip("#").upper())):
            line.set(qn(f"w:{key}"), value)
        box.append(line)
    return box


class _Writer:
    """Writes one CV in one design."""

    def __init__(self, document: CVDocument, look: Template, photo: bytes | None) -> None:
        """Open a Word file with the fonts, margins and section order of the design."""
        self.contact, self.look, self.photo = document.contact, look, photo
        rank = {name: n for n, name in enumerate(look.order)}
        self.sections = sorted(document.sections, key=lambda s: rank.get(s.name, len(rank)))
        self.accent = _rgb(look.accent)
        self.file = Document()
        self._page()

    def _page(self) -> None:
        """Page size and text styles."""
        file, look, font = self.file, self.look, _FONTS[self.look.font]
        page = file.sections[0]
        page.page_width, page.page_height = Mm(210), Mm(297)  # A4
        page.left_margin = page.right_margin = Mm(18)
        page.top_margin = page.bottom_margin = Mm(15)
        if look.layout.startswith("sidebar"):
            page.left_margin = page.right_margin = page.top_margin = page.bottom_margin = Mm(10)
        _set_font(file.styles["Normal"], font, look.size, _BLACK)
        file.styles["Normal"].paragraph_format.space_after = Pt(2)
        _set_font(file.styles["Title"], font, 20, self.accent)
        _set_font(file.styles["Heading 1"], font, look.size * 1.15, self.accent)
        _set_font(file.styles["Heading 2"], font, look.size, self.accent if look.label else _BLACK)
        for heading, space in (("Heading 1", 10), ("Heading 2", 5)):
            file.styles[heading].paragraph_format.space_before = Pt(space)
            file.styles[heading].paragraph_format.space_after = Pt(3 if heading == "Heading 1" else 1)
        settings = file.styles["Title"].element.get_or_add_pPr()
        if (line := settings.find(qn("w:pBdr"))) is not None:
            settings.remove(line)  # Word's own Title style has a blue line that no design asks for
        file.styles["Title"].paragraph_format.space_after = Pt(2)
        file.styles["Title"].font.bold = True

    # ------------------------------------------------------------ small parts

    def text(
        self, place: Place, text: str, style: str | None = None, color: RGBColor | None = None, align: WD_ALIGN_PARAGRAPH | None = None, bold: bool = False, size: float = 0
    ) -> Paragraph:
        """Add one paragraph to the page or to a table cell. The first empty line of a cell is used up first."""
        first = place.paragraphs[0] if place is not self.file and len(place.paragraphs) == 1 else None
        if first is not None and not first.runs and not place.tables:
            paragraph = first
            if style:
                paragraph.style = self.file.styles[style]
        else:
            paragraph = place.add_paragraph(style=style)
        run = paragraph.add_run(text)
        if color is not None:
            run.font.color.rgb = color
            if style == "List Bullet":  # Word colors the bullet itself like the invisible paragraph mark
                mark, shade = OxmlElement("w:rPr"), OxmlElement("w:color")
                shade.set(qn("w:val"), str(color))
                mark.append(shade)
                paragraph._p.get_or_add_pPr().append(mark)
        if bold:
            run.font.bold = True
        if size:
            run.font.size = Pt(size)
        if align is not None:
            paragraph.alignment = align
        return paragraph

    def picture(self, place: Place, align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT) -> None:
        """Add the photo at passport size."""
        paragraph = self.text(place, "", align=align)
        paragraph.runs[0].add_picture(io.BytesIO(self.photo), width=Mm(PHOTO_MM[0]), height=Mm(PHOTO_MM[1]))

    def table(self, place: Place, widths: list[float], rows: int = 1) -> Table:
        """A table without lines, used only to put things side by side."""
        table = place.add_table(rows, len(widths))
        table.autofit = False
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        for row in table.rows:
            for cell, width in zip(row.cells, widths, strict=True):
                cell.width = Mm(width)
        for column, width in zip(table.columns, widths, strict=True):
            column.width = Mm(width)
        return table

    def heading(self, place: Place, section_name: str, title: str, on_dark: bool = False) -> None:
        """A section heading with the decoration its template asks for."""
        look = self.look
        text = look.titles.get(section_name, title)
        solid = look.heading == "solid"
        paragraph = self.text(place, text.upper() if look.caps else text, "Heading 1", _WHITE if on_dark or solid else None)
        line = "FFFFFF" if on_dark else look.accent
        settings = paragraph._p.get_or_add_pPr()
        sides = {"rule": {"bottom": ("single", 6)}, "double": {"bottom": ("double", 6)}, "lines": {"top": ("single", 4), "bottom": ("single", 4)}, "bar": {"left": ("single", 36)}}
        if look.heading in sides:
            settings.insert_element_before(_borders("w:pBdr", sides[look.heading], line), *_AFTER_BORDER)
        if look.heading in ("band", "solid"):
            settings.insert_element_before(_shading(look.accent if solid else _tint(look.accent, 0.13)), *_AFTER_BORDER[1:])
        if look.heading == "lines":
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def lines(self, place: Place, section: CVSection, color: RGBColor | None = None, narrow: bool = False) -> None:
        """Skills, the summary and projects."""
        texts = [line.text for line in section.lines]
        if texts and section.name == "summary":
            self.text(place, " ".join(texts), color=color)
        elif texts and section.name in INLINE_SECTIONS and not narrow:
            self.text(place, ", ".join(texts), color=color)
        else:
            for text in texts:
                self.text(place, text, "List Bullet", color)

    def entry(self, place: Place, entry: CVEntry, color: RGBColor | None = None, width: float = _WIDTH, dates: str = "") -> None:
        """One job, degree or certificate. `dates` can override the design: "below" or "none"."""
        style = dates or self.look.dates
        heading = self.text(place, entry.heading, "Heading 2", color)
        if style == "right" and entry.dates:  # a tab, not a table, keeps this easy for ATS software
            heading.paragraph_format.tab_stops.add_tab_stop(Mm(width), WD_TAB_ALIGNMENT.RIGHT)
            run = heading.add_run(f"\t{entry.dates}")
            run.font.bold = False
        if style == "below":
            for text in (entry.subheading, entry.dates):
                if text:
                    self.text(place, text, color=color)
        elif second := " | ".join(t for t in (entry.subheading, entry.dates if style == "stack" else "") if t):
            self.text(place, second, color=color)
        for bullet in entry.bullets:
            self.text(place, bullet.text, "List Bullet", color)

    # ------------------------------------------------------------ the top of the page

    def header(self) -> None:
        """Write the name and contact details in the style of the design."""
        look, contact, page = self.look, self.contact, self.file
        details = [d for d in (contact.email, contact.phone, contact.location, *contact.links) if d]
        name = contact.name or "Curriculum Vitae"
        background = look.panel or look.accent
        color = _WHITE if look.header == "banner" and is_dark(background) else None
        align = WD_ALIGN_PARAGRAPH.CENTER if look.header in ("center", "boxed") else WD_ALIGN_PARAGRAPH.LEFT

        def words(place: Place) -> None:
            """Write the name and details into the page or a table cell."""
            if look.label:
                self.text(place, look.label, color=self.accent)
            self.text(place, name, "Title", color, align)
            if look.label:  # Europass names each detail
                names = [("Email", contact.email), ("Phone", contact.phone), ("Address", contact.location), *(("Link", x) for x in contact.links), ("Personal", contact.personal_details)]
                for label, value in names:
                    if value:
                        self.text(place, f"{label}: ", color=self.accent, bold=True).add_run(value)
                return
            for line in (" | ".join(details) if look.header != "split" else "", contact.personal_details):
                if line:
                    self.text(place, line, color=color, align=align)

        split = look.header == "split"
        if not (self.photo or split or look.header in ("banner", "boxed")):
            words(page)  # plain paragraphs, no table
            return
        photo_first = bool(self.photo) and (look.header in ("center", "boxed") or bool(look.label))
        side = PHOTO_MM[0] + 5
        widths = [_WIDTH]
        if split:
            widths = [_WIDTH * 0.55, _WIDTH * 0.45] if not self.photo else [(_WIDTH - side) * 0.52, (_WIDTH - side) * 0.48, side]
        elif photo_first:
            widths = [side, _WIDTH - side] if look.label else [side, _WIDTH - 2 * side, side]
        elif self.photo:
            widths = [_WIDTH - side, side]
        table = self.table(page, widths)
        cells = table.rows[0].cells
        for cell in cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if look.header == "banner":
                cell._tc.get_or_add_tcPr().append(_shading(background))
        words(cells[1] if photo_first else cells[0])
        if split:
            for detail in details:
                self.text(cells[1], detail, align=WD_ALIGN_PARAGRAPH.RIGHT)
        if self.photo:
            self.picture(cells[0] if photo_first else cells[-1], WD_ALIGN_PARAGRAPH.LEFT if photo_first else WD_ALIGN_PARAGRAPH.RIGHT)
        if look.header == "boxed":
            table._tbl.tblPr.append(_borders("w:tblBorders", {s: ("single", 10) for s in ("top", "left", "bottom", "right")}, look.accent))
        elif split or look.label:
            table._tbl.tblPr.append(_borders("w:tblBorders", {"bottom": ("single", 12)}, look.accent))

    # ------------------------------------------------------------ the three page layouts

    def single(self) -> None:
        """Lay out a one-column CV."""
        self.header()
        for section in self.sections:
            self.heading(self.file, section.name, section.title)
            self.lines(self.file, section)
            for entry in section.entries:
                self.entry(self.file, entry)

    def timeline(self) -> None:
        """Dates in a column on the left."""
        self.header()
        for section in self.sections:
            self.heading(self.file, section.name, section.title)
            self.lines(self.file, section)
            if section.entries:
                table = self.table(self.file, [_DATES, _WIDTH - _DATES], len(section.entries))
                for row, entry in zip(table.rows, section.entries, strict=True):
                    date = self.text(row.cells[0], entry.dates)
                    date.paragraph_format.space_before = Pt(5)  # level with the heading beside it
                    self.entry(row.cells[1], entry, dates="none")
                    if not self.look.label and self.look.header != "center":
                        row.cells[1]._tc.get_or_add_tcPr().append(_borders("w:tcBorders", {"left": ("single", 12)}, _tint(self.look.accent, 0.45)))

    def sidebar(self) -> None:
        """One table row with two cells: a colored one and the main one."""
        look, on_left = self.look, self.look.layout == "sidebar-left"
        main_width = 190 - _PANEL
        table = self.table(self.file, [_PANEL, main_width] if on_left else [main_width, _PANEL])
        table.rows[0].height = Mm(268)  # the color reaches the bottom of a short CV
        side, main = table.rows[0].cells if on_left else reversed(table.rows[0].cells)
        side._tc.get_or_add_tcPr().append(_shading(look.panel))
        on_dark = is_dark(look.panel)
        color, contact = _WHITE if on_dark else None, self.contact
        if self.photo:
            self.picture(side, WD_ALIGN_PARAGRAPH.CENTER)
        details = [d for d in (contact.email, contact.phone, contact.location, *contact.links, contact.personal_details) if d]
        if details:
            self.heading(side, "", "Contact", on_dark)
            for detail in details:
                self.text(side, detail, color=color)
        self.text(main, contact.name or "Curriculum Vitae", "Title")
        for section in self.sections:
            beside = section.name in _SIDEBAR_SECTIONS
            place = side if beside else main
            self.heading(place, section.name, section.title, on_dark and beside)
            self.lines(place, section, color if beside else None, narrow=beside)
            for entry in section.entries:
                self.entry(place, entry, color if beside else None, dates="below" if beside else "stack")
        last = self.file.add_paragraph()  # Word needs a line after a table; keep it tiny
        last.paragraph_format.space_after = Pt(0)
        last.paragraph_format.line_spacing = Pt(1)

    def build(self) -> bytes:
        """Lay out the whole CV and return the file."""
        self.file.core_properties.title, self.file.core_properties.author = f"CV {self.contact.name}".strip(), self.contact.name
        layout = "sidebar" if self.look.layout.startswith("sidebar") else self.look.layout
        {"single": self.single, "timeline": self.timeline, "sidebar": self.sidebar}[layout]()
        buffer = io.BytesIO()
        self.file.save(buffer)
        return buffer.getvalue()


def render_docx(document: CVDocument, template: str = "classic", photo: bytes | None = None, accent: str = "") -> bytes:
    """Return the CV as DOCX bytes, with the same content as the PDF."""
    look = recolor(TEMPLATES[template], accent) if accent else TEMPLATES[template]
    return _Writer(document, look, photo).build()
