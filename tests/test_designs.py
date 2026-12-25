"""The designs and the passport photo."""

import io

import pytest
from docx import Document
from PIL import Image
from pypdf import PdfReader

from app.parsing.photo import passport_photo
from app.rendering.docx import render_docx
from app.rendering.pdf import count_pages, fit_to_pages, render_pdf
from app.rendering.templates import TEMPLATES
from app.schemas import Contact, CVDocument, CVEntry, CVLine, CVSection
from scripts.make_template_previews import FOLDER, sample_document


def picture(size=(600, 800), kind="PNG", color="#336699", **options) -> bytes:
    """A plain picture."""
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, kind, **options)
    return out.getvalue()


def words(text: str) -> str:
    """Ignore capitals and line breaks, which differ between designs."""
    return " ".join(text.split()).lower()


def word_text(content: bytes) -> str:
    """All text of a DOCX, including text in tables."""
    return words(" ".join(node.text or "" for node in Document(io.BytesIO(content)).element.body.iter() if node.tag.endswith("}t")))


@pytest.mark.parametrize("photo", [None, passport_photo(picture())], ids=["plain", "photo"])
@pytest.mark.parametrize("template", TEMPLATES)
def test_every_design_holds_the_whole_cv(template, photo):
    document = sample_document()
    pdf = render_pdf(document, template, photo, max_pages=2)
    reader = PdfReader(io.BytesIO(pdf))
    pdf_text = words(" ".join(page.extract_text() for page in reader.pages))
    docx = render_docx(document, template, photo)
    expected = ["Maya Torres", "maya.torres@example.com", "+44 7700 900123"]
    for section in document.sections:
        expected += [line.text for line in section.lines]
        for entry in section.entries:
            expected += [entry.heading, entry.subheading, entry.dates, *(b.text for b in entry.bullets)]
    for text in expected:
        assert words(text) in pdf_text and words(text) in word_text(docx), text
    assert len(reader.pages) == 1
    assert sum(len(page.images) for page in reader.pages) == (1 if photo else 0)
    assert len(Document(io.BytesIO(docx)).inline_shapes) == (1 if photo else 0)
    assert (FOLDER / f"{template}.png").exists()  # the gallery needs a picture for every design


@pytest.mark.parametrize("template", TEMPLATES)
def test_long_and_awkward_cvs_fit_in_every_design(template):
    line = "Delivered a long programme of work for <b>R&D</b> clients with careful planning and review"
    jobs = [CVEntry(heading=f"Engineer {n}", subheading=f"Company {n}", dates=f"20{10 + n} – 20{11 + n}", bullets=[CVLine(text=f"{line} {n}-{k}") for k in range(8)]) for n in range(8)]
    document = CVDocument(
        contact=Contact(name="Łukasz José Montgomery-Featherstonehaugh", email="a.very.long.address.for.testing.purposes@subdomain.example.com", links=["https://example.com/" + "portfolio" * 8]),
        sections=[
            CVSection(name="skills", title="Skills", lines=[CVLine(text=f"Skill number {n}") for n in range(45)]),
            CVSection(name="experience", title="Work Experience", entries=jobs),
            CVSection(name="certifications", title="Certifications", entries=[CVEntry(heading=f"Certificate {n}") for n in range(6)]),
        ],
    )
    fit_to_pages(document, 2)
    pdf = render_pdf(document, template, passport_photo(picture()), max_pages=2)
    assert count_pages(pdf) <= (2 if TEMPLATES[template].ats_safe else 3)
    text = words(" ".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages))
    assert all(f"company {n}" in text for n in range(8)) and "skill number 44" in text and "certificate 5" in text
    assert render_docx(document, template, None)


def test_there_are_more_than_20_designs_and_a_europass(client):
    designs = client.get("/api/v1/templates").json()
    assert len(designs) >= 21 and {"classic", "modern", "europass"} <= {d["id"] for d in designs}
    assert next(d for d in designs if d["id"] == "europass")["group"] == "Europass"


def test_photo_is_cropped_turned_and_loses_hidden_data():
    exif = Image.Exif()
    exif[0x0112], exif[0x010F] = 6, "SecretCamera"  # turned on its side, and a camera name
    result = passport_photo(picture((900, 600), "JPEG", exif=exif))
    photo = Image.open(io.BytesIO(result))
    assert photo.size == (413, 531) and not photo.getexif() and b"SecretCamera" not in result


def test_photo_through_the_api(flow, cv_file):
    flow.start(cv=cv_file)
    flow.answer(action="finish")
    assert flow.call("GET", "/photo").status_code == 204
    assert flow.call("PUT", "/photo", files={"photo_file": ("me.png", picture())}).status_code == 204
    flow.call("POST", "/generate")
    assert flow.call("GET", "/photo").content[:2] == b"\xff\xd8"

    def images(query: str) -> int:
        return sum(len(p.images) for p in PdfReader(io.BytesIO(flow.call("GET", f"/files/pdf?template=europass{query}").content)).pages)

    assert images("") == 1 and images("&photo=false") == 0
    preview = flow.call("GET", "/preview?template=atlas")
    assert preview.status_code == 200 and preview.content[:4] == b"\x89PNG"
    assert flow.call("GET", "/preview?template=unknown").status_code == 422
    assert flow.client.get(f"/api/v1/sessions/{flow.id}/photo").status_code == 404  # no token, no photo
    assert flow.call("DELETE", "/photo").status_code == 204 and images("") == 0


@pytest.mark.parametrize(("content", "status"), [(b"not a picture", 415), (b"", 400), (picture((60, 60)), 400), (picture()[:200], 415), (b"0" * (8 * 1024 * 1024 + 1), 413)], ids=["text", "empty", "tiny", "broken", "huge"])
def test_unusable_photos_are_refused(flow, content, status):
    flow.start()
    assert flow.call("PUT", "/photo", files={"photo_file": ("me.png", content)}).status_code == status


def test_deleting_the_session_deletes_the_photo(flow, settings):
    import sqlite3

    flow.start()
    flow.call("PUT", "/photo", files={"photo_file": ("me.png", picture())})
    with sqlite3.connect(settings.sqlite_path) as database:
        assert database.execute("SELECT COUNT(*) FROM photos").fetchone()[0] == 1
        flow.call("DELETE")
        assert database.execute("SELECT COUNT(*) FROM photos").fetchone()[0] == 0
