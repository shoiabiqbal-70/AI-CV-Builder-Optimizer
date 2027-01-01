# Design decisions

**Author:** Shoaib Iqbal

Every decision below says what was chosen, why, what was rejected and what it costs.

## 1. The idea that shapes everything

The brief grades "never invent" above all else. Asking a model politely not to invent is not enough, so the structure makes the worst inventions impossible and the rest hard:

1. **Facts need proof.** An agent's finding becomes a fact only if code finds it in the user's own words (`agents/evidence.py`).
2. **Locked fields.** The Writer returns job ids, never employers, titles, dates or degrees. Code copies those from the profile (`rendering/document.py`).
3. **Exact rules.** Code rejects a line that cites no fact, cites another job's fact, or holds a number or known skill that its facts do not contain. A sentence such as "I have never used Kubernetes" does not count as proof of the skill. The other way round, code adds a skill the job asks for when a fact shows it and the Writer forgot it.
4. **An independent reader.** A second, stronger model checks the meaning of what is left.
5. **A safe ending.** Whatever is still unsupported after two rewrites is deleted by code. The rewrite loop cannot end with a claim that was rejected.

**Remaining risk:** layers 3 and 4 can miss a small exaggeration in wording, such as "helped" becoming "supported". The evaluation measures how often this happens.

## 2. Agent design

### Why five agents

| Question | Answer |
|---|---|
| Why not fewer? | The Writer and the Fact-Checker must be separate, because a model tends to approve its own text. The Job Analyst and CV Parser are separate so they can run at the same time. The Interviewer works over many turns, unlike the others. |
| Why not more? | Gap analysis and interviewing are one decision: what is missing, and is it worth asking? Splitting them adds a handover without adding a skill. |
| What is not an agent? | Routing, interview limits, ATS scoring, the change log and file export. Each has one right answer, so code is cheaper, faster and repeatable. |

### Designs that were rejected

| Design | Why it was rejected |
|---|---|
| One agent with tools | It checks its own work, and one long prompt holds every rule. It is built as the baseline in the evaluation, so the numbers can prove this wrong. |
| Two agents, Writer and Checker | It meets the minimum, but parsing, interviewing and writing would share one prompt and one failure would be hard to trace. |
| Supervisor that picks the next agent | The order is known in advance. A supervisor adds a model call per step and can choose wrongly. |
| Agents that debate | More tokens and time, and no clear point at which to stop. |

The evidence is the comparison in [EVAL.md](EVAL.md), with 15 cases for each design. The single agent printed 7 unsupported claims of 159, six of them job titles the person never had. The five agents printed 0 of 220 by the same measurement, and reading their CVs by hand found 2 overstated lines (0.9%). The single agent also lost 23 of the 38 jobs, dates and degrees of a six-page CV, while the five agents kept all of them. In return it costs a third ($0.0034 against $0.0105 for each CV) and is much faster. We accept the higher cost, because one false job title can cost a person the job.

### Each agent

Agents call no tools. This is deliberate: an agent without tools cannot be tricked by a CV into doing anything except returning a wrong answer, and that answer is then checked.

**1. Job Analyst** (`agents/job_analyst.py`)
- Role: turn a job post into a `JobProfile`. Must-have versus nice-to-have is a matter of reading, so it is an agent.
- Input: job text. Output: `JobProfile`. Model: fast, because it is extraction.
- Code afterwards: removes repeats and drops keywords that the post does not contain.
- Hands over to the Interviewer. Stops after one valid answer.

**2. CV Parser** (`agents/cv_parser.py`)
- Role: copy facts out of a CV. CV layouts and headings vary too much for fixed rules.
- Input: CV text without contact details. Output: `Findings`, which code turns into a `CandidateProfile`. Model: fast.
- Every fact keeps its CV section and exact quote. Items that cannot be proven are dropped and listed for the user.
- Runs beside the Job Analyst. Stops after one valid answer.

**3. Interviewer** (`agents/interviewer.py`, `agents/interview_policy.py`)
- Role: compare the job with the facts, word questions and read answers. Understanding a vague or indirect answer needs a model.
- Input: both profiles and the last answer. Output: `GapAnalysis`, `Question`, `AnswerFindings`. Model: fast, because the user is waiting.
- The agent does not decide when to stop. `interview_policy.py` does, in plain code.

**4. Writer** (`agents/writer.py`)
- Role: write for one job. This is a language task.
- Input: `JobProfile` and confirmed facts without contact details. Output: `CVDraft`, where every line has `fact_ids` and a reason. Model: fast, since the facts are already short and organised.
- Hands over to the Fact-Checker. Called at most three times.

**5. Fact-Checker** (`agents/fact_checker.py`)
- Role: accept or reject every claim. Rules catch wrong numbers and skills; a model is needed to see that "led" is more than "helped".
- Input: each claim beside its cited facts, and nothing else. It is not shown the job or the Writer's reasons, so it cannot be swayed by what the job wants. Output: one `Verdict` per claim. Model: strong.
- A claim without a clear yes is rejected.

**Cover Letter Writer** (bonus, `agents/cover_letter.py`): runs only when asked, uses the same facts, and every sentence goes through the same Fact-Checker.

**Interview Coach and Outreach Writer** (`agents/coach.py`): also run only when asked, and also cite facts. They get one draft, and code deletes what the Fact-Checker rejects. A rewrite loop is not worth its cost here, because a missing talking point does no harm. Questions about a gap never get talking points, so the coach cannot suggest claiming a skill the user lacks.

## 3. Orchestration

**Chosen:** LangGraph, with a sequential graph, a router at the start, one parallel step and two limited loops.

**Why:** `interrupt` pauses the graph for the user, and a checkpointer saves the state after every step. A session therefore survives a restart, and a failed step can be retried without losing answers.

**State:** one `CVState` dictionary in `graph.py`. Agents pass Pydantic models, stored as plain dictionaries, so saved state can only be read back as data and never as code. The two parallel agents write different keys. Events are the one shared key, and a reducer appends them.

**Rejected:** CrewAI and AutoGen centre on conversations between agents, and pausing at an exact step is less direct. n8n is harder to unit-test and to review in Git. Own code would mean rebuilding pause, resume and storage.

**Trade-off:** LangGraph is one more library to learn, and it saves state after each step, which costs a few milliseconds.

| Loop | Limit | Enforced by |
|---|---|---|
| Interview | 12 questions (A), 5 (B) | `choose_next()` |
| Follow-ups | 1 per topic | `after_answer()` |
| Questions about related experience | 2 per interview | `after_answer()` |
| Missing skills asked one by one | 3, then one shared question | `_stop_asking_skill_by_skill()` |
| Off-topic replies | 1 nudge, then the topic is skipped | `after_answer()` |
| Writer and Fact-Checker | 2 rewrites | `after_check()` |
| Invalid model output | 1 repair | `HTTPLLMClient.complete()` |
| Network failures | 2 retries, 120 seconds each. A used-up daily limit stops at once | `HTTPLLMClient._call()` |
| Database connection | 2 retries, 10 seconds each. A query is stopped after 15 seconds | `Store._connect_postgres()` |
| Sending a trace to Langfuse | 1 retry, 5 seconds each, then it is dropped. It runs in the background, so the user does not wait | `LangfuseExporter.send()` |

The review screen can be saved many times, but each save needs a click, so it cannot run by itself.

## 4. Model for each agent

| Agent | Model | Quality | Speed and cost |
|---|---|---|---|
| Job Analyst, CV Parser, Interviewer, Writer, and the optional writers | `gemini-3.1-flash-lite` | Enough for extraction and short text | Fast, and free within the daily limit |
| Fact-Checker | `gemini-3.5-flash-lite` | The most heavily graded step gets the newer model, and never the one that wrote the text | Also free within its own daily limit |

- **Cost decided this.** The project runs on a free Gemini key. A free key gets 20 requests a day for the stronger `gemini-3.8-flash`, and one evaluation needs over 100 for that role.
- **Price** if billing were on (December 2026, per million tokens): 3.1 Flash-Lite $0.25 in and $1.50 out, 3.5 Flash-Lite $0.30 in and $2.50 out. The cost figures in the reports use these prices.
- **Context window:** one million tokens, far above our 15,000-character job posts and 10-page CVs.
- **Privacy:** contact details never reach the provider. The remaining CV text does, and Google may use text sent with a free key to improve its products. Only invented CVs are used in development and evaluation.
- **Reasoning effort** is low. The tasks are narrow, and thinking adds time to every question.
- **When a model is overloaded:** the client waits as long as the provider asks, up to 8 seconds. If the Fact-Checker's model still fails, the fast model takes over for five minutes, so the user gets a CV and not an error. The code checks stay the same. The evaluation switches this off, so its numbers belong to the models it names.
- **Rejected:** `gemini-3.8-flash`, because of the free limit. DeepSeek works by setting `LLM_PROVIDER=deepseek`, but it has to be paid for.
- **Trade-off:** a light Fact-Checker model may miss subtle exaggeration. The exact code rules do not depend on the model, and the evaluation measures what gets through. Writer, Fact-Checker and judge come from one company and may share blind spots, so the judge is also compared with labels made by a person.

`llm/client.py` calls the provider over plain HTTP. An SDK would add a dependency for a single request type.

## 5. Text extraction

**Chosen:** pdfplumber for PDF, python-docx for DOCX (`parsing/files.py`).

- **Two columns:** word positions are used to find an empty strip near the middle. The left column is then read before the right one. A full-width header above the columns is read first.
- **Tables:** the cells of each DOCX row are joined with " | ". PDF tables come out as lines.
- **TXT and Markdown:** formatting signs and hidden comments are removed. The length in pages is an estimate.
- **Scanned files:** fewer than 150 characters of text means a picture, so the file is refused with advice. OCR was rejected: it is heavy for a free server, and a misread date would become a false fact.
- **Hidden text:** white or tiny characters are ignored, because they are the usual way to hide instructions.
- **Real type:** decided by the first bytes, not by the name.

**Limits:** 5 MB, since a text CV is far smaller, and 10 pages, since the hardest brief case is 6.

**Rejected:** pypdf alone mixes columns. Sending the PDF to a vision model costs more and would send the user's photo and contact details to the provider.

**Trade-off:** three-column or very artistic layouts may be read in the wrong order. The review screen lets the user fix this.

### Job post from a link (bonus)

`POST /job-post` opens the page and returns its text. The user sees it in the form before anything starts, so a badly read page is noticed. Code looks first at the description that job sites write for search engines (schema.org `JobPosting`), because it has no menus in it, then at the visible text. No AI model is used.

A server that opens any address can be used to reach private systems. So every address, and the target of every redirect, is looked up first and must be public. The connection then goes to exactly the checked IP address. Only normal web ports are allowed, with limits for time, size and the number of redirects.

**Trade-off:** pages that need a sign-in or build their text with JavaScript cannot be read. A hidden browser could open some of them, but it would not fit into the free server, and many sites forbid it. The user is told to paste the text.

## 6. Interview strategy

- **What to ask.** Path A starts with work history, because every later answer needs a job to belong to. Then come must-haves, education, results and nice-to-haves. Path B asks only about missing must-haves that this person may plausibly have, and about dates the CV leaves out.
- **Vague answers** get one follow-up asking for a tool, a number or a date.
- **"I don't have it"** is accepted and stored. One question about related experience may follow, twice per interview at most.
- **Conflicting dates** are shown to the user, who picks one. The system never chooses.
- **Past jobs** are asked about in fixed words written by code. In the first full evaluation the model asked about the job being applied for, got "no", and the user's real job was lost.
- **Many "no" answers.** An answer such as "I have never used AWS or Linux" closes every skill it names. After three missing skills, the rest share one question, and Path A asks about the user's real tasks instead.
- **Enough information** means no open topic is left. A skill mentioned while answering something else closes its topic.
- **Limits:** 12 questions cover work history, six must-haves, education, results and extras. Five in Path B, because the CV already holds most facts.

**Rejected:** a fixed form asks everyone the same things. Letting the model decide when to stop could run forever.

## 7. ATS scoring

Code, not a model (`scoring/ats.py`). The same CV always gets the same score, and a hidden "rate this 100" cannot change it.

| Part | Points | Reason |
|---|---|---|
| Must-have skills | 45 | What ATS filters look for first |
| Nice-to-have skills | 15 | Helps, but does not decide |
| Other keywords | 10 | Recruiter searches |
| Standard sections | 15 | Software finds content by headings |
| Length | 10 | One or two pages is normal |
| Simple layout | 5 | Columns and tables confuse parsers |

If a job post has no nice-to-haves, for example, that part is left out and the rest is scaled to 100. Skills match as whole words, with a short list of safe synonyms.

**Is it fair?** Before and after use the same function. It counts only words in the CV, and the CV holds only true claims, so the score cannot rise through invention. It is our own estimate: real ATS products do not publish their formulas.

**Match level** is separate, because a tidy CV can score well for a poor match. It uses only must-haves: strong from 75%, partial from 50%, weak below that. A weak match is said plainly, with the missing skills.

## 8. CV template and export

**Chosen:** ReportLab for PDF and python-docx for DOCX, both from one `CVDocument`, so the content cannot differ.

**27 designs, one content.** `rendering/templates.py` describes each design as data (font, color, header, headings, layout). `pdf.py` and `docx.py` draw the parts it names, so a new design needs one new entry and no new drawing code.

| Group | Designs | Use |
|---|---:|---|
| ATS-safe | 18 | One column. For online application forms. |
| Designer | 8 | Timeline or sidebar. For sending to a person. |
| Europass | 1 | The European section names and order. Not an official Europass document, so it has no EU logo. |

**ATS-friendly because:** the ATS-safe designs have one column, standard headings and real text. Classic, the default, also has no tables or text boxes. The ATS score is measured on the content and assumes a one-column design.

**Photo:** optional and off until the user adds one. Pillow crops it to 35 x 45 mm and writes a new JPEG, which removes hidden data such as the place it was taken. It has its own table, because the checkpointer would copy it at every step. It is never sent to a model and is deleted with the session. The page advises against a photo for the UK, USA, Canada and Ireland.

**Preview:** the server turns the finished PDF into a picture, so the user sees exactly what will be downloaded. The gallery pictures come from `python -m scripts.make_template_previews` and show an invented person.

**Own color:** `recolor` replaces the accent and the panel tint. It darkens the color until text on white has a contrast of 4.5 to 1.

**Other formats:** plain text for application forms, and JSON Resume for other tools (`rendering/export.py`). The cover letter uses the font and color of the CV design (`rendering/letter.py`).

**Editing a finished line:** the user may write anything except protected details, because it is their CV. The line is marked as edited, and the exact rules warn about numbers and skills that are not in the facts. No model runs, so an edit is instant.

**Rejected:** WeasyPrint and LibreOffice need system packages and memory a free server lacks. Making the PDF from the DOCX would need LibreOffice too.

**Dates:** they are printed as the user wrote them. Only when a CV mixes styles, such as "March 2021" and "01/2019", does code print all of them as "Mar 2021". It never adds a month.

**Length:** if the CV passes two pages, code removes one bullet at a time from the job with the most, oldest first. No job is ever removed. The limit is measured on Classic. If another design needs more room, its text shrinks by up to 20%. A very full CV can still reach a third page in a two-column design, because nothing is cut silently.

**Trade-off:** sidebars look better to people, but some ATS software reads columns badly. The page says so beside the designs, and Classic stays the default.

## 9. State, sessions and deletion

- **Interview state:** LangGraph's checkpointer, in SQLite on a computer and in Postgres (Neon) online. Render's free disk is wiped when the server sleeps, and its free Postgres expires after 30 days.
- **Resume:** the page keeps the session id and token in the browser tab. `GET /sessions/{id}` returns the current screen.
- **Guests:** the session token is random and only its hash is stored. A wrong token gives 404, the same as an unknown session.
- **Accounts (bonus):** signing in returns a JWT, signed with HS256 and valid for 7 days. A session in an account opens only with its owner's JWT, and its session token stops working. Someone else's session gives 404. A guest who signs in keeps the CV they are working on.
- **Passwords:** scrypt with a random salt for each one (N=2^14, r=8, p=5, which OWASP recommends and which fits into the free server's 512 MB). A wrong email and a wrong password give the same answer in about the same time. Ten tries in 15 minutes, counted per address and per email.
- **Trade-off, login is optional:** a visitor can try the app at once, which suits a CV that is needed one time. The price is two kinds of access to test.
- **Trade-off, JWT in the browser's local storage:** simple, and safe from requests forged by other sites. A script injected into the page could read it, so the page loads no scripts from other sites and React escapes all text. A single token cannot be cancelled before it ends; deleting the account does cancel it.
- **After a failure:** the answer is already saved. The next request continues from the failed step, so nothing is stored twice.
- **Deletion:** `DELETE` removes the state, the photo and the session. Sessions expire after 24 hours, or after 30 days in an account, and are removed when the next session starts. Metrics stay, without a link to the session.

## 10. Prompt design

- Prompts are files with a version number. `config.py` chooses the version.
- Our rules go in the system message. User text goes in the user message, inside tags that are described as data.
- Each prompt gives a pair of examples where models tend to slip, such as "helped" versus "led".
- The Writer is told to leave a requirement out when the profile does not show it.
- Lines that give orders to the AI are removed from job posts and CVs before any call. In the chat, such a message never reaches a model.
- **Trade-off:** the pattern list will not catch every attack. We tested it with 19 new attack sentences and it missed 17, so we widened it, and we added honest sentences to the tests so that it does not refuse those. The later layers do not rely on it: a successful injection still has to pass the evidence check and the Fact-Checker.

## 11. API

All routes are under `/api/v1`. Bodies are JSON, except the first request, which carries files as `multipart/form-data`.

| Route | Purpose | Codes |
|---|---|---|
| `POST /job-post` | Read a job post from a link | 200, 400, 422, 429 |
| `POST /sessions` | Start. The router picks the path: with a CV it is Path B | 201, 400, 401, 413, 415, 422, 429, 503 |
| `GET /sessions/{id}` | Current screen and data | 200, 404 |
| `POST /sessions/{id}/answers` | `answer`, `no_experience` or `finish` | 200, 400, 404, 409, 422, 503 |
| `PUT /sessions/{id}/profile` | Save reviewed facts | 200, 400, 404, 409, 422 |
| `POST /sessions/{id}/generate` | Write, check and score | 201, 404, 409, 503 |
| `GET /sessions/{id}/report` | CV and reports | 200, 404, 409 |
| `GET /sessions/{id}/activity` | Agent steps and verdicts | 200, 404 |
| `POST /sessions/{id}/cover-letter` | Bonus | 201, 404, 409, 503 |
| `GET /sessions/{id}/cover-letter/{pdf or docx}` | Download the letter | 200, 404, 409, 422 |
| `POST /sessions/{id}/interview-prep`, `/outreach` | Interview questions; LinkedIn and recruiter texts | 201, 404, 409, 503 |
| `PUT /sessions/{id}/lines` | Edit or remove one finished line | 200, 400, 404, 409, 422 |
| `POST /sessions/{id}/reopen` | Go back to the facts | 200, 404, 409 |
| `GET /sessions/{id}/files` and `/files/{pdf, docx, txt or json}` | List and download | 200, 404, 409, 422 |
| `DELETE /sessions/{id}` | Delete everything | 204, 404 |
| `PUT /sessions/{id}/owner` | Save a guest's CV to the account | 204, 401, 404 |
| `POST /account`, `POST /account/login` | Create an account; sign in. Both return a JWT | 201 or 200, 400, 401, 409, 422, 429 |
| `GET /account`, `GET /account/sessions` | Who is signed in; their CVs | 200, 401 |
| `DELETE /account` | Delete the account and its CVs | 204, 401 |
| `GET /metrics`, `GET /health` | Monitoring | 200 |

Every error has `code`, `message` and `request_id`. There is no separate path field, so a request cannot contradict itself.

`generate` answers when the CV is ready instead of using a job queue. This is simpler, but the browser has to wait. The evaluation reports how long.

## 12. Frontend

React with Vite and plain CSS. The backend's `stage` decides the screen, so page and server cannot disagree. Choosing any line of the CV shows the user's own words behind it. Next.js was rejected because there are no public pages that need server rendering.

## 13. Monitoring

Each agent step records time, tokens, cost and error type. `/metrics` and the Monitoring screen show p50, p95, tokens, cost and error rate by agent and by path. Langfuse receives the same numbers as OpenTelemetry spans over plain HTTP. No CV text is sent, which is safer than masking it.

**Trade-off:** a bad answer cannot be read in the trace. It can be reproduced in a notebook with an invented CV.

## 14. Testing

| Level | What | Tool |
|---|---|---|
| Unit | Matching, scoring, evidence, AI client with scripted replies | pytest |
| Fact-Checker | Nine kinds of planted lies, and a Writer that lies every time | pytest |
| API | Both paths, every status code, restart, timeout, five users at once | pytest with FastAPI's test client |
| Accounts | Forged and old tokens, other users' CVs on every route, guessing | pytest |
| Links | Private addresses, redirects, broken pages | pytest with a pretend internet |
| Final review | Deleting while the CV is being written, false visitor addresses, broken model replies, files that unpack to a huge size | pytest |
| Outside services | Retries and time limits of the database and Langfuse | pytest with a replaced network |
| Evaluation code | Known fabrications must be counted | pytest |
| Real quality | 15 cases with the real model | `evals/` |

Tests use a rule-based fake model, so they are free, fast and always give the same result. They prove that the system handles any model output safely. They do not prove that a real model writes well, which is what the evaluation is for.

## 15. Known limits

- Rate limits are counted in memory, which is right for one server but not for several. The visitor's address comes from the header that Cloudflare writes in front of Render; on another host that header could be false.
- Skills outside the job post and the built-in list are checked by the model only, not by a rule.
- Awards, conferences, references and similar sections are copied by code, word for word, so no agent can invent or improve one. The agents do not even see them: in a test, the Writer turned a talk about slow queries into database work. In an uploaded CV they are found by their heading, such as "Honours & Awards"; an award under an unusual heading stays an ordinary fact. The text of an uploaded CV is still read by the CV Parser.
- The final evaluation was run before these sections existed, so its numbers do not cover them.
- A user can type something untrue on the review screen. The system trusts the user about their own life, and marks it as their edit.
- A forgotten password cannot be reset, and email addresses are not verified, because the app sends no emails.
- Job posts behind a sign-in cannot be read from a link.
