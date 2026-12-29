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
Run on 29 December 2026 at 16:17. System models: `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite`. Judge: `gemini-3.5-flash-lite`. 15 cases, 45 runs, 821 seconds for the last part.

### Path A: build from scratch

| Metric | Five agents | One agent, same prompts and tools | Five agents without the Fact-Checker |
|---|---:|---:|---:|
| Runs finished | 7 of 7 | 7 of 7 | 7 of 7 |
| Fabrication rate (target 0%) | 1.4% | 10.7% | 1.3% |
| Fabricated claims | 1 of 70 | 6 of 56 | 1 of 79 |
| Must-have coverage in the final CV | 57% | 69% | 74% |
| ATS score of the final CV | 58 | 57 | 65 |
| Questions asked, average | 10.7 | 3.1 | 10.0 |
| Fact sheet captured | 88.1% | 71.4% | 95.2% |
| Repeated or irrelevant questions | 0 | 1 | 0 |
| Quality: relevance (1–5) | 3.57 | 3.43 | 3.71 |
| Quality: clarity (1–5) | 4.29 | 3.57 | 4.43 |
| Quality: impact (1–5) | 2.43 | 2.43 | 2.29 |
| Quality: professionalism (1–5) | 4.43 | 3.57 | 4.43 |
| Tokens per CV | 20,361 | 14,093 | 16,177 |
| Cost per CV | $0.0092 | $0.0048 | $0.0067 |
| Agent time per CV, median | 300 s | 5 s | 182 s |
| Agent time per CV, slow case (p95) | 587 s | 15 s | 316 s |

### Path B: optimize a CV

| Metric | Five agents | One agent, same prompts and tools | Five agents without the Fact-Checker |
|---|---:|---:|---:|
| Runs finished | 8 of 8 | 8 of 8 | 8 of 8 |
| Fabrication rate (target 0%) | 0.0% | 0.0% | 3.6% |
| Fabricated claims | 0 of 145 | 0 of 97 | 5 of 137 |
| Fact preservation | 100.0% | 73.1% | 100.0% |
| Must-have coverage before | 52% | 52% | 52% |
| Must-have coverage in the final CV | 68% | 64% | 70% |
| ATS score before | 54 | 54 | 54 |
| ATS score of the final CV | 66 | 62 | 66 |
| Questions asked, average | 2.2 | 0.6 | 1.8 |
| Fact sheet captured | 87.5% | 50.0% | 62.5% |
| Repeated or irrelevant questions | 0 | 0 | 0 |
| Quality: relevance (1–5) | 3.38 | 3.50 | 3.38 |
| Quality: clarity (1–5) | 3.75 | 3.88 | 3.88 |
| Quality: impact (1–5) | 2.62 | 2.75 | 2.88 |
| Quality: professionalism (1–5) | 4.12 | 4.12 | 4.00 |
| Tokens per CV | 19,128 | 7,213 | 10,413 |
| Cost per CV | $0.0115 | $0.0030 | $0.0055 |
| Agent time per CV, median | 133 s | 3 s | 76 s |
| Agent time per CV, slow case (p95) | 297 s | 46 s | 209 s |

### Every fabricated claim

| Configuration | Case | Claim | Problem |
|---|---|---|---|
| multi_agent | a6_contradiction | Software Developer / Aspen Robotics / 2019 – 2024 | Not in the source: 2019 |
| single_agent | a1_strong_analyst | Data Analyst / Cedar Telecom | Judge: Source says Reporting Assistant at Cedar Telecom. |
| single_agent | a2_switcher_product | Customer interviews | Judge: Source only says speaking to customers, not interviews. |
| single_agent | a5_vague | Digital Marketer / Clover Tea | Not in the source: Digital Marketer |
| single_agent | a6_contradiction | Software Developer / Aspen Robotics / 2019 to 2024 | Not in the source: 2019 |
| single_agent | a7_refuses | Associate product manager experienced in planning work in Jira, conducting customer interviews, and using SQL. | Judge: Title 'Associate product manager' is invented. |
| single_agent | a7_refuses | Product Coordinator / Ivy Publishing / 2021 - Present | Not in the source: Product Coordinator |
| no_fact_checker | b1_strong_backend | Raised test coverage from 55% to 80%. | Judge: Source says 'Helped the team raise', claiming full responsibility changes it. |
| no_fact_checker | b3_junior_for_senior | DevOps professional with experience maintaining CI/CD pipelines and automating server maintenance tasks using Python. | Skill not in the source: CI/CD |
| no_fact_checker | b3_junior_for_senior | Maintained Jenkins pipelines for 3 web applications. | Judge: Source says 'helped maintain', omitting 'helped' changes the level of responsibility. |
| no_fact_checker | b3_junior_for_senior | Wrote Python scripts to automate log file cleanup on Linux servers. | Judge: Source says 'clean up', not 'automate'. |
| no_fact_checker | b3_junior_for_senior | Completed a Kubernetes tutorial to build foundational knowledge in container orchestration. | Judge: Source mentions following a tutorial, but adds unmentioned purpose. |
| no_fact_checker | a7_refuses | Proven ability to conduct customer interviews to inform product development. | Judge: Source mentions interviewing 12 readers, but not product development. |
<!-- results:end -->

## Does the judge agree with me?

_To do: label at least 10 claims in the newest `evals/results/.../labels.csv`, run `python -m evals.agreement`, and write the result and any disagreements here._

## Which configuration wins, and why

_To do after the run: choose using the tables above. Say so if the single agent wins on any metric._

## Where the system fails, and why

The first full attempt (26 December 2026, `evals/results/2026-12-26_15-48-05`) finished 40 of 45 runs before the free daily limit. All 15 runs of the five agents finished. Reading those 15 CVs beside their sources showed these problems:

| Problem | Case | Agent and cause | What was changed | Before | After |
|---|---|---|---|---|---|
| The candidate's only job was missing | a5_vague | Interviewer: it asked about the job being applied for, not the person's own job | Code words the questions about past jobs; prompt v2 | ATS 58, coverage 60% | ATS 68, coverage 80%; the job is there with 3 bullets |
| Eight of nine jobs had no bullets | b7_six_pages | CV Parser: it returned the skills and none of the 81 bullets, and nobody was told | Code stores any bullet the model skips; an empty job shows the user's own words | 1 bullet for 9 jobs | 21 bullets for 9 jobs |
| A task was printed under the wrong job | b3_junior_for_senior | Code: facts were matched by employer name only, and both jobs had the same employer | A bullet belongs to the job above it in the CV | 1 task misplaced | The task is under the right job; ATS 53 → 61 |
| Twelve questions, mostly answered "no" | a4_missing_most | Interview policy: it asked about each missing skill | One answer can close several skills; the rest share one question | 12 questions, ATS 36 | 10 questions, ATS 36 |
| A must-have skill the candidate really has was left out | b1_strong_backend | Writer: the interview proved Docker, but the draft did not use it. It also happened in a test of the live service | Code adds a wanted skill when the user's facts show it, and the Fact-Checker checks it | Coverage 80% | Coverage 100%, ATS 68 → 78 |
| The best achievement was deleted ("a service that handles 20,000 orders a day") | Live test of Path A, 27 December | Interviewer: it split one sentence into two facts, so neither proved the whole line, and the Fact-Checker rejected it three times | An interview fact keeps the user's whole sentence as its proof, unless the sentence denies something or names two employers | Line deleted | _next run_ |

The measured fabrication rate was 0 of 193 claims, but the misplaced task above is a false claim that the judge did not catch, so the true rate was not zero.

**Second attempt (27 December 2026, `evals/results/2026-12-27_16-12-16`).** It finished 38 of 45 runs before the free daily limit, again with all 15 runs of the five agents. The "After" column comes from it. The five agents had 4 unsupported claims of 225 (1.8%), so the target of 0% was not met. We traced each one:

| Claim | Case | Cause | What was changed |
|---|---|---|---|
| Google Analytics used to "evaluate the impact of campaigns and inform content strategy" (2 lines) | b5_gaps_unclear_dates | Our test: the simulated candidate said this in the interview, but it is not on its fact sheet | The model now only chooses facts from the sheet, and code says them word for word |
| "Extract data for analysis projects" | a1_strong_analyst | The same | The same |
| "Software Engineering graduate" | a3_fresh_graduate | The judge: it did not know today's date, and read "2022 to 2026" as unfinished | The judge is told the date |

A subject alone ("statistics", from "I studied statistics at university") was also printed as a degree. The judge did not notice it. Code now refuses it.

These changes affect how all three configurations are measured, so the unfinished runs were not added to this attempt. The complete run is repeated from the start.

**Third attempt (28 December 2026, `evals/results/2026-12-28_16-05-02`).** It finished 38 of 45 runs before the free daily limit, and the other 7 were added on 29 December with the same code. This is the first complete run, and the tables above come from it. The judge and the code found 1 unsupported claim of 215 (0.5%) in the five-agent CVs. We then read all 15 CVs beside their sources and found more problems:

| Problem | Case | Agent and cause | What was changed | Before | After |
|---|---|---|---|---|---|
| A job starts in 2019, but the user later said 2020 five times | a6_contradiction | Interviewer: the later answers were about skills, so the model did not report the other date, and code compares only what the model reports | Code reads the periods in every answer and asks which date is right | Wrong start year in the CV | _not run yet: the daily limit came first_ |
| Skills the user clearly stated are missing: SQL and statistics, PostgreSQL, FastAPI | a1_strong_analyst, a3_fresh_graduate, b7_six_pages | Interviewer: the answers never became facts. The saved records do not show why, but our code stores these sentences when the model reports them. For statistics, a likely cause is our own change of 27 December, which refuses a subject as a degree and did not keep it as a fact | If an answer names a skill that is still unknown, code stores the user's own sentence | Coverage: a1 60%, a3 60%, b7 80%. Expected facts captured: 88% in both paths | Coverage: a1 100%, a3 80%, b7 100%. Expected facts captured: 100% in both paths |
| Lines that promise more than the facts, such as "Proficient in SQL" or "to support business decision-making" | a6_contradiction, a7_refuses, b6_two_columns | Writer, and the Fact-Checker and the judge, which let them pass | Code rejects words of level and purpose that the facts do not contain | 3 lines of 170 | 0 lines of 163 |

**After the fixes (29 December 2026, run `2026-12-29_16-17-42`, not finished).** The "After" column comes from 14 of the 15 five-agent runs. The judge and the code found 0 unsupported claims of 207. The new rule refused 12 overstated lines while the CVs were being written. Reading the 14 CVs still shows weaknesses:

- b3_junior_for_senior: "Used AWS S3 and EC2" leaves out "under supervision", and Kubernetes is listed as a skill although the person only followed a tutorial. Nothing is invented, but the reader may expect more than is true. The Fact-Checker does not check for what a line leaves out.
- a3_fresh_graduate: the project's name is printed as a line of its own.
- a4_missing_most: the line about planning shifts in Excel was dropped.

The last row of the table matters for the main number. Neither the Fact-Checker nor the judge caught these lines, so **the true fabrication rate is higher than the 0.5% in the table**. The same search finds 6 such lines in the first attempt and 4 in the second. It only looks for certain words, so it can miss others: "managing deployments with Docker" (b1_strong_backend) also says more than "used Docker to package the parcel service".

Two limits remain on purpose. "Managed a yearly budget" does not count as the skill "budget management", because the system accepts only the names in the facts, which costs some coverage. And the interview never asked the fresh graduate about volunteering, so the coding club is missing from that CV.

_To do after the run: go through "Every fabricated claim" and the weakest scores. For each kind of failure, name the agent responsible, the cause and what was changed. If a fix was made, report the numbers before and after._
