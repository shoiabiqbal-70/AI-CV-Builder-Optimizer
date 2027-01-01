"""Make docs/Project_Plan.pdf, the project plan as it was carried out. Run: python -m scripts.make_project_plan"""

from itertools import pairwise
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import CondPageBreak, Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Table, TableStyle

from app.rendering.fonts import register_fonts

AUTHOR = "Shoaib Iqbal"
TARGET = Path(__file__).parent.parent / "docs" / "Project_Plan.pdf"
ACCENT, SOFT, LINE, TINT = HexColor("#5b2bb5"), HexColor("#555566"), HexColor("#d5d0e4"), HexColor("#f3effb")
WIDTH = A4[0] - 36 * mm
REGULAR, BOLD = register_fonts("sans")

BODY = ParagraphStyle("body", fontName=REGULAR, fontSize=9.4, leading=13.4, spaceAfter=5)
CELL = ParagraphStyle("cell", BODY, fontSize=8.3, leading=11, spaceAfter=0)
HEAD = ParagraphStyle("head", CELL, fontName=BOLD, textColor=white)
H1 = ParagraphStyle("h1", fontName=BOLD, fontSize=15, leading=19, textColor=ACCENT, spaceBefore=12, spaceAfter=6, keepWithNext=1)
BULLET = ParagraphStyle("bullet", BODY, leftIndent=12, bulletIndent=2, spaceAfter=2.5)


def bold(text: str) -> str:
    """Mark text as bold with the real bold font."""
    return f'<font name="{BOLD}">{text}</font>'


def table(head: list[str], rows: list[list[str]], shares: list[float]) -> Table:
    """A table with a colored first row. `shares` are the column widths, adding up to 1."""
    cells = [[Paragraph(t, HEAD) for t in head]] + [[Paragraph(t, CELL) for t in row] for row in rows]
    made = Table(cells, [WIDTH * s for s in shares], repeatRows=1, spaceAfter=8, spaceBefore=3)
    rules = [("BACKGROUND", (0, 0), (-1, 0), ACCENT), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, TINT]), ("GRID", (0, 0), (-1, -1), 0.4, LINE)]
    made.setStyle(TableStyle([*rules, ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return made


def bullets(*texts: str) -> list[Flowable]:
    """Bullet points."""
    return [Paragraph(t, BULLET, bulletText="•") for t in texts]


def diagram() -> Drawing:
    """The path from input to finished CV."""
    art = Drawing(WIDTH, 232)

    def box(x: float, y: float, w: float, title: str, note: str, fill: str = "#ffffff", h: float = 34) -> None:
        art.add(Rect(x, y, w, h, rx=5, ry=5, fillColor=HexColor(fill), strokeColor=ACCENT, strokeWidth=0.9))
        art.add(String(x + w / 2, y + h / 2 + 3, title, fontName=BOLD, fontSize=8.2, textAnchor="middle"))
        art.add(String(x + w / 2, y + h / 2 - 9, note, fontName=REGULAR, fontSize=6.8, textAnchor="middle", fillColor=SOFT))

    def arrow(*points: tuple[float, float]) -> None:
        for (x1, y1), (x2, y2) in pairwise(points):
            art.add(Line(x1, y1, x2, y2, strokeColor=SOFT, strokeWidth=1))
        (x1, y1), (x, y) = points[-2:]
        if x1 == x:
            d = -1 if y < y1 else 1
            tip = [x, y, x - 3, y - 5 * d, x + 3, y - 5 * d]
        else:
            d = 1 if x > x1 else -1
            tip = [x, y, x - 5 * d, y - 3, x - 5 * d, y + 3]
        art.add(Polygon(tip, fillColor=SOFT, strokeColor=SOFT))

    def label(x: float, y: float, text: str) -> None:
        art.add(String(x, y, text, fontName=REGULAR, fontSize=6.8, textAnchor="middle", fillColor=SOFT))

    w, gap = 108, (WIDTH - 4 * 108) / 3
    col = [i * (w + gap) for i in range(4)]
    top, middle, low = 186, 105, 22
    box(col[0], middle + 40, w, "Input and router", "CV attached? Path B, else A", "#efe8fb")
    box(col[1], top, w, "1. Job Analyst", "both paths")
    box(col[1], middle, w, "2. CV Parser", "Path B, runs in parallel")
    box(col[2], middle + 40, w, "3. Interviewer", "max. 12 (A) or 5 (B) questions")
    box(col[3], middle + 40, w, "User checks facts", "pause: edit and confirm", "#fff6d6")
    box(col[3], low, w, "4. Writer", "facts only, cites each one")
    box(col[2], low, w, "5. Fact-Checker", "code rules, then a 2nd model", "#e3f4ea")
    box(col[1], low, w, "Finish (code)", "delete, score, change log", "#efe8fb")
    box(col[0], low, w, "Output", "preview, PDF, DOCX", "#efe8fb")
    y = middle + 57
    split = col[0] + w + gap / 2
    arrow((col[0] + w, y), (split, y), (split, top + 17), (col[1], top + 17))
    arrow((split, y), (split, middle + 17), (col[1], middle + 17))
    join = col[2] - gap / 2
    arrow((col[1] + w, top + 17), (join, top + 17), (join, y), (col[2], y))
    arrow((col[1] + w, middle + 17), (join, middle + 17), (join, y), (col[2], y))
    arrow((col[2] + w, y), (col[3], y))
    arrow((col[3] + w / 2, middle + 40), (col[3] + w / 2, low + 34))
    arrow((col[3], low + 22), (col[2] + w, low + 22))
    arrow((col[2] + w, low + 10), (col[3], low + 10))
    arrow((col[2], low + 17), (col[1] + w, low + 17))
    arrow((col[1], low + 17), (col[0] + w, low + 17))
    label(col[2] + w / 2 + 62, low - 11, "rejected lines go back to the Writer, 2 times at most")
    return art


def content() -> list[Flowable]:
    """The whole document."""
    title = ParagraphStyle("title", fontName=BOLD, fontSize=25, leading=31, textColor=ACCENT)
    p = lambda text: Paragraph(text, BODY)
    h = lambda text: Paragraph(text, H1)
    facts = [
        ["Student", AUTHOR],
        ["Project", "Portfolio 02: AI CV Builder &amp; Optimizer. The app is called Proovita."],
        ["Instructor", "Osama Izhar"],
        ["Submission", "5 January 2027"],
        ["Live app", '<link href="https://proovita.onrender.com" color="#5b2bb5">https://proovita.onrender.com</link>'],
        ["Code", '<link href="https://github.com/shoiabiqbal-70/AI-CV-Builder-Optimizer" color="#5b2bb5">https://github.com/shoiabiqbal-70/AI-CV-Builder-Optimizer</link>'],
        ["Status", "1 January 2027"],
    ]
    card = Table([[Paragraph(bold(a), CELL), Paragraph(b, CELL)] for a, b in facts], [WIDTH * 0.18, WIDTH * 0.82], spaceBefore=8, spaceAfter=10)
    card.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TINT), ("BOX", (0, 0), (-1, -1), 0.8, LINE), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return [
        Paragraph("Project Plan and Implementation", title),
        Paragraph(f"AI CV Builder &amp; Optimizer, by {AUTHOR}", ParagraphStyle("sub", BODY, fontSize=12, leading=17, textColor=SOFT)),
        card,
        p(
            "This document describes the plan as it was carried out: the goal, the design, each phase with its result, how the work was tested, and what is still open. "
            "The dates and branches come from the Git history. The reasons behind each decision are in DESIGN.md and the full results in EVAL.md. "
            "The project was built with the help of an AI assistant; docs/AI_USAGE.md says how."
        ),
        h("1. Goal"),
        p("A person has found a job and needs a CV for exactly that job. The app gives them one in two ways:"),
        *bullets(
            f"{bold('Path A, build from scratch:')} paste the job post, answer up to 12 questions, check the facts, download the CV.",
            f"{bold('Path B, improve a CV:')} upload a CV and the job post, see the gaps, answer up to 5 questions, and get a new CV with a list of changes and the ATS score before and after.",
        ),
        p(
            f"{bold('The golden rule: never invent.')} The app may reword, reorder and shorten what the user said. It must never add an employer, title, date, degree, skill or number. "
            "This rule decided most of the design."
        ),
        h("2. System design"),
        diagram(),
        p("Five agents do the work that needs language understanding. Everything with one right answer, such as limits, scoring and files, is plain code."),
        table(
            ["Agent", "Job", "Result it passes on", "Stops when"],
            [
                ["1. Job Analyst", "Reads must-haves, nice-to-haves and keywords from the job post", "JobProfile", "One valid answer, one repair try"],
                ["2. CV Parser", "Copies facts out of the CV with the exact words that prove them", "Findings, checked into a CandidateProfile", "Each fact is proven or dropped"],
                ["3. Interviewer", "Finds the gaps, asks questions, records answers", "GapAnalysis, new facts", "Nothing is open, or the question limit"],
                ["4. Writer", "Writes the CV; every line names its facts", "CVDraft", "One draft and 2 rewrites at most"],
                ["5. Fact-Checker", "Accepts or rejects every line, without seeing the Writer's reasons", "Verdicts", "Every line has a verdict"],
            ],
            [0.16, 0.38, 0.23, 0.23],
        ),
        p(f"{bold('How invention is prevented,')} in five layers:"),
        *bullets(
            "A finding becomes a fact only if code finds it in the user's own words.",
            "The Writer never writes employers, titles, dates or degrees. Code copies them.",
            "Code rejects a line with an unknown number, an unknown skill or a fact from another job.",
            "A second model checks the meaning, for example that \"helped\" did not become \"led\".",
            "What is still unsupported after two rewrites is deleted.",
        ),
        h("3. How each path runs"),
        table(
            ["Step", "Path A: build from scratch", "Path B: improve a CV"],
            [
                ["1. Input", "The user pastes a job post, or gives a link to it", "The same, plus a CV as PDF, DOCX, TXT or MD"],
                ["2. Check", "Is it really a job post? Is the length fine?", "Also file type, size and readable text; hidden text is ignored"],
                ["3. Read", "The Job Analyst reads the job post", "The CV Parser reads the CV at the same time"],
                ["4. Plan", "Work history first, then must-haves, education and results", "Gap list and first ATS score; only plausible gaps are asked"],
                ["5. Interview", "Up to 12 questions, one follow-up for a vague answer", "Up to 5 questions; \"I don't have it\" is accepted"],
                ["6. Review", "The user edits facts, adds or removes sections, and confirms", "The same"],
                ["7. Write and check", "Writer, then Fact-Checker, with 2 rewrites at most", "The same"],
                ["8. Result", "Preview, ATS report, PDF, DOCX, text and JSON", "Also the second ATS score and the list of changes"],
            ],
            [0.18, 0.41, 0.41],
        ),
        p("If the AI model fails in the middle, the answers are already saved and the user continues from the same step."),
        h("4. Tools"),
        table(
            ["Part", "Choice", "Main reason"],
            [
                ["Agents and flow", "LangGraph", "Can pause for the user's answer and continue later"],
                ["AI models", "Gemini 3.1 Flash-Lite and 3.5 Flash-Lite", "Free within a daily limit; the Fact-Checker gets the stronger one"],
                ["API", "FastAPI and Pydantic", "Every agent's output is validated; Swagger pages come for free"],
                ["Web page", "React with Vite", "Chat, review and preview need a live page"],
                ["Files", "pdfplumber, python-docx, ReportLab", "Real text, and no extra programs on a small server"],
                ["Storage", "SQLite on a computer, Neon Postgres online", "The free server loses its disk when it sleeps"],
                ["Hosting", "Render with Docker", "Free public address"],
                ["Monitoring", "Own metrics page and Langfuse", "Time, tokens, cost and errors for each agent, without CV text"],
            ],
            [0.18, 0.36, 0.46],
        ),
        KeepTogether([
            h("5. Project structure"),
            table(
                ["Folder or file", "What it holds"],
                [
                    ["app/agents, app/prompts", "One module for each agent, and its prompt in a separate file with a version"],
                    ["app/graph.py", "The flow between the agents, the pauses and the limits"],
                    ["app/parsing, app/guardrails.py", "Reading files and links; checks of input and output"],
                    ["app/rendering, app/scoring", "CV designs and files; ATS score and list of changes"],
                    ["app/api, app/services, app/storage", "Routes without business logic; session logic; database"],
                    ["frontend", "The React page"],
                    ["evals, tests, notebooks", "Evaluation, automatic tests, one notebook for each agent and one for the full flow"],
                    ["docs, samples", "Evidence, study notes, AI usage; finished sample CVs"],
                ],
                [0.36, 0.64],
            ),
        ]),
        h("6. Phases"),
        p("Each phase was built on its own branch and then merged into main. The main version was finished first; real use and measurement then showed what to improve."),
        table(
            ["Phase", "Date", "What was done", "Branches"],
            [
                ["1. Foundation", "25 Dec", "Settings, data models, AI client with retries, fake model for tests, reading PDF and DOCX", "feature/setup, feature/parsing"],
                ["2. Agents", "25 Dec", "Job Analyst, CV Parser, Interviewer, Writer and Fact-Checker, each with its prompt; notebooks and study notes", "feature/jd-analyzer, cv-parser, interview, writer, fact-checker"],
                ["3. Flow and files", "25 Dec", "LangGraph flow with pauses and limits, CV document, PDF and DOCX, score, change log, cover letter", "feature/graph, rendering, cover-letter"],
                ["4. API and page", "25 Dec", "Routes, sessions, error codes, limits, React page for both paths", "feature/api, feature/frontend"],
                ["5. Evaluation code", "25 Dec", "15 invented candidates, simulated user, judge, single-agent baseline, one command", "feature/evals"],
                ["6. Online", "25 to 27 Dec", "Docker, Render, Neon database, Langfuse, automatic tests on GitHub", "feature/deployment"],
                ["7. Proovita", "26 Dec", "Name and new look, 27 designs, Europass, photo, interview questions, LinkedIn texts, free Gemini key", "feature/proovita, clickable-steps, free-gemini"],
                ["8. Safety and quality", "26 to 27 Dec", "More attack wordings, edge cases, TXT and MD files, type hints, cost per CV", "fix/stronger-guardrails, feature/text-cvs-edge-tests, chore/quality-and-notes"],
                ["9. Measure and fix", "27 to 30 Dec", "Real evaluations, reading the finished CVs, fixing lost answers and overstated lines, final run of 45", "docs/real-results, fix/lost-answers"],
                ["10. Accounts and links", "29 to 30 Dec", "Optional login with JWT, job post from a link", "feature/login-and-job-link"],
                ["11. Last improvements", "31 Dec", "A different start date given alone is questioned; 16 CV sections to add or remove", "fix/start-date-alone, feature/cv-sections"],
            ],
            [0.17, 0.12, 0.43, 0.28],
        ),
        h("7. Requirements of the brief"),
        table(
            ["Requirement", "How it is met", "Where to look"],
            [
                ["Multi-agent system", "Five agents, one of them an independent Fact-Checker", "app/agents, app/graph.py"],
                ["Both paths, chosen by the input", "One router: with a CV it is Path B", "app/graph.py"],
                ["Pause and continue", "LangGraph interrupt with a saved state", "app/graph.py, app/storage"],
                ["Limits on every loop", "12 or 5 questions, 1 follow-up, 2 rewrites", "app/agents/interview_policy.py"],
                ["Every line traceable", "Lines keep the ids of their facts; the page shows the user's words", "app/rendering/document.py"],
                ["PDF and editable DOCX", "Both are made from the same document", "app/rendering"],
                ["Score before and after, change log", "Plain code, so the same CV always gets the same score", "app/scoring"],
                ["Guardrails", "Checks of input, output and uploads; contact details hidden from the AI", "app/guardrails.py"],
                ["Error codes and API pages", "One error format, with examples in Swagger", "app/errors.py, /docs"],
                ["Tests", "493 automatic tests, all passing", "tests, docs/evidence"],
                ["Evaluation", "15 cases in 3 configurations, one command", "evals, EVAL.md"],
                ["Online, with monitoring", "Render, metrics page, Langfuse", "README.md, docs/evidence"],
                ["Notebooks, samples, AI usage", "6 notebooks, 6 sample CVs, prompts and chat history", "notebooks, samples, docs/AI_USAGE.md"],
            ],
            [0.27, 0.43, 0.30],
        ),
        p(f"{bold('Bonus features:')} login with JWT, cover letter agent, React page, 27 designs with a list of changes, CVs as TXT or MD, job post from a link, and tested edge cases. A demo video was not made."),
        h("8. Testing and results"),
        table(
            ["Level", "What is tested"],
            [
                ["Units", "Matching, scoring, evidence rules, dates, attack patterns"],
                ["Fact-Checker", "Nine kinds of planted lies, and a Writer that lies every time"],
                ["API", "Both paths, every error code, restart, timeout, several users at once, other users' CVs"],
                ["Files", "All 27 designs as PDF and Word, with every section and with very long CVs"],
                ["Screens", "Both paths, the review page and the results in a browser, on desktop and phone"],
                ["Real quality", "15 cases with the real model, a judge, and two other designs to compare"],
            ],
            [0.2, 0.8],
        ),
        CondPageBreak(75 * mm),
        p("The automatic tests use a fake model, so they are free and always give the same result. The quality was measured with the real model on 30 December, with 15 invented candidates for each design:"),
        table(
            ["Measured", "Five agents", "One agent", "Without Fact-Checker"],
            [
                [bold("Unsupported lines"), bold("0 of 220"), "7 of 159 (4.4%)", "14 of 226 (6.2%)"],
                ["Expected facts found in the interview", "50 of 50", "35 of 50", "50 of 50"],
                ["Original jobs, dates and degrees kept", "100%", "77.9%", "100%"],
                ["ATS score, Path A / Path B", "62 / 68", "58 / 63", "65 / 71"],
                ["Cost of one CV", "$0.0105", "$0.0034", "$0.0071"],
            ],
            [0.37, 0.21, 0.21, 0.21],
        ),
        p(
            f"{bold('Conclusion:')} five agents cost more and are slower, but they win on the rule that matters most. "
            "Zero is the measured number. The AI assistant then read all 15 CVs line by line and found 2 lines that say slightly more than is true, so the honest rate is about 0.9%. "
            "The date check for a single date and the new CV sections came after this run, so its numbers do not cover them."
        ),
        h("9. Problems found and solved"),
        table(
            ["Problem", "What was changed"],
            [
                ["The AI model was overloaded, and the cover letter failed", "Waiting, retries and a second model; progress is saved"],
                ["The model skipped facts in an answer", "Code looks for skills and dates that were left out"],
                ["Lines promised more than the facts, such as \"proficient\"", "A code rule rejects such words unless the user said them"],
                ["Two different start years for one job", "The user is asked which one is right"],
                ["17 of 19 new attack sentences were not recognised", "Wider patterns, and honest sentences added to the tests"],
                ["A conference talk was turned into work experience", "Awards, conferences and similar sections are copied word for word, and the Writer does not see them"],
            ],
            [0.45, 0.55],
        ),
        h("10. Risks and limits"),
        *bullets(
            "A small exaggeration in wording can still pass the Fact-Checker.",
            "The free Gemini key has a daily limit, and the free server needs about a minute to wake up.",
            "Fifteen test cases are few. The Writer, the Fact-Checker and the judge come from one company and may share mistakes.",
            "Forgotten passwords cannot be reset, because the app sends no emails.",
        ),
        CondPageBreak(60 * mm),
        p("The newest version was tested online on 1 January 2027: both paths, the new sections, and PDF and DOCX."),
        h("11. Still open before submission"),
        table(
            ["Task", "Who"],
            [
                ["Known gap: a person labelled 7 claims for the check of the judge, and the brief asks for 10. EVAL.md says so", "Left as it is"],
                ["Optional: a screenshot of the Langfuse dashboard; the app's own monitoring page is already in the evidence", AUTHOR],
                ["Submit the GitHub link and the online address by 5 January 2027", AUTHOR],
            ],
            [0.72, 0.28],
        ),
    ]


def footer(canvas: Canvas, file: SimpleDocTemplate) -> None:
    """The name and page number on every page."""
    canvas.setFont(REGULAR, 7.5)
    canvas.setFillColor(SOFT)
    canvas.drawString(18 * mm, 10 * mm, f"{AUTHOR} · Portfolio 02 · AI CV Builder & Optimizer")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {file.page}")


def main() -> None:
    """Write the PDF."""
    file = SimpleDocTemplate(str(TARGET), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm, title="Project Plan and Implementation: AI CV Builder & Optimizer", author=AUTHOR)
    file.build(content(), onFirstPage=footer, onLaterPages=footer)
    print(f"Saved {TARGET}")


if __name__ == "__main__":
    main()
