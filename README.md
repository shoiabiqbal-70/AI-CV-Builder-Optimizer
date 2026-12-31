# Proovita

**The CV that proves every line.** An AI CV builder and optimizer: a multi-agent system that writes a CV from scratch, or tailors an existing one to a specific job description, without inventing a single fact.

**Author:** Shoaib Iqbal
**Live service:** <https://proovita.onrender.com> (free server: the first visit can take about a minute while it wakes up)

- **Build from scratch (Path A):** paste a job description, answer up to 12 questions, check the facts, download the CV.
- **Improve a CV (Path B):** upload a CV (PDF, DOCX, TXT or MD) and a job description, see the gaps, answer up to 5 questions, and get a new CV with a change log and the ATS score before and after.

## How it works

```mermaid
flowchart TD
    IN([Job description, with or without a CV]) --> R{Router: is a CV attached?}
    R -- "no: Path A" --> JA
    R -- "yes: Path B, both run in parallel" --> JA & CP
    JA["1. Job Analyst<br/>job text → JobProfile"] --> PL
    CP["2. CV Parser<br/>CV text → facts with sources"] --> PL
    PL["3. Interviewer<br/>finds the gaps and plans questions"] --> Q{"Anything open and<br/>questions left?"}
    Q -- yes --> ASK["3. Interviewer<br/>asks one question"]
    ASK --> W1[/"PAUSE: user answers"/]
    W1 --> REC["3. Interviewer<br/>stores facts from the answer"]
    REC --> Q
    Q -- "no. STOP: complete, or 12 (A) / 5 (B) questions" --> RV[/"PAUSE: user edits and confirms facts"/]
    RV --> WR["4. Writer<br/>drafts lines, each citing facts"]
    WR --> FC["5. Fact-Checker<br/>code rules, then a second model"]
    FC -- "rejected claims, and fewer than 2 rewrites" --> WR
    FC -- "STOP: all supported, or 2 rewrites used" --> FIN["Code: delete unsupported claims,<br/>score, change log"]
    FIN --> OUT([Preview, PDF, DOCX])
    OUT -. "optional" .-> CL["Cover Letter Writer (bonus)<br/>checked by the Fact-Checker, 2 rewrites at most"]
    OUT -. "optional" .-> IC["Interview Coach and Outreach Writer<br/>unsupported claims are deleted"]
```

| Agent | Responsibility | Stops when |
|---|---|---|
| Job Analyst | Reads the job post into must-haves, nice-to-haves and keywords | One valid answer, with one repair try |
| CV Parser | Copies facts out of a CV, each with the words that prove it | Every item is proven or dropped |
| Interviewer | Compares the job with the facts, asks questions, records answers | Nothing is open, or the question limit is reached |
| Writer | Writes the CV from confirmed facts only | One draft, then 2 rewrites at most |
| Fact-Checker | Accepts or rejects every claim, independently of the Writer | Every claim has a verdict |
| Cover Letter Writer (bonus) | Writes a letter from the same facts | Approved, or 2 rewrites used |
| Interview Coach | Predicts questions and suggests talking points from the facts | One draft; rejected points are deleted |
| Outreach Writer | Writes a LinkedIn headline, an About text and a recruiter message | One draft; rejected sentences are deleted |

The project plan is in [docs/Project_Plan.pdf](docs/Project_Plan.pdf). The reasons behind this design are in [DESIGN.md](DESIGN.md). The measured results are in [EVAL.md](EVAL.md).

## Run it on your computer

You need Python 3.12, Node.js 22 and an API key from Google Gemini (a free key works) or DeepSeek.

```bash
# 1. Python packages (on macOS or Linux, use: source .venv/bin/activate)
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt

# 2. Settings: copy the example, then write your key after LLM_API_KEY=
copy .env.example .env

# 3. Build the web page
cd frontend
npm install
npm run build
cd ..

# 4. Start, then open http://127.0.0.1:8000
python -m uvicorn app.main:app --reload
```

The API documentation is at <http://127.0.0.1:8000/docs>. In Swagger UI, start with `POST /sessions`, then copy `session_id` and `token` into the other requests.

To try the screens without a key, set `LLM_PROVIDER=fake`. The fake model follows simple rules, so do not judge the quality by it. Add `FAKE_PLANT_FABRICATION=true` to watch the Fact-Checker reject a planted lie.

## Designs and photo

There are 27 designs: 18 one-column designs for application software, 8 two-column designs and a Europass layout. Choose one beside the finished CV. A passport-size photo is optional and is never sent to the AI model.

After changing `app/rendering/templates.py`, run `python -m scripts.make_template_previews` and build the web page again.

## After the CV is written

- **Edit any line.** The change is scored again and marked, because the Fact-Checker has not seen it. A number or skill that is not in your facts gives a warning.
- **Change your facts** and generate again.
- **Pick any color** for any design. A color that is too light to read is darkened.
- **Download** PDF, Word, plain text for application forms, or [JSON Resume](https://jsonresume.org) for other tools. The cover letter comes as PDF or Word in the same design.
- **Interview coach** and **LinkedIn and recruiter texts**.
- **16 CV sections** can be added, removed or turned off on the review screen: summary, technical skills, soft skills, work experience, projects, education, certificates, courses, awards, publications, conferences, memberships, volunteering, languages (European levels A1 to C2), interests and references. Personal information such as a driving licence is optional.

## Job post from a link

Paste the address of a job post and choose **Get the text**. The text appears in the form, so you can check it before you start. Sites that need a sign-in, such as LinkedIn, usually cannot be read: paste the text there instead.

## Accounts

An account is optional. With one, your CVs are kept for 30 days instead of 24 hours, and you can open them on any device. A CV in an account opens only for its owner. Passwords are stored as salted scrypt hashes, and signing in returns a JWT that is valid for 7 days. A forgotten password cannot be reset, because the app sends no emails.

In Swagger UI, call `POST /account`, then paste the `access_token` under **Authorize**.

## Tests

```bash
python -m pytest -v
```

Tests use the fake model, so they are free and need no key. GitHub Actions runs them on every push.

## Evaluation

```bash
python -m evals.run          # 15 cases through 3 configurations; updates EVAL.md and samples/
python -m evals.agreement    # after you have labelled labels.csv
```

Try a small run first: `python -m evals.run --cases b1_strong_backend a1_strong_analyst`.

Every finished run is saved at once. If the provider stops answering, add `--resume` and the folder name from `evals/results/` to repeat only the failed runs. A full evaluation makes about 700 model calls, so a free Gemini key may need more than one day.

## Put it online

1. Create a free Postgres database at [Neon](https://neon.com) and copy its connection address.
2. In [Render](https://render.com), choose **New > Blueprint** and select this repository. `render.yaml` holds the settings.
3. Render invents a value for `JWT_SECRET`. If your service is older than this setting, add it under **Environment** and choose **Generate**. Without it, everyone is signed out when the server restarts. Enter `LLM_API_KEY`, `DATABASE_URL` and the two Langfuse values when Render asks. Never put them in a file here.
4. Open the address Render gives you, test both paths, and add the address at the top of this file.

## Settings

All settings are in [`app/config.py`](app/config.py), each with a comment. Any of them can be changed with an environment variable of the same name in capitals, such as `MAX_QUESTIONS_BUILD=10`.

## Project structure

```
app/
  main.py            start-up, errors, request ids        config.py      settings, models and prices
  graph.py           the workflow and its two loops        schemas.py     all data models
  guardrails.py      input, output and privacy checks      text_match.py  exact matching of skills and numbers
  api/               routes, session token, rate limits    services/      logic between routes and graph
  agents/            one module per agent                  prompts/       one versioned file per prompt
  parsing/           PDF, DOCX, TXT, MD reading            rendering/     PDF and DOCX writing
  scoring/           ATS score, match level, change log    storage/       database and saved state
  llm/               the AI client and the fake model      observability/ tracing and metrics
frontend/            React page
evals/               golden cases, simulated user, judges, baseline, results
tests/               unit, API and evaluation tests
notebooks/           each agent alone, then the full graph
samples/             generated CVs with their inputs
docs/                evidence, study notes, AI usage
```

## Privacy

Name, email, phone and links are taken out of a CV by code before any text reaches an AI model. Logs and traces hold times, tokens and costs, never CV text. A session is deleted when the user asks, or when the first new session starts after its 24 hours are up (30 days for a CV in an account). An account holds only the email and a hash of the password, and deleting it deletes every CV in it. PDF and DOCX files are built on request and never stored.
