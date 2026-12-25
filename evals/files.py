"""Builds real PDF and DOCX uploads from the test CVs, so file reading is tested too."""

import io

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from evals.cases import Case


def cv_file(case: Case) -> bytes:
    """Return the case's CV in its own format."""
    buffer, lines = io.BytesIO(), case.cv.splitlines()
    if case.cv_format == "docx":
        file = Document()
        for line in lines:
            file.add_paragraph(line)
        file.save(buffer)
        return buffer.getvalue()
    page = canvas.Canvas(buffer, pagesize=A4)
    page.setFont("Helvetica", 8)
    # In the two-column layout, everything before "Experience" goes on the left.
    split = lines.index("Experience") if case.cv_format == "two_column" else 0
    columns = [(40, lines[:split]), (300, lines[split:])] if split else [(40, lines)]
    for x, column in columns:
        for row, line in enumerate(column):
            page.drawString(x, 800 - 14 * row, line)
    page.save()
    return buffer.getvalue()
