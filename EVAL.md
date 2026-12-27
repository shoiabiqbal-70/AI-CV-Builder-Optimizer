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
_No results yet. They appear here after the first full run with a real model._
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

_To do after the run: go through "Every fabricated claim" and the weakest scores. For each kind of failure, name the agent responsible, the cause and what was changed. If a fix was made, report the numbers before and after._
