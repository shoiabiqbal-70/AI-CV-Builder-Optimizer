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


def _decode(content: bytes) -> str | None:
    """Return the text of a TXT or MD file, or None if this is not plain text."""
    if content.lstrip()[:20].lower().startswith((b"{\\rtf", b"<!doctype html", b"<html")):
        return None  # these are text inside, but full of formatting codes
    try:
        # Windows Notepad can save as UTF-16. "utf-8-sig" also drops the invisible mark some editors put first.
        text = content.decode("utf-16" if content.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
    except UnicodeDecodeError:
        return None
    return None if "\x00" in text else text


def detect_type(content: bytes) -> str:
    """Find the real file type from its first bytes. The file name and MIME type can lie."""
    if content.startswith(b"%PDF-"):
        return "pdf"
    if content.startswith(b"PK"):  # every DOCX is a ZIP file
        try:
            if "word/document.xml" in zipfile.ZipFile(io.BytesIO(content)).namelist():
                return "docx"
        except zipfile.BadZipFile:
            pass
    if _decode(content) is not None:
        return "text"
    raise UnsupportedFile("This file type is not supported. Upload a PDF, DOCX, TXT or MD file. Save text files as UTF-8.")


def extract_text(content: bytes, settings: Settings) -> ExtractedText:
    """Check an upload and return its text, or raise the error the API should show."""
    if len(content) > settings.max_upload_bytes:
        raise FileTooLarge(f"The file is over {settings.max_upload_bytes // (1024 * 1024)} MB.")
    if not content:
        raise BadInput("The file is empty.", code="empty_file")
    kind = detect_type(content)
    try:
        if kind == "pdf":
            result = _read_pdf(content, settings)
        elif kind == "docx":
            result = _read_docx(content)
        else:
            result = _read_text(content, settings)
    except BadInput:
        raise  # already a clear message
    except Exception as error:  # damaged or password-protected files fail in many different ways
        raise BadInput("The file could not be opened. It may be damaged or password-protected.", code="unreadable_file") from error
    if len(result.text.strip()) < settings.min_extracted_chars:
        raise BadInput("No readable text was found. A scanned CV is a picture: upload a file with real text.", code="no_text")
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


_LARGEST_UNPACKED = 50 * 1024 * 1024  # a tiny ZIP can unpack into gigabytes and stop the server


def _read_docx(content: bytes) -> ExtractedText:
    """Read paragraphs and tables in the order they appear, skipping hidden text."""
    with zipfile.ZipFile(io.BytesIO(content)) as file:
        if sum(part.file_size for part in file.infolist()) > _LARGEST_UNPACKED:
            raise BadInput("This file is too large when it is opened. Save it again as a smaller file.", code="unreadable_file")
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


# ---------------------------------------------------------------- TXT and MD

_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL)  # a reader of the finished page never sees these


def _read_text(content: bytes, settings: Settings) -> ExtractedText:
    """Read plain text and take out the Markdown signs, so "**Python**" becomes "Python"."""
    text, comments = _COMMENT.subn("", _decode(content) or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"^[ \t]*(?:[-*_=][ \t]*){3,}$", "", text, flags=re.MULTILINE)  # lines drawn with --- or ***
    text = re.sub(r"^[ \t]*#{1,6}[ \t]+(.*?)[ \t]*#*$", r"\1", text, flags=re.MULTILINE)  # headings
    text = re.sub(r"^([ \t]*)[*+][ \t]+", r"\1- ", text, flags=re.MULTILINE)  # one sign for every bullet
    text = re.sub(r"!?\[([^\]\n]*)\]\(([^)\s]*)[^)\n]*\)", r"\1 \2", text)  # links: keep the words and the address
    text = re.sub(r"(\*\*\*|\*\*|\*|__|`)(?=\S)([^\n]*?\S)\1", r"\2", text)  # bold, italic and code
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    pages = max(1, round(len(text.split()) / 500), round(len(text) / 4000))  # a text file has no pages, so this is an estimate
    if pages > settings.max_cv_pages:
        raise BadInput(f"The file has more than {settings.max_cv_pages} pages of text.", code="too_many_pages")
    return ExtractedText(text=text, pages=pages, hidden_text_removed=bool(comments))
