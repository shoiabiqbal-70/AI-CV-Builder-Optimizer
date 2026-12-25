"""Synthetic data and small builders shared by the tests. Nobody here is a real person."""

import io

from docx import Document
from reportlab.lib.colors import white
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

JOB = """Backend Developer
We are looking for a backend developer to join our team. You will build REST APIs and work with product owners.
Responsibilities:
- Build and maintain web services
- Work with the team on testing and deployment
Requirements:
- Python and FastAPI
- PostgreSQL
- Docker
Nice to have:
- Kubernetes
- Redis
Apply with your CV. This is a full-time position."""

CV = """Maya Torres
maya.torres@example.com | +44 7700 900123 | github.com/mayatorres-example
Summary
Backend developer who enjoys clean code.
Experience
Backend Developer | Northwind Labs | Mar 2021 - Present
- Built a FastAPI service that handles 20,000 orders a day
- Helped move the team to automated testing
Junior Developer | Bluebird Studio | Jan 2019 - Feb 2021
- Maintained Python scripts for reporting
Skills
Python, FastAPI, PostgreSQL, Git
Education
BSc Computer Science | University of Leeds | 2015 - 2018
"""


def make_docx(text: str) -> bytes:
    """Build a simple DOCX file from lines of text."""
    file = Document()
    for line in text.splitlines():
        file.add_paragraph(line)
    buffer = io.BytesIO()
    file.save(buffer)
    return buffer.getvalue()


def make_pdf(text: str, hidden: str = "", pages: int = 1) -> bytes:
    """Build a PDF, with optional white text that a reader cannot see."""
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    for _ in range(pages):
        y = 800
        for line in text.splitlines():
            page.drawString(50, y, line)
            y -= 15
        if hidden:
            page.setFillColor(white)
            page.drawString(50, 40, hidden)
        page.showPage()
    page.save()
    return buffer.getvalue()


def make_two_column_pdf(left: list[str], right: list[str]) -> bytes:
    """Build a two-column PDF. Reading straight across would mix the columns."""
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    page.setFont("Helvetica", 9)
    for x, lines in ((40, left), (320, right)):
        for i, line in enumerate(lines):
            page.drawString(x, 800 - 14 * i, line)
    page.save()
    return buffer.getvalue()
