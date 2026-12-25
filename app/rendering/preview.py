"""Draws a finished PDF as one picture, so the page can show exactly what will be downloaded."""

import io
from threading import Lock

import pypdfium2
from PIL import Image

_ONE_AT_A_TIME = Lock()  # PDFium crashes if two threads use it together
_GAP = 16


def pdf_to_png(pdf: bytes, width: int = 1000, max_pages: int = 4) -> bytes:
    """Return the pages of a PDF below each other, as one PNG."""
    with _ONE_AT_A_TIME:
        file = pypdfium2.PdfDocument(pdf)
        try:
            pages = [file[n].render(scale=width / file[n].get_width()).to_pil().convert("RGB") for n in range(min(len(file), max_pages))]
        finally:
            file.close()
    sheet = Image.new("RGB", (max(p.width for p in pages), sum(p.height for p in pages) + _GAP * (len(pages) - 1)), "#dfe7ec")
    top = 0
    for page in pages:
        sheet.paste(page, (0, top))
        top += page.height + _GAP
    out = io.BytesIO()
    sheet.save(out, "PNG")
    return out.getvalue()
