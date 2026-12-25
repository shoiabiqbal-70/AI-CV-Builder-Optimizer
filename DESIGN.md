# Design decisions

**Author:** Shoaib Iqbal

Every decision below says what was chosen, why, what was rejected and what it costs.

## 1. The idea that shapes everything

The brief grades "never invent" above all else. Asking a model politely not to invent is not enough, so the structure makes the worst inventions impossible and the rest hard:

1. **Facts need proof.** An agent's finding becomes a fact only if code finds it in the user's own words (`agents/evidence.py`).
2. **Locked fields.** The Writer returns job ids, never employers, titles, dates or degrees. Code copies those from the profile (`rendering/document.py`).
3. **Exact rules.** Code rejects a line that cites no fact, cites another job's fact, or holds a number or known skill that its facts do not contain.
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

The evidence for "better than a single agent" is the comparison in [EVAL.md](EVAL.md).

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
| Off-topic replies | 1 nudge, then the topic is skipped | `after_answer()` |
| Writer and Fact-Checker | 2 rewrites | `after_check()` |
| Invalid model output | 1 repair | `HTTPLLMClient.complete()` |
| Network failures | 2 retries, 120 seconds each | `HTTPLLMClient._call()` |

The review screen can be saved many times, but each save needs a click, so it cannot run by itself.

## 4. Model for each agent

| Agent | Model | Quality | Speed and cost |
|---|---|---|---|
| Job Analyst, CV Parser, Interviewer, Writer | `deepseek-flash` | Enough for extraction and short text | Fast and cheap |
| Fact-Checker | `deepseek-v4-pro` | The most heavily graded step gets the stronger model | About four times the price, but called at most three times per CV |

- **Context window:** one million tokens for both, far above our 15,000-character job posts and 10-page CVs.
- **Price** (December 2026, per million tokens, peak): Flash $0.30 in and $1.20 out, Pro $1.32 in and $3.96 out.
- **Privacy:** contact details never reach the provider. The remaining CV text does. Only invented CVs are used in development and evaluation.
- **Thinking mode** is switched off. The tasks are narrow, and thinking adds time to every question.
- **Rejected:** Gemini as the default, because Google does not list mainland China as a supported region. It works by setting `LLM_PROVIDER=gemini`. Groq was rejected because its free limits are too low for 45 evaluation runs.
- **Trade-off:** Writer and Fact-Checker come from one company and may share blind spots. The code rules and a judge from a second provider reduce this.

`llm/client.py` calls the provider over plain HTTP. An SDK would add a dependency for a single request type.

## 5. Text extraction

**Chosen:** pdfplumber for PDF, python-docx for DOCX (`parsing/files.py`).

- **Two columns:** word positions are used to find an empty strip near the middle. The left column is then read before the right one. A full-width header above the columns is read first.
- **Tables:** the cells of each DOCX row are joined with " | ". PDF tables come out as lines.
- **Scanned files:** fewer than 150 characters of text means a picture, so the file is refused with advice. OCR was rejected: it is heavy for a free server, and a misread date would become a false fact.
- **Hidden text:** white or tiny characters are ignored, because they are the usual way to hide instructions.
- **Real type:** decided by the first bytes, not by the name.

**Limits:** 5 MB, since a text CV is far smaller, and 10 pages, since the hardest brief case is 6.

**Rejected:** pypdf alone mixes columns. Sending the PDF to a vision model costs more and would send the user's photo and contact details to the provider.

**Trade-off:** three-column or very artistic layouts may be read in the wrong order. The review screen lets the user fix this.

## 6. Interview strategy

- **What to ask.** Path A starts with work history, because every later answer needs a job to belong to. Then come must-haves, education, results and nice-to-haves. Path B asks only about missing must-haves that this person may plausibly have, and about dates the CV leaves out.
- **Vague answers** get one follow-up asking for a tool, a number or a date.
- **"I don't have it"** is accepted and stored. One question about related experience may follow, twice per interview at most.
- **Conflicting dates** are shown to the user, who picks one. The system never chooses.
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

**ATS-friendly because:** one column, standard headings, real text, no tables, images or text boxes, and "Employer | Dates" on one line. The DOCX uses Word's own heading styles.

**Rejected:** WeasyPrint and LibreOffice need system packages and memory a free server lacks. Making the PDF from the DOCX would need LibreOffice too.

**Length:** if the CV passes two pages, code removes one bullet at a time from the job with the most, oldest first. No job is ever removed.

**Trade-off:** the design is plain. That is the right choice for ATS software.

## 9. State, sessions and deletion

- **Interview state:** LangGraph's checkpointer, in SQLite on a computer and in Postgres (Neon) online. Render's free disk is wiped when the server sleeps, and its free Postgres expires after 30 days.
- **Resume:** the page keeps the session id and token in the browser tab. `GET /sessions/{id}` returns the current screen.
- **Access:** the token is random and only its hash is stored. A wrong token gives 404, the same as an unknown session.
- **After a failure:** the answer is already saved. The next request continues from the failed step, so nothing is stored twice.
- **Deletion:** `DELETE` removes the state and the session. Sessions expire after 24 hours and are removed when the next session starts. Metrics stay, without a link to the session.

## 10. Prompt design

- Prompts are files with a version number. `config.py` chooses the version.
- Our rules go in the system message. User text goes in the user message, inside tags that are described as data.
- Each prompt gives a pair of examples where models tend to slip, such as "helped" versus "led".
- The Writer is told to leave a requirement out when the profile does not show it.
- Lines that give orders to the AI are removed from job posts and CVs before any call. In the chat, such a message never reaches a model.
- **Trade-off:** the pattern list will not catch every attack. The later layers do not rely on it: a successful injection still has to pass the evidence check and the Fact-Checker.

## 11. API

All routes are under `/api/v1`. Bodies are JSON, except the first request, which carries files as `multipart/form-data`.

| Route | Purpose | Codes |
|---|---|---|
| `POST /sessions` | Start. The router picks the path: with a CV it is Path B | 201, 400, 413, 415, 422, 429, 503 |
| `GET /sessions/{id}` | Current screen and data | 200, 404 |
| `POST /sessions/{id}/answers` | `answer`, `no_experience` or `finish` | 200, 400, 404, 409, 422, 503 |
| `PUT /sessions/{id}/profile` | Save reviewed facts | 200, 400, 404, 409, 422 |
| `POST /sessions/{id}/generate` | Write, check and score | 201, 404, 409, 503 |
| `GET /sessions/{id}/report` | CV and reports | 200, 404, 409 |
| `GET /sessions/{id}/activity` | Agent steps and verdicts | 200, 404 |
| `POST /sessions/{id}/cover-letter` | Bonus | 201, 404, 409, 503 |
| `GET /sessions/{id}/files` and `/files/{pdf or docx}` | List and download | 200, 404, 409 |
| `DELETE /sessions/{id}` | Delete everything | 204, 404 |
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
| API | Both paths, every status code, restart, timeout, two sessions | pytest with FastAPI's test client |
| Evaluation code | Known fabrications must be counted | pytest |
| Real quality | 15 cases with the real model | `evals/` |

Tests use a rule-based fake model, so they are free, fast and always give the same result. They prove that the system handles any model output safely. They do not prove that a real model writes well, which is what the evaluation is for.

## 15. Known limits

- Rate limits are counted in memory, which is right for one server but not for several.
- Skills outside the job post and the built-in list are checked by the model only, not by a rule.
- A user can type something untrue on the review screen. The system trusts the user about their own life, and marks it as their edit.
- There is no login. The session token protects each CV instead.
