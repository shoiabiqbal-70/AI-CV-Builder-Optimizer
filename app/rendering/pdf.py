"""PDF export with ReportLab: real, selectable text in every design."""

import io
from xml.sax.saxutils import escape

from pypdf import PdfReader
from reportlab.lib.colors import Color, HexColor, black, white
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import BaseDocTemplate, CondPageBreak, Flowable, Frame, FrameBreak, Image, KeepTogether, NextPageTemplate, PageTemplate, Paragraph, Spacer, Table

from app.parsing.photo import PHOTO_MM
from app.rendering.document import shorten_once
from app.rendering.fonts import register_fonts
from app.rendering.templates import TEMPLATES, Template, recolor
from app.schemas import INLINE_SECTIONS, CVDocument, CVEntry, CVSection

PAGE_WIDTH, PAGE_HEIGHT = A4
SIDE, TOP = 18 * mm, 15 * mm  # page margins
PANEL = 66 * mm  # width of a sidebar
MARGIN_COLUMN = 43 * mm  # width of the date column in the timeline layout
_SIDEBAR_SECTIONS = ("skills", "soft_skills", "languages", "education", "certifications", "interests")
_SCALES = (1.0, 0.93, 0.86, 0.8)  # text sizes to try when a design needs too many pages


def is_dark(color: str) -> bool:
    """Decide whether text on this background must be white."""
    c = HexColor(color)
    return 0.299 * c.red + 0.587 * c.green + 0.114 * c.blue < 0.55


def _tint(color: Color, strength: float) -> Color:
    """Mix a color with white. A strength of 1 keeps it, 0 is white."""
    return Color(*(1 - strength * (1 - part) for part in (color.red, color.green, color.blue)))


def _plain_table(rows: list, widths: list[float], *rules: tuple) -> Table:
    """An invisible table without padding, used only to put things side by side."""
    zero = [(f"{side}PADDING", (0, 0), (-1, -1), 0) for side in ("LEFT", "RIGHT", "TOP", "BOTTOM")]
    return Table(rows, colWidths=widths, style=[*zero, ("VALIGN", (0, 0), (-1, -1), "TOP"), *rules])


class Heading(Flowable):
    """A section heading with the decoration its template asks for."""

    def __init__(self, text: str, kind: str, font: str, size: float, color: Color, line: Color) -> None:
        """Keep the text and style of one section heading."""
        super().__init__()
        self.text, self.kind, self.font, self.size, self.color, self.line = text, kind, font, size, color, line
        self.keepWithNext = 1  # a heading never sits alone at the end of a page
        self.spaceBefore, self.spaceAfter = size * 0.85, size * 0.35

    def wrap(self, width: float, height: float) -> tuple[float, float]:
        """Tell ReportLab the size, using smaller letters if the title is too wide."""
        self.width = width
        while stringWidth(self.text, self.font, self.size) > width - self.size * 1.2:  # long titles in a narrow column
            self.size -= 0.5
        self.height = self.size * (1.65 if self.kind in ("band", "solid", "double") else 1.45)
        return width, self.height

    def draw(self) -> None:
        """Draw the background, the lines and the text of this heading style."""
        pen, size, x, y = self.canv, self.size, 0.0, self.size * 0.45
        color = self.color
        if self.kind in ("band", "solid"):
            pen.setFillColor(self.color if self.kind == "solid" else _tint(self.color, 0.13))
            pen.rect(0, 0, self.width, self.height, stroke=0, fill=1)
            x, y, color = size * 0.5, size * 0.48, white if self.kind == "solid" else self.color
        elif self.kind == "bar":
            pen.setFillColor(self.color)
            pen.rect(0, size * 0.2, size * 0.32, size * 1.1, stroke=0, fill=1)
            x = size * 0.75
        pen.setStrokeColor(self.line)
        pen.setLineWidth(0.7)
        if self.kind == "rule":
            pen.line(0, 0, self.width, 0)
        elif self.kind == "double":
            y = size * 0.6
            pen.line(0, 2, self.width, 2)
            pen.line(0, 0, self.width, 0)
        elif self.kind == "lines":
            text = stringWidth(self.text, self.font, size)
            x, middle = (self.width - text) / 2, y + size * 0.33
            pen.line(0, middle, x - size * 0.7, middle)
            pen.line(x + text + size * 0.7, middle, self.width, middle)
        pen.setFillColor(color)
        pen.setFont(self.font, size)
        pen.drawString(x, y, self.text)


class Banner(Flowable):
    """The page header on a colored background that reaches the edges of the page."""

    def __init__(self, inner: Flowable, color: Color) -> None:
        """Keep the header content and its background color."""
        super().__init__()
        self.inner, self.color, self.spaceAfter = inner, color, 5 * mm

    def wrap(self, width: float, height: float) -> tuple[float, float]:
        """Take the height of the content plus some space below it."""
        self.height = self.inner.wrap(width, height)[1] + 6 * mm
        return width, self.height

    def draw(self) -> None:
        """Paint the background up to the page edges, then the content on top."""
        self.canv.setFillColor(self.color)
        self.canv.rect(-SIDE, 0, PAGE_WIDTH, self.height + TOP + 1, stroke=0, fill=1)
        self.inner.drawOn(self.canv, 0, 6 * mm)


class Dot(Flowable):
    """The marker on the line of the timeline layout. It takes up no space."""

    def __init__(self, color: Color, offset: float, size: float) -> None:
        """Keep the color, the distance from the text and the size."""
        super().__init__()
        self.color, self.offset, self.size = color, offset, size

    def wrap(self, width: float, height: float) -> tuple[float, float]:
        """Report no size, so the text beside it does not move."""
        return 0, 0

    def draw(self) -> None:
        """Draw the circle to the left of the entry."""
        self.canv.setFillColor(self.color)
        self.canv.setStrokeColor(white)
        self.canv.circle(-self.offset, -self.size * 0.75, self.size * 0.32, stroke=1, fill=1)


class _Builder:
    """Lays out one CV in one design at one text size."""

    def __init__(self, document: CVDocument, look: Template, photo: bytes | None, scale: float) -> None:
        """Prepare the fonts, colors and section order of the design."""
        self.contact, self.look, self.photo, self.scale = document.contact, look, photo, scale
        rank = {name: n for n, name in enumerate(look.order)}
        self.sections = sorted(document.sections, key=lambda s: rank.get(s.name, len(rank)))  # no fixed order: nothing moves
        self.size, self.accent = look.size * scale, HexColor(look.accent)
        self.regular, self.bold = register_fonts(look.font)
        self.body = ParagraphStyle("body", fontName=self.regular, fontSize=self.size, leading=self.size * 1.32)
        self.title = ParagraphStyle("title", self.body, fontName=self.bold)
        self.quiet = ParagraphStyle("quiet", self.body, textColor=HexColor("#444444") if look.accent != "#000000" else black)
        self.width = PAGE_WIDTH - 2 * SIDE

    # ------------------------------------------------------------ small parts

    def bullet(self, text: str, style: ParagraphStyle | None = None) -> Paragraph:
        """One bullet point with a hanging indent."""
        indent = self.size * 1.1
        return Paragraph(escape(text), ParagraphStyle("bullet", style or self.body, leftIndent=indent, bulletIndent=indent * 0.15, spaceAfter=1.2 * self.scale), bulletText="•")

    def heading(self, section: CVSection, on_dark: bool = False) -> Heading:
        """The heading of a section, with the design's own title if it has one."""
        text = self.look.titles.get(section.name, section.title)
        return self.heading_text(text, on_dark)

    def heading_text(self, text: str, on_dark: bool = False) -> Heading:
        """A heading in the colors for a light or dark background."""
        color = white if on_dark else self.accent
        line = Color(1, 1, 1, alpha=0.5) if on_dark else self.accent
        return Heading(text.upper() if self.look.caps else text, self.look.heading, self.bold, self.size * 1.15, color, line)

    def picture(self) -> Image:
        """The photo at passport size."""
        width, height = PHOTO_MM
        picture = Image(io.BytesIO(self.photo), width * mm, height * mm)
        picture.hAlign = "LEFT"
        return picture

    def lines(self, section: CVSection, style: ParagraphStyle, narrow: bool = False) -> list[Flowable]:
        """Skills, the summary and projects."""
        texts = [line.text for line in section.lines]
        if section.name == "summary":
            return [Paragraph(escape(" ".join(texts)), style)] if texts else []
        if section.name in INLINE_SECTIONS and not narrow:
            if section.name == "skills" and self.look.skills == "columns" and len(texts) > 3:
                rows = [texts[i : i + 3] for i in range(0, len(texts), 3)]
                cells = [[self.bullet(t) for t in row] + [""] * (3 - len(row)) for row in rows]
                return [_plain_table(cells, [self.width / 3] * 3)]
            return [Paragraph(escape(", ".join(texts)), style)]
        return [self.bullet(t, style) for t in texts]

    def entry(self, entry: CVEntry, width: float, style: ParagraphStyle | None = None, stacked: bool = False) -> list[Flowable]:
        """One job, degree or certificate."""
        body = style or self.body
        title = ParagraphStyle("entry", body, fontName=self.bold, spaceBefore=4 * self.scale)
        right = self.look.dates == "right" and not stacked
        head: list[Flowable] = [Paragraph(escape(entry.heading), title)]
        if right and entry.dates:
            dates = ParagraphStyle("dates", body, alignment=TA_RIGHT)
            column = stringWidth(entry.dates, self.regular, self.size) + 6
            table = _plain_table([[Paragraph(escape(entry.heading), title), Paragraph(escape(entry.dates), dates)]], [width - column, column])
            table.spaceBefore = 4 * self.scale
            head = [table]
        # Employer and dates sit in one line of plain text, so ATS software reads them in order.
        second = " | ".join(escape(t) for t in (entry.subheading, "" if right else entry.dates) if t)
        if second:
            head.append(Paragraph(second, body))
        points = [self.bullet(b.text, body) for b in entry.bullets]
        return [KeepTogether(head + points[:1]), *points[1:]]  # a job heading never sits alone at a page end

    # ------------------------------------------------------------ the top of the page

    def header(self) -> list[Flowable]:
        """The name and contact details in the style of the design."""
        look, contact = self.look, self.contact
        background = look.panel or look.accent
        on_dark = look.header == "banner" and is_dark(background)
        align = TA_CENTER if look.header in ("center", "boxed") else TA_LEFT
        name_size = 21 * self.scale
        name = ParagraphStyle("name", fontName=self.bold, fontSize=name_size, leading=name_size * 1.25, alignment=align, textColor=white if on_dark else self.accent)
        small = ParagraphStyle("contact", self.body, fontSize=self.size * 0.93, leading=self.size * 1.28, alignment=align, textColor=white if on_dark else black)
        details = [escape(d) for d in (contact.email, contact.phone, contact.location, *contact.links) if d]
        about = [Paragraph(escape(contact.personal_details), small)] if contact.personal_details else []
        title = [Paragraph(escape(contact.name or "Curriculum Vitae"), name)]
        photo_width = PHOTO_MM[0] * mm + 6 * mm if self.photo else 0
        room = self.width - photo_width

        if look.label:  # Europass: labelled details beside the photo
            names = [("Email", contact.email), ("Phone", contact.phone), ("Address", contact.location), *(("Link", link) for link in contact.links), ("Personal", contact.personal_details)]
            text = [Paragraph(look.label, ParagraphStyle("label", small, textColor=self.accent))] + title
            text += [Paragraph(f'<font name="{self.bold}" color="{look.accent}">{label}:</font> {escape(value)}', small) for label, value in names if value]
            row = [self.picture(), text] if self.photo else [text]
            table = _plain_table([row], [photo_width, room] if self.photo else [room], ("LINEBELOW", (0, 0), (-1, -1), 1.6, self.accent), ("BOTTOMPADDING", (0, 0), (-1, -1), 8))
            table.spaceAfter = 4
            return [table]

        if look.header == "split":
            contact_style = ParagraphStyle("contact-right", small, alignment=TA_RIGHT)
            left, right = title + about, [Paragraph(d, contact_style) for d in details]
            row, widths = [left, right], [room * 0.56, room * 0.44]
            if self.photo:
                row, widths = [*row, self.picture()], [*widths, photo_width]
            gap = ("LEFTPADDING", (2, 0), (2, 0), 6 * mm)  # does nothing when there is no photo column
            table = _plain_table([row], widths, *([gap] if self.photo else []), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 1.2, self.accent), ("BOTTOMPADDING", (0, 0), (-1, -1), 7))
            table.spaceAfter = 3
            return [table]

        width = self.width - (6 * mm if look.header == "boxed" else 0)  # the frame needs some space inside
        text: list[Flowable] = title + ([Paragraph(" | ".join(details), small)] if details else []) + about
        if self.photo and align == TA_CENTER:  # an empty column on the other side keeps the text in the middle
            inner = _plain_table([[self.picture(), text, ""]], [photo_width, width - 2 * photo_width, photo_width], ("VALIGN", (0, 0), (-1, -1), "MIDDLE"))
        elif self.photo:
            inner = _plain_table([[text, self.picture()]], [room, photo_width], ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (1, 0), (1, 0), 6 * mm))
        elif look.header in ("banner", "boxed"):
            inner = _plain_table([[text]], [width])
        else:
            return [*text, Spacer(1, 4)]
        if look.header == "banner":
            return [Banner(inner, HexColor(background))]
        if look.header == "boxed":
            box = _plain_table([[inner]], [self.width], ("BOX", (0, 0), (-1, -1), 1.2, self.accent), ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm), ("TOPPADDING", (0, 0), (-1, -1), 3 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm))
            box.spaceAfter = 4
            return [box]
        return [inner, Spacer(1, 4)]

    # ------------------------------------------------------------ the three page layouts

    def section(self, section: CVSection, width: float) -> list[Flowable]:
        """A section's heading with its lines and entries."""
        parts: list[Flowable] = [self.heading(section), *self.lines(section, self.body)]
        for entry in section.entries:
            parts += self.entry(entry, width)
        return parts

    def single(self) -> list[Flowable]:
        """All parts of a one-column CV, in order."""
        story = self.header()
        for section in self.sections:
            story += self.section(section, self.width)
        return story

    def timeline(self) -> list[Flowable]:
        """Dates in a column on the left. Europass uses this layout without the line."""
        europass = bool(self.look.label)
        content, gap = self.width - MARGIN_COLUMN, 5 * mm
        dates = ParagraphStyle("dates", self.quiet, alignment=TA_RIGHT if not europass else TA_LEFT, fontSize=self.size * 0.95)
        title = ParagraphStyle("entry", self.title, textColor=self.accent if europass else black)
        story = self.header()
        for section in self.sections:
            heading = self.heading(section)
            heading.keepWithNext = 0  # it would drag the whole table to the next page and leave a gap
            story += [CondPageBreak(30 * mm), heading]
            rows: list[list] = []
            for entry in section.entries:
                marker = [] if europass or self.look.header == "center" else [Dot(self.accent, gap, self.size)]
                head = [*marker, Paragraph(escape(entry.heading), title)]
                if entry.subheading:
                    head.append(Paragraph(escape(entry.subheading), self.quiet))
                points = [self.bullet(b.text) for b in entry.bullets]
                rows.append([Paragraph(escape(entry.dates), dates), head + points[:1]])
                rows += [["", [point]] for point in points[1:]]  # one row per bullet, so a long job can cross a page
                rows.append(["", Spacer(1, 5 * self.scale)])
            if lines := self.lines(section, self.body):
                if europass:
                    rows += [["", [line]] for line in lines]
                else:
                    story += lines
            if rows:
                rules = [("RIGHTPADDING", (0, 0), (0, -1), gap), ("LEFTPADDING", (1, 0), (1, -1), gap if not europass else 0)]
                if not europass and self.look.header != "center":
                    rules.append(("LINEBEFORE", (1, 0), (1, -1), 1.2, _tint(self.accent, 0.45)))
                story.append(_plain_table(rows, [MARGIN_COLUMN, content], *rules))
        return story

    def sidebar(self) -> tuple[list[Flowable], list[Flowable]]:
        """Return the story for the sidebar and for the main column."""
        look, width = self.look, PANEL - 14 * mm
        on_dark = is_dark(look.panel)
        style = ParagraphStyle("side", self.body, fontSize=self.size * 0.95, leading=self.size * 1.27, textColor=white if on_dark else black)
        side: list[Flowable] = []
        if self.photo:
            picture = self.picture()
            picture.hAlign = "CENTER"
            side = [picture, Spacer(1, 4 * mm)]
        details = [d for d in (self.contact.email, self.contact.phone, self.contact.location, *self.contact.links, self.contact.personal_details) if d]
        if details:
            side.append(self.heading_text("Contact", on_dark))
            side += [Paragraph(escape(d), ParagraphStyle("detail", style, spaceAfter=2.5)) for d in details]

        def height(parts: list[Flowable]) -> float:
            """The space that some parts need in one column."""
            return sum(p.wrap(width, PAGE_HEIGHT)[1] + p.getSpaceBefore() + p.getSpaceAfter() for p in parts)

        name_size = 24 * self.scale
        name = ParagraphStyle("name", fontName=self.bold, fontSize=name_size, leading=name_size * 1.2, textColor=self.accent, spaceAfter=4)
        main: list[Flowable] = [Paragraph(escape(self.contact.name or "Curriculum Vitae"), name)]
        room = PAGE_HEIGHT - 2 * TOP - height(side) - 10
        main_width = PAGE_WIDTH - PANEL - 9 * mm - 14 * mm
        for section in self.sections:
            if section.name in _SIDEBAR_SECTIONS:
                parts = [self.heading(section, on_dark), *self.lines(section, style, narrow=True)]
                for entry in section.entries:
                    parts += [Paragraph(escape(entry.heading), ParagraphStyle("t", style, fontName=self.bold, spaceBefore=3))]
                    parts += [Paragraph(escape(t), style) for t in (entry.subheading, entry.dates) if t]
                    parts += [self.bullet(b.text, style) for b in entry.bullets]
                if (needed := height(parts)) <= room:  # a section that does not fit moves to the main column
                    room -= needed
                    side += parts
                    continue
            main += self.section(section, main_width)
        return side, main

    # ------------------------------------------------------------ building the file

    def build(self) -> bytes:
        """Lay out the pages and return the PDF."""
        buffer = io.BytesIO()
        file = BaseDocTemplate(buffer, pagesize=A4, title=f"CV {self.contact.name}".strip(), author=self.contact.name)
        no_padding = {"leftPadding": 0, "rightPadding": 0, "topPadding": 0, "bottomPadding": 0}
        height = PAGE_HEIGHT - 2 * TOP
        if self.look.layout.startswith("sidebar"):
            on_left = self.look.layout == "sidebar-left"
            panel_x = 0 if on_left else PAGE_WIDTH - PANEL
            main_x = PANEL + 9 * mm if on_left else 14 * mm
            main_width = PAGE_WIDTH - PANEL - 9 * mm - 14 * mm

            def paint(canvas: Canvas, _: BaseDocTemplate) -> None:
                """Draw the colored side panel behind every page."""
                canvas.setFillColor(HexColor(self.look.panel))
                canvas.rect(panel_x, 0, PANEL, PAGE_HEIGHT, stroke=0, fill=1)

            side_frame = Frame(panel_x + 7 * mm, TOP, PANEL - 14 * mm, height, id="side", **no_padding)
            main_frame = [Frame(main_x, TOP, main_width, height, id=f"main{n}", **no_padding) for n in (1, 2)]
            file.addPageTemplates([PageTemplate("first", [side_frame, main_frame[0]], onPage=paint), PageTemplate("later", [main_frame[1]], onPage=paint)])
            side, main = self.sidebar()
            story = [NextPageTemplate("later"), *side, FrameBreak(), *main]
        else:
            file.addPageTemplates([PageTemplate("page", [Frame(SIDE, TOP, self.width, height, id="page", **no_padding)])])
            story = self.timeline() if self.look.layout == "timeline" else self.single()
        file.build(story)
        return buffer.getvalue()


def render_pdf(document: CVDocument, template: str = "classic", photo: bytes | None = None, max_pages: int = 0, accent: str = "") -> bytes:
    """Return the CV as PDF bytes. With max_pages, the text shrinks a little if a design needs more room.

    A very full CV can still need another page in a narrow design. Nothing is cut to avoid that.
    """
    look = recolor(TEMPLATES[template], accent) if accent else TEMPLATES[template]
    best = _Builder(document, look, photo, 1.0).build()
    pages = count_pages(best) if max_pages else 0
    for scale in _SCALES[1:]:
        if pages <= max_pages:
            break
        smaller = _Builder(document, look, photo, scale).build()
        if (count := count_pages(smaller)) < pages:  # smaller text must be worth it
            best, pages = smaller, count
    return best


def count_pages(pdf: bytes) -> int:
    """Count the real pages of a PDF."""
    return len(PdfReader(io.BytesIO(pdf)).pages)


def fit_to_pages(document: CVDocument, limit: int) -> int:
    """Drop the least important bullets until the CV fits. Returns the final page count."""
    pages = count_pages(render_pdf(document))
    while pages > limit and shorten_once(document):  # stops: every round removes one bullet
        pages = count_pages(render_pdf(document))
    return pages
