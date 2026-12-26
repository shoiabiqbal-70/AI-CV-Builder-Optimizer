"""File checks and text extraction for PDF, DOCX and plain-text uploads."""

import io
import re
import zipfile

import docx
import pdfplumber
from pydantic import BaseModel

from app.config import Settings
from app.errors import BadInput, FileTooLarge, UnsupportedFile


class ExtractedText(BaseModel):
    """Text plus what we learned about the layout, which the ATS score uses."""

    text: str
    pages: int = 1
    has_columns: bool = False
    has_tables: bool = False
    hidden_text_removed: bool = False


def detect_type(content: bytes, allow_text: bool) -> str:
    """Find the real file type from its first bytes. The file name and MIME type can lie."""
    if content.startswith(b"%PDF-"):
        return "pdf"
    if content.startswith(b"PK"):  # every DOCX is a ZIP file
        try:
            if "word/document.xml" in zipfile.ZipFile(io.BytesIO(content)).namelist():
                return "docx"
        except zipfile.BadZipFile:
            pass
    if allow_text:
        try:
            content.decode("utf-8")
            if b"\x00" not in content:
                return "text"
        except UnicodeDecodeError:
            pass
    kinds = "PDF, DOCX, TXT or MD" if allow_text else "PDF or DOCX"
    raise UnsupportedFile(f"This file type is not supported. Upload a {kinds} file.")


def extract_text(content: bytes, settings: Settings, *, allow_text: bool = False) -> ExtractedText:
    """Check an upload and return its text, or raise the error the API should show."""
    if len(content) > settings.max_upload_bytes:
        raise FileTooLarge(f"The file is over {settings.max_upload_bytes // (1024 * 1024)} MB.")
    if not content:
        raise BadInput("The file is empty.", code="empty_file")
    kind = detect_type(content, allow_text)
    try:
        if kind == "pdf":
            result = _read_pdf(content, settings)
        elif kind == "docx":
            result = _read_docx(content)
        else:
            result = ExtractedText(text=content.decode("utf-8"))
    except BadInput:
        raise  # already a clear message
    except Exception as error:  # damaged or password-protected files fail in many different ways
        raise BadInput("The file could not be opened. It may be damaged or password-protected.", code="unreadable_file") from error
    if len(result.text.strip()) < settings.min_extracted_chars:
        raise BadInput("No readable text was found. A scanned CV is a picture: upload a text PDF or DOCX.", code="no_text")
    return result


# ---------------------------------------------------------------- PDF


def _is_visible(char: dict) -> bool:
    """False for white or tiny characters, the usual way to hide instructions in a CV."""
    if char.get("object_type") != "char":
        return True
    if char["size"] < 4:
        return False
    color = char.get("non_stroking_color")
    if isinstance(color, (int, float)):
        color = (color,)
    if not color:
        return True
    if len(color) == 4:  # CMYK: white is no ink at all
        return any(value > 0.03 for value in color)
    return any(value < 0.95 for value in color)  # grey or RGB: white is all ones


def _find_gutter(words: list[dict], width: float, height: float) -> tuple[float, float] | None:
    """Find an empty vertical strip near the middle of the page, which means two columns.

    Returns (x of the strip, y where the columns start). A full-width name or title may sit above.
    """
    if len(words) < 40:
        return None
    best = None
    for step in range(25, 76):  # look between 25% and 75% of the page width
        x = width * step / 100
        crossing = [w for w in words if w["x0"] < x < w["x1"]]
        top = max((w["bottom"] for w in crossing), default=0.0)
        if top > height * 0.25:
            continue  # words cross the strip further down, so cutting here would split them
        below = [w for w in words if w["top"] >= top]
        left, right = [w for w in below if w["x1"] <= x], [w for w in below if w["x0"] >= x]
        if min(len(left), len(right)) < len(words) * 0.2:
            continue
        gap = min(w["x0"] for w in right) - max(w["x1"] for w in left)
        if gap >= 8 and (best is None or gap > best[0]):  # a real gap is wider than a space
            best = (gap, x, top)
    return best[1:] if best else None


def _read_pdf(content: bytes, settings: Settings) -> ExtractedText:
    """Read a PDF page by page, reading the left column before the right one."""
    parts, has_columns, has_tables, hidden = [], False, False, False
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        if len(pdf.pages) > settings.max_cv_pages:
            raise BadInput(f"The file has more than {settings.max_cv_pages} pages.", code="too_many_pages")
        for page in pdf.pages:
            visible = page.filter(_is_visible)
            hidden = hidden or len(visible.chars) < len(page.chars)
            has_tables = has_tables or bool(visible.find_tables())
            columns = _find_gutter(visible.extract_words(), page.width, page.height)
            if columns:
                has_columns = True
                middle, top = columns
                x0, y0, x1, y1 = visible.bbox
                boxes = [(x0, top, middle, y1), (middle, top, x1, y1)]
                if top > y0:
                    boxes.insert(0, (x0, y0, x1, top))  # the full-width header comes first
                parts += [visible.crop(box).extract_text() or "" for box in boxes]
            else:
                parts.append(visible.extract_text() or "")
        pages = len(pdf.pages)
    return ExtractedText(text="\n".join(parts), pages=pages, has_columns=has_columns, has_tables=has_tables, hidden_text_removed=hidden)


# ---------------------------------------------------------------- DOCX


def _read_docx(content: bytes) -> ExtractedText:
    """Read paragraphs and tables in the order they appear, skipping hidden text."""
    document = docx.Document(io.BytesIO(content))
    parts, hidden = [], False
    for block in document.iter_inner_content():
        if hasattr(block, "rows"):  # a table: join the cells of each row
            for row in block.rows:
                cells = list(dict.fromkeys(cell.text.strip() for cell in row.cells))  # merged cells repeat
                parts.append(" | ".join(c for c in cells if c))
            continue
        visible, hidden_here = "", False
        for run in block.runs:
            color = run.font.color.rgb if run.font.color and run.font.color.type else None
            if run.font.hidden or str(color) == "FFFFFF":
                hidden_here = hidden = True
            else:
                visible += run.text
        # block.text also holds hyperlink text, which runs leave out, so prefer it when nothing is hidden.
        line = visible if hidden_here else block.text
        # Word keeps bullets in the formatting, not in the text, so mark them for the CV Parser.
        in_list = (block.style and block.style.name.startswith("List")) or (block._p.pPr is not None and block._p.pPr.numPr is not None)
        parts.append(f"- {line}" if in_list and line.strip() and line.strip()[0] not in "-•*" else line)
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(parts))
    pages = max(1, round(len(text.split()) / 500))  # DOCX stores no page count, so this is an estimate
    return ExtractedText(text=text, pages=pages, has_tables=bool(document.tables), hidden_text_removed=hidden)
