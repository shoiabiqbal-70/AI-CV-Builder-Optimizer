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
**These are the results of an incomplete run: 38 of 45 runs finished before the free daily limit.** All 15 runs of the five agents and all 15 of the single agent finished. The version without the Fact-Checker has results for Path B only. The causes of the unsupported claims are explained below, under "Where the system fails, and why". A complete run replaces this section.

Run on 27 December 2026 at 16:42. System models: `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite`. Judge: `gemini-3.5-flash-lite`. 15 cases, 45 runs, 1796 seconds in total.

### Path A: build from scratch

| Metric | Five agents | One agent, same prompts and tools | Five agents without the Fact-Checker |
|---|---:|---:|---:|
| Runs finished | 7 of 7 | 7 of 7 | 0 of 7 |
| Fabrication rate (target 0%) | 2.6% | 5.4% | – |
| Fabricated claims | 2 of 78 | 3 of 56 | – |
| Must-have coverage in the final CV | 68% | 69% | – |
| ATS score of the final CV | 64 | 57 | – |
| Questions asked, average | 10.6 | 3.7 | – |
| Fact sheet captured | 97.6% | 71.4% | – |
| Repeated or irrelevant questions | 0 | 0 | – |
| Quality: relevance (1–5) | 3.57 | 3.43 | – |
| Quality: clarity (1–5) | 4.43 | 3.57 | – |
| Quality: impact (1–5) | 2.14 | 2.14 | – |
| Quality: professionalism (1–5) | 4.43 | 3.29 | – |
| Tokens per CV | 22,178 | 15,632 | – |
| Cost per CV | $0.0099 | $0.0053 | – |
| Agent time per CV, median | 236 s | 11 s | – |
| Agent time per CV, slow case (p95) | 312 s | 184 s | – |

### Path B: optimize a CV

| Metric | Five agents | One agent, same prompts and tools | Five agents without the Fact-Checker |
|---|---:|---:|---:|
| Runs finished | 8 of 8 | 8 of 8 | 8 of 8 |
| Fabrication rate (target 0%) | 1.4% | 0.9% | 5.8% |
| Fabricated claims | 2 of 147 | 1 of 112 | 8 of 138 |
| Fact preservation | 100.0% | 80.8% | 100.0% |
| Must-have coverage before | 52% | 52% | 52% |
| Must-have coverage in the final CV | 71% | 66% | 68% |
| ATS score before | 54 | 54 | 54 |
| ATS score of the final CV | 68 | 65 | 66 |
| Questions asked, average | 2.0 | 1.0 | 1.5 |
| Fact sheet captured | 100.0% | 62.5% | 50.0% |
| Repeated or irrelevant questions | 0 | 0 | 0 |
| Quality: relevance (1–5) | 3.50 | 3.38 | 3.38 |
| Quality: clarity (1–5) | 4.00 | 4.12 | 4.00 |
| Quality: impact (1–5) | 2.75 | 2.88 | 2.88 |
| Quality: professionalism (1–5) | 4.12 | 4.50 | 4.12 |
| Tokens per CV | 17,554 | 7,666 | 10,460 |
| Cost per CV | $0.0098 | $0.0032 | $0.0056 |
| Agent time per CV, median | 78 s | 11 s | 56 s |
| Agent time per CV, slow case (p95) | 120 s | 93 s | 106 s |

### Every fabricated claim

| Configuration | Case | Claim | Problem |
|---|---|---|---|
| multi_agent | b5_gaps_unclear_dates | Proven ability to use Google Analytics to evaluate campaign impact and inform content strategy. | Judge: Adds content strategy and campaign evaluation not mentioned in source. |
| multi_agent | b5_gaps_unclear_dates | Used Google Analytics to evaluate the impact of campaigns and inform future content strategy. | Judge: Adds campaign impact and content strategy evaluation not in source. |
| multi_agent | a1_strong_analyst | Extract data for analysis projects. | Judge: Not mentioned in source. |
| multi_agent | a3_fresh_graduate | Software Engineering graduate with project experience building applications using Python, FastAPI, and PostgreSQL. | Judge: Graduation year is 2026, so not yet a graduate. |
| single_agent | b6_two_columns | Data analyst experienced in building dashboards, analyzing sales data, and presenting insights to stakeholders. | Judge: Source does not mention analyzing sales data or stakeholders generally. |
| single_agent | a5_vague | Digital Marketer / Clover Tea | Not in the source: Digital Marketer |
| single_agent | a6_contradiction | Backend Developer experienced in building services with Python and FastAPI. | Judge: Title 'Backend Developer' and 'experienced' added. |
| single_agent | a6_contradiction | Software Developer / Aspen Robotics / 2019 - 2024 | Not in the source: 2019 |
| no_fact_checker | b1_strong_backend | Backend Developer with experience building and maintaining REST APIs using Python and FastAPI. | Skill not in the source: REST APIs |
| no_fact_checker | b1_strong_backend | Raised test coverage from 55% to 80% to improve code quality. | Judge: Source does not mention improving code quality. |
| no_fact_checker | b2_career_switcher | Proven ability to present findings to stakeholders and manage complex datasets. | Judge: Manage complex datasets is an exaggeration not in source. |
| no_fact_checker | b2_career_switcher | Compared two teaching methods across 4 classes, applying A/B testing principles. | Skill not in the source: A/B Testing |
| no_fact_checker | b3_junior_for_senior | Skilled in maintaining CI/CD pipelines and managing cloud infrastructure under supervision. | Skill not in the source: CI/CD |
| no_fact_checker | b3_junior_for_senior | Maintained Jenkins pipelines for three web applications. | Judge: Source says 'Helped maintain', not 'Maintained'. |
| no_fact_checker | b6_two_columns | Data Analyst with experience in building Tableau dashboards and writing SQL queries for retail sales data. | Judge: Source does not mention 'retail sales data'. |
| no_fact_checker | b7_six_pages | Experienced in designing database schemas, performing testing, and handling deployment for various services. | Judge: Source does not mention designing database schemas. |

### Runs that failed

- no_fact_checker, a1_strong_analyst: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a2_switcher_product: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a3_fresh_graduate: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a4_missing_most: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a5_vague: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a6_contradiction: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a7_refuses: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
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

**Third attempt (28 December 2026, `evals/results/2026-12-28_16-05-02`).** It finished 38 of 45 runs before the free daily limit, again with all 15 runs of the five agents. The other 7 are added with the same code when the limit resets. The judge and the code found 1 unsupported claim of 215 (0.5%) in the five-agent CVs. We then read all 15 CVs beside their sources and found more problems:

| Problem | Case | Agent and cause | What was changed | Before | After |
|---|---|---|---|---|---|
| A job starts in 2019, but the user later said 2020 five times | a6_contradiction | Interviewer: the later answers were about skills, so the model did not report the other date, and code compares only what the model reports | Code reads the periods in every answer and asks which date is right | Wrong start year in the CV | _next run_ |
| Skills the user clearly stated are missing: SQL and statistics, PostgreSQL, FastAPI | a1_strong_analyst, a3_fresh_graduate, b7_six_pages | Interviewer: the answers never became facts. The saved records do not show why, but our code stores these sentences when the model reports them. For statistics, a likely cause is our own change of 27 December, which refuses a subject as a degree and did not keep it as a fact | If an answer names a skill that is still unknown, code stores the user's own sentence | Path A coverage 57%, down from 68% in the second attempt | _next run_ |
| Lines that promise more than the facts, such as "Proficient in SQL" or "to support business decision-making" | a6_contradiction, a7_refuses, b6_two_columns | Writer, and the Fact-Checker and the judge, which let them pass | Code rejects words of level and purpose that the facts do not contain | 3 lines of 170 | _next run_ |

The last row matters for the main number. Neither the Fact-Checker nor the judge caught these lines, so **the true fabrication rate is higher than the 0.5% in the table**. The same search finds 6 such lines in the first attempt and 4 in the second. It only looks for certain words, so it can miss others: "managing deployments with Docker" (b1_strong_backend) also says more than "used Docker to package the parcel service".

Two limits remain on purpose. "Managed a yearly budget" does not count as the skill "budget management", because the system accepts only the names in the facts, which costs some coverage. And the interview never asked the fresh graduate about volunteering, so the coding club is missing from that CV.

_To do after the run: go through "Every fabricated claim" and the weakest scores. For each kind of failure, name the agent responsible, the cause and what was changed. If a fix was made, report the numbers before and after._
