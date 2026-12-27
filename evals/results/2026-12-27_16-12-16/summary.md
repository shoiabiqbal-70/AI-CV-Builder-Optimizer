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