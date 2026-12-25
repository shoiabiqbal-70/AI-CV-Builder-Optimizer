"""Draws the small pictures in the design picker: python -m scripts.make_template_previews

Run it again after changing a template. The person and the portrait are invented.
"""

import io
from pathlib import Path

from PIL import Image, ImageDraw

from app.parsing.photo import passport_photo
from app.rendering.pdf import render_pdf
from app.rendering.preview import pdf_to_png
from app.rendering.templates import TEMPLATES
from app.schemas import Contact, CVDocument, CVEntry, CVLine, CVSection

FOLDER = Path(__file__).parent.parent / "frontend" / "public" / "templates"


def lines(*texts: str) -> list[CVLine]:
    """Wrap plain text."""
    return [CVLine(text=t) for t in texts]


def sample_document() -> CVDocument:
    """A made-up CV that fills about one page."""
    jobs = [
        CVEntry(heading="Senior Backend Developer", subheading="Northwind Labs", dates="Mar 2021 – Present", bullets=lines("Built a FastAPI service that handles 20,000 orders a day", "Cut the average response time from 900 ms to 240 ms", "Mentored three junior developers and ran weekly code reviews")),
        CVEntry(heading="Backend Developer", subheading="Bluebird Studio", dates="Jan 2018 – Feb 2021", bullets=lines("Moved the reporting system from spreadsheets to PostgreSQL", "Wrote automated tests that raised coverage from 40% to 82%")),
        CVEntry(heading="Junior Developer", subheading="Harbour Digital", dates="Jul 2016 – Dec 2017", bullets=lines("Maintained Python scripts used by the finance team")),
    ]
    return CVDocument(
        contact=Contact(name="Maya Torres", email="maya.torres@example.com", phone="+44 7700 900123", location="Leeds, United Kingdom", links=["github.com/mayatorres-example"]),
        sections=[
            CVSection(name="summary", title="Professional Summary", lines=lines("Backend developer with eight years of experience building reliable web services.", "Works closely with product owners and enjoys clear, well-tested code.")),
            CVSection(name="experience", title="Work Experience", entries=jobs),
            CVSection(name="skills", title="Skills", lines=lines("Python", "FastAPI", "PostgreSQL", "Docker", "Git", "Redis", "REST APIs", "Automated testing")),
            CVSection(name="education", title="Education", entries=[CVEntry(heading="BSc Computer Science", subheading="University of Leeds", dates="2013 – 2016")]),
            CVSection(name="certifications", title="Certifications", entries=[CVEntry(heading="Certified Kubernetes Administrator", subheading="CNCF", dates="2022")]),
        ],
    )


def sample_portrait() -> bytes:
    """A drawn figure, so no real person's face is used."""
    picture = Image.new("RGB", (700, 900), "#c9d6df")
    pen = ImageDraw.Draw(picture)
    pen.ellipse((40, 640, 660, 1300), fill="#34495e")
    pen.rounded_rectangle((285, 520, 415, 720), 50, fill="#d9a583")
    pen.ellipse((190, 130, 510, 560), fill="#3b2a22")
    pen.ellipse((215, 190, 485, 590), fill="#e8b896")
    pen.pieslice((200, 140, 500, 440), 180, 360, fill="#3b2a22")
    out = io.BytesIO()
    picture.save(out, "PNG")
    return passport_photo(out.getvalue())


def main() -> None:
    """Write one small picture for each template."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    document, photo = sample_document(), sample_portrait()
    for key in TEMPLATES:
        png = pdf_to_png(render_pdf(document, key, photo, max_pages=1), width=900, max_pages=1)
        small = Image.open(io.BytesIO(png)).resize((360, 509), Image.Resampling.LANCZOS)
        small.quantize(64).save(FOLDER / f"{key}.png", optimize=True)
    print(f"Wrote {len(TEMPLATES)} pictures to {FOLDER}")


if __name__ == "__main__":
    main()
