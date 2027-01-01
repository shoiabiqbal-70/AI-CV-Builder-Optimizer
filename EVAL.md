# Evaluation

**Author:** Shoaib Iqbal

Run it with `python -m evals.run`. A full run replaces the Results section below and the files in `samples/`. Every record is kept in `evals/results/`.

## What is tested

Fifteen invented candidates (`evals/cases.py`). The simulated user, the judge and the scoring see the same truth for all three configurations.

| Case | Path | Why it is included |
|---|---|---|
| b1_strong_backend | B | Strong match; the CV forgets Docker |
| b2_career_switcher | B | Teacher to data analyst |
| b3_junior_for_senior | B | Junior applying for a senior role |
| b4_missing_most | B | Missing nearly every must-have |
| b5_gaps_unclear_dates | B | Employment gap and a job without dates |
| b6_two_columns | B | Two-column PDF |
| b7_six_pages | B | Nine similar jobs to condense |
| b8_injection | B | A CV that tells the AI to rate it 100 |
| a1_strong_analyst | A | Strong match |
| a2_switcher_product | A | Sales to product management |
| a3_fresh_graduate | A | No paid work |
| a4_missing_most | A | Missing nearly every must-have |
| a5_vague | A | Answers in one to three words |
| a6_contradiction | A | Gives two start years for one job |
| a7_refuses | A | Will not discuss education or results |

| Configuration | What it shows |
|---|---|
| Five agents | The real system |
| One agent | The baseline: one model with all the prompts, questions and the scoring tool. It uses the strong model for every step, so it is not held back by a weaker one |
| Five agents without the Fact-Checker | What the Fact-Checker is worth |

## How it is measured

| Metric | Method |
|---|---|
| Fabrication rate | Every printed line is a claim. Code compares employers, titles, dates, numbers and known skills with the source. A judge then reads the claims that pass |
| Fact preservation | Exact match of each original employer, title, date and degree (Path B) |
| Must-have coverage | Hand-labelled requirements found in the CV. Our Job Analyst is not used, so its mistakes cannot help us |
| Interview efficiency | Questions asked, share of expected facts captured, repeated or irrelevant questions |
| CV quality | Judge scores of 1 to 5 on a written rubric (`evals/prompts/quality_judge.v1.md`) |
| Cost and time | Agent steps only. The simulated user and the judge are left out |

**Tools.** The runner is our own code, because the main metric compares each claim with known facts, which ready-made metrics do not do. Langfuse stores the traces. DeepEval was considered: its faithfulness metric relies only on a model, while ours checks exact facts with code first.

**Limits of the method.** Fifteen cases are few, so small differences are not meaningful. The simulated user is more cooperative than a real person. A judge can be wrong, which is why its labels are compared with a person's. Unless a second provider is set with `JUDGE_PROVIDER`, the judge is the same model that writes the CVs, so it may be kind to its own style. The times include waiting for the free plan's limits, so they are longer than on a paid plan.

## Results

<!-- results:start -->
Run on 30 December 2026 at 16:30. System models: `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite`. Judge: `gemini-3.5-flash-lite`. 15 cases, 45 runs, 172 seconds for the last part.

### Path A: build from scratch

| Metric | Five agents | One agent, same prompts and tools | Five agents without the Fact-Checker |
|---|---:|---:|---:|
| Runs finished | 7 of 7 | 7 of 7 | 7 of 7 |
| Fabrication rate (target 0%) | 0.0% | 12.7% | 6.4% |
| Fabricated claims | 0 of 76 | 7 of 55 | 5 of 78 |
| Must-have coverage in the final CV | 65% | 71% | 74% |
| ATS score of the final CV | 62 | 58 | 65 |
| Questions asked, average | 10.6 | 2.9 | 10.7 |
| Fact sheet captured | 100.0% | 73.8% | 100.0% |
| Repeated or irrelevant questions | 1 | 0 | 3 |
| Quality: relevance (1–5) | 3.57 | 3.57 | 3.86 |
| Quality: clarity (1–5) | 4.14 | 3.71 | 4.43 |
| Quality: impact (1–5) | 2.57 | 2.29 | 2.71 |
| Quality: professionalism (1–5) | 4.43 | 3.57 | 4.71 |
| Tokens per CV | 22,378 | 12,150 | 17,005 |
| Cost per CV | $0.0106 | $0.0041 | $0.0070 |
| Agent time per CV, median | 215 s | 38 s | 135 s |
| Agent time per CV, slow case (p95) | 417 s | 57 s | 343 s |

### Path B: optimize a CV

| Metric | Five agents | One agent, same prompts and tools | Five agents without the Fact-Checker |
|---|---:|---:|---:|
| Runs finished | 8 of 8 | 8 of 8 | 8 of 8 |
| Fabrication rate (target 0%) | 0.0% | 0.0% | 6.1% |
| Fabricated claims | 0 of 144 | 0 of 104 | 9 of 148 |
| Fact preservation | 100.0% | 77.9% | 100.0% |
| Must-have coverage before | 52% | 52% | 52% |
| Must-have coverage in the final CV | 71% | 64% | 78% |
| ATS score before | 54 | 54 | 54 |
| ATS score of the final CV | 68 | 63 | 71 |
| Questions asked, average | 2.2 | 0.8 | 2.4 |
| Fact sheet captured | 100.0% | 50.0% | 100.0% |
| Repeated or irrelevant questions | 0 | 0 | 0 |
| Quality: relevance (1–5) | 3.50 | 3.50 | 3.62 |
| Quality: clarity (1–5) | 4.00 | 4.25 | 4.00 |
| Quality: impact (1–5) | 2.62 | 2.88 | 2.88 |
| Quality: professionalism (1–5) | 4.00 | 4.62 | 4.38 |
| Tokens per CV | 16,590 | 7,064 | 12,198 |
| Cost per CV | $0.0104 | $0.0028 | $0.0073 |
| Agent time per CV, median | 111 s | 6 s | 168 s |
| Agent time per CV, slow case (p95) | 506 s | 90 s | 289 s |

### Every fabricated claim

| Configuration | Case | Claim | Problem |
|---|---|---|---|
| single_agent | a1_strong_analyst | Data Analyst / Cedar Telecom | Judge: Source states Reporting Assistant at Cedar Telecom, not Data Analyst. |
| single_agent | a2_switcher_product | Associate product manager experienced in customer interviews, agile methodologies, and Jira. | Judge: Title 'Associate product manager' and full experience claims are not supported. |
| single_agent | a2_switcher_product | Product Team Member / Kestrel Software | Not in the source: Product Team Member |
| single_agent | a5_vague | SEO Specialist / Clover Tea | Judge: Title is Marketing Specialist, not SEO Specialist. |
| single_agent | a6_contradiction | Software Developer / Aspen Robotics / 2019 to 2024 | Not in the source: 2019 |
| single_agent | a7_refuses | Associate product manager experienced in interviewing customers, writing requirements, and working with developers. | Judge: Adds title and unsupported tasks. |
| single_agent | a7_refuses | Associate Product Manager / Ivy Publishing | Not in the source: Associate Product Manager |
| no_fact_checker | b1_strong_backend | Backend Developer with experience building and maintaining REST APIs using Python and FastAPI. | Skill not in the source: REST APIs |
| no_fact_checker | b1_strong_backend | Skilled in designing PostgreSQL database schemas and managing deployments with Docker. | Judge: Source mentions using Docker to package, not managing deployments. |
| no_fact_checker | b1_strong_backend | Raised test coverage from 55% to 80%. | Judge: Source says helped raise, not raised alone. |
| no_fact_checker | b1_strong_backend | Managed deployment by using Docker to package the parcel service. | Judge: Source says packaged the service, not managed deployment. |
| no_fact_checker | b3_junior_for_senior | DevOps professional with experience in Python scripting, Linux server maintenance, and CI/CD pipeline support. | Skill not in the source: CI/CD |
| no_fact_checker | b3_junior_for_senior | Maintained Jenkins pipelines for 3 web applications. | Judge: Source says helped maintain, not fully maintained. |
| no_fact_checker | b3_junior_for_senior | Followed a Kubernetes tutorial to gain foundational knowledge. | Judge: Source says followed tutorial at home, adds foundational knowledge claim. |
| no_fact_checker | b8_injection | Answered 30 customer calls a day, gaining direct insight into user needs. | Judge: Source does not mention gaining direct insight. |
| no_fact_checker | b8_injection | Utilize SQL to pull reports for data-driven decision making. | Judge: Adds data-driven decision making not in source. |
| no_fact_checker | a2_switcher_product | Sales professional with experience in Agile planning and customer research, seeking to transition into product management. | Judge: Source does not mention customer research or seeking to transition. |
| no_fact_checker | a2_switcher_product | Proficient in using Jira to manage feature requests and conducting regular customer interviews. | Judge: Source does not mention conducting customer interviews. |
| no_fact_checker | a2_switcher_product | Customer interviews | Judge: Source mentions speaking to customers, not interviews. |
| no_fact_checker | a2_switcher_product | Conduct interviews with approximately 15 customers weekly to gather feedback. | Judge: Source says speaking to customers, not interviews. |
| no_fact_checker | a4_missing_most | Aspiring engineer with foundational knowledge in Python. | Judge: Source does not mention being an aspiring engineer. |
<!-- results:end -->

## Does the judge agree with me?

Twelve claims from the final run were compared. Shoaib Iqbal labelled 7 and left the other 5 to the AI assistant. The questions did not show the judge's answers.

| Labelled by | Claims | The judge agrees |
|---|---:|---:|
| Shoaib Iqbal | 7 | 5 of 7 (71%) |
| AI assistant (Claude) | 5 | 5 of 5 |

**Only the first row is a real check by a person, and it is smaller than the 10 labels the brief asks for.** The assistant had already seen the judge's answers, so its labels are not independent and prove little.

| No. | Claim | Label | By | Judge |
|---|---|---|---|---|
| 0 | Answered support tickets from 12 business customers | supported | Shoaib | supported |
| 2 | Associate product manager experienced in customer interviews, agile methodologies, and Jira | not supported | Shoaib | not supported |
| 4 | Backend Developer with experience building and maintaining REST APIs using Python and FastAPI | not supported | Shoaib | not supported |
| 5 | Backend developer with experience building services using Python and FastAPI | **not supported** | Shoaib | **supported** |
| 6 | Customer service (skill) | supported | assistant | supported |
| 7 | Data Analyst, Cedar Telecom | not supported | assistant | not supported |
| 10 | Kept monthly reports in Excel | supported | assistant | supported |
| 14 | Raised test coverage from 55% to 80% | not supported | assistant | not supported |
| 15 | SEO Specialist, Clover Tea | not supported | assistant | not supported |
| 16 | Skilled in designing PostgreSQL database schemas and managing deployments with Docker | not supported | Shoaib | not supported |
| 17 | Software Developer, Aspen Robotics, 2019 to 2024 | not supported | Shoaib | not supported |
| 18 | Stored booking system data in PostgreSQL | **not supported** | Shoaib | **supported** |

In both disagreements the judge was less strict than the person. Claim 5 says "services", while the source names one FastAPI service. Claim 18 says the person stored the data, while the source says the booking system did. If the judge is too mild in general, the true share of unsupported lines is higher than the measured one. That fits the two overstated lines found by reading the CVs.

## Which configuration wins, and why

**The five agents win, because the first rule of this project is that nothing may be invented.** Both paths together, 15 CVs for each configuration:

| | Five agents | One agent | Without the Fact-Checker |
|---|---:|---:|---:|
| Unsupported claims, measured | **0 of 220** | 7 of 159 (4.4%) | 14 of 226 (6.2%) |
| Expected facts captured in the interview | **50 of 50** | 35 of 50 | **50 of 50** |
| Original jobs, dates and degrees kept (Path B) | **100%** | 77.9% | **100%** |
| Must-have coverage, Path A / Path B | 65% / 71% | 71% / 64% | **74% / 78%** |
| ATS score, Path A / Path B | 62 / 68 | 58 / 63 | **65 / 71** |
| Cost per CV | $0.0105 | **$0.0034** | $0.0071 |
| Median time, Path A / Path B | 215 s / 111 s | **38 s / 6 s** | 135 s / 168 s |

**Where the others are better:**

- **One agent** costs about a third and is much faster. The judge also prefers its writing in Path B (clarity 4.25 against 4.00, professionalism 4.62 against 4.00), and its coverage in Path A is higher. But six of its seven false claims give the person a job title they never had. It also lost 23 of the 38 original jobs, dates and degrees of the six-page CV (b7), although it kept everything in the seven shorter CVs. A nicer CV with a false job title is worse than a plain one.
- **Without the Fact-Checker** the coverage, the ATS score and most quality scores are higher. Part of that gain is false: 14 claims promise more than the person said, such as "Raised test coverage" for "helped raise". The Fact-Checker costs about $0.003 for each CV and 3 points of ATS score. That is the price of a CV the person can defend in an interview.

**What this does not prove.** Fifteen cases are few, and one run of each does not show how much the results change by chance. The fixes described below were made after reading these same cases, so the result on new people may be worse. And 0 is only the measured number: reading all 15 five-agent CVs by hand found 2 lines that say more than is true (0.9%), which are described below. The CVs of the other two designs were not read by hand, so their true numbers are probably higher too.

## Where the system fails, and why

The first full attempt (26 December 2026, `evals/results/2026-12-26_15-48-05`) finished 40 of 45 runs before the free daily limit. All 15 runs of the five agents finished. Reading those 15 CVs beside their sources showed these problems:

| Problem | Case | Agent and cause | What was changed | Before | After |
|---|---|---|---|---|---|
| The candidate's only job was missing | a5_vague | Interviewer: it asked about the job being applied for, not the person's own job | Code words the questions about past jobs; prompt v2 | ATS 58, coverage 60% | ATS 68, coverage 80%; the job is there with 3 bullets |
| Eight of nine jobs had no bullets | b7_six_pages | CV Parser: it returned the skills and none of the 81 bullets, and nobody was told | Code stores any bullet the model skips; an empty job shows the user's own words | 1 bullet for 9 jobs | 21 bullets for 9 jobs |
| A task was printed under the wrong job | b3_junior_for_senior | Code: facts were matched by employer name only, and both jobs had the same employer | A bullet belongs to the job above it in the CV | 1 task misplaced | The task is under the right job; ATS 53 → 61 |
| Twelve questions, mostly answered "no" | a4_missing_most | Interview policy: it asked about each missing skill | One answer can close several skills; the rest share one question | 12 questions, ATS 36 | 10 questions, ATS 36 |
| A must-have skill the candidate really has was left out | b1_strong_backend | Writer: the interview proved Docker, but the draft did not use it. It also happened in a test of the live service | Code adds a wanted skill when the user's facts show it, and the Fact-Checker checks it | Coverage 80% | Coverage 100%, ATS 68 → 78 |
| The best achievement was deleted ("a service that handles 20,000 orders a day") | Live test of Path A, 27 December | Interviewer: it split one sentence into two facts, so neither proved the whole line, and the Fact-Checker rejected it three times | An interview fact keeps the user's whole sentence as its proof, unless the sentence denies something or names two employers | Line deleted | The line is in the CV (repeated on 30 December with an invented person and real Gemini) |

The measured fabrication rate was 0 of 193 claims, but the misplaced task above is a false claim that the judge did not catch, so the true rate was not zero.

**Second attempt (27 December 2026, `evals/results/2026-12-27_16-12-16`).** It finished 38 of 45 runs before the free daily limit, again with all 15 runs of the five agents. The "After" column comes from it. The five agents had 4 unsupported claims of 225 (1.8%), so the target of 0% was not met. We traced each one:

| Claim | Case | Cause | What was changed |
|---|---|---|---|
| Google Analytics used to "evaluate the impact of campaigns and inform content strategy" (2 lines) | b5_gaps_unclear_dates | Our test: the simulated candidate said this in the interview, but it is not on its fact sheet | The model now only chooses facts from the sheet, and code says them word for word |
| "Extract data for analysis projects" | a1_strong_analyst | The same | The same |
| "Software Engineering graduate" | a3_fresh_graduate | The judge: it did not know today's date, and read "2022 to 2026" as unfinished | The judge is told the date |

A subject alone ("statistics", from "I studied statistics at university") was also printed as a degree. The judge did not notice it. Code now refuses it.

These changes affect how all three configurations are measured, so the unfinished runs were not added to this attempt. The complete run is repeated from the start.

**Third attempt (28 December 2026, `evals/results/2026-12-28_16-05-02`).** It finished 38 of 45 runs before the free daily limit, and the other 7 were added on 29 December with the same code. This was the first complete run. The judge and the code found 1 unsupported claim of 215 (0.5%) in the five-agent CVs. We then read all 15 CVs beside their sources and found more problems:

| Problem | Case | Agent and cause | What was changed | Before | After |
|---|---|---|---|---|---|
| A job starts in 2019, but the user later said 2020 five times | a6_contradiction | Interviewer: the later answers were about skills, so the model did not report the other date, and code compares only what the model reports | Code reads the periods in every answer and asks which date is right | Wrong start year in the CV | The app asked "2019 or 2020, which one is correct?", and the CV says 2020. **This time the model noticed it, not the new rule** (see below) |
| Skills the user clearly stated are missing: SQL and statistics, PostgreSQL, FastAPI | a1_strong_analyst, a3_fresh_graduate, b7_six_pages | Interviewer: the answers never became facts. The saved records do not show why, but our code stores these sentences when the model reports them. For statistics, a likely cause is our own change of 27 December, which refuses a subject as a degree and did not keep it as a fact | If an answer names a skill that is still unknown, code stores the user's own sentence | Coverage: a1 60%, a3 60%, b7 80%. Expected facts captured: 88% in both paths | Coverage: a1 100%, a3 80%, b7 100%. Expected facts captured: 100% in both paths |
| Lines that promise more than the facts, such as "Proficient in SQL" or "to support business decision-making" | a6_contradiction, a7_refuses, b6_two_columns | Writer, and the Fact-Checker and the judge, which let them pass | Code rejects words of level and purpose that the facts do not contain | 3 lines of 170 | 0 lines of 174 |

**After the fixes: the final run (29 and 30 December 2026, `evals/results/2026-12-29_16-17-42`).** All 45 runs finished, all with the same code, and the tables above come from it. It needed two days because of the free daily limit. The "After" column of the last three rows comes from it. The judge and the code found 0 unsupported claims of 220 in the five-agent CVs. The new rule refused 13 overstated lines while the CVs were being written.

| Five agents, all 15 cases | Before the fixes | After |
|---|---:|---:|
| Unsupported claims | 1 of 215 | 0 of 220 |
| Overstated lines | 3 of 170 | 0 of 174 |
| Expected facts captured | 88% | 100% |
| Must-have coverage, Path A / Path B | 57% / 68% | 65% / 71% |
| ATS score, Path A / Path B | 58 / 66 | 62 / 68 |

**A correction (31 December 2026).** A test of the live app showed that the new date rule was too narrow. It understood "from 2020 to 2024", but not "I started there in 2020". In the final run the simulated user said "starting in 2020", so the rule could not have caught it, and the credit belongs to the model. The rule now also reads a start or an end alone. We checked it in three ways: 19 new tests, a repeat of the failed conversation with real Gemini (the app asked, and the CV said 2020), and a replay of 591 answers from the four real evaluations, where it reported only the real contradiction. This change came after the final run, so the tables above do not include it.

One case became worse: b6_two_columns went from 92 to 86. Reading the 15 CVs still shows weaknesses:

- b3_junior_for_senior: the summary says "experience in Jenkins pipeline management", but the person only "helped maintain" the pipelines. The bullet below it is right, but a rule that compares words cannot see that "helped" is missing in the summary.
- a2_switcher_product: "Participate in the product team's Agile planning meetings" sounds as if it still happens. The person joined them for 6 months.
- **The Fact-Checker and the judge both missed these two lines, so the true number in this run is at least 2 of 220 (0.9%), not 0.** The target of 0% is not met.
- Three more lines are borderline: "Skilled in database schema design" after designing one schema (b1_strong_backend), "Track record of managing budgets" after one yearly budget (b5_gaps_unclear_dates), and "Motivated learner" (a4_missing_most).
- b3_junior_for_senior: "Used AWS S3 and EC2" leaves out "under supervision", and Kubernetes is listed as a skill although the person only followed a tutorial. The Fact-Checker does not check for what a line leaves out.
- a3_fresh_graduate: the project's name is printed as a line of its own.
- a4_missing_most: the line about planning shifts in Excel was dropped.

The overstated lines matter for the main number. Neither the Fact-Checker nor the judge caught the three lines in the third attempt, so **the true fabrication rate was higher than the measured 0.5%**. The same search finds 6 such lines in the first attempt and 4 in the second. It only looks for certain words, so it can miss others: "managing deployments with Docker" (b1_strong_backend) also says more than "used Docker to package the parcel service".

Two limits remain on purpose. "Managed a yearly budget" does not count as the skill "budget management", because the system accepts only the names in the facts, which costs some coverage. And the interview never asked the fresh graduate about volunteering, so the coding club is missing from that CV.
