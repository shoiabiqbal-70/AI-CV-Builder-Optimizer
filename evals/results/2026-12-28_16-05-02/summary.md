Run on 28 December 2026 at 16:48. System models: `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite`. Judge: `gemini-3.5-flash-lite`. 15 cases, 45 runs, 2633 seconds in total.

### Path A: build from scratch

| Metric | Five agents | One agent, same prompts and tools | Five agents without the Fact-Checker |
|---|---:|---:|---:|
| Runs finished | 7 of 7 | 6 of 7 | 1 of 7 |
| Fabrication rate (target 0%) | 1.4% | 10.7% | 0.0% |
| Fabricated claims | 1 of 70 | 6 of 56 | 0 of 16 |
| Must-have coverage in the final CV | 57% | 80% | 100% |
| ATS score of the final CV | 58 | 64 | 78 |
| Questions asked, average | 10.7 | 3.0 | 10.0 |
| Fact sheet captured | 88.1% | 81.1% | 100.0% |
| Repeated or irrelevant questions | 0 | 0 | 0 |
| Quality: relevance (1–5) | 3.57 | 3.83 | 5.00 |
| Quality: clarity (1–5) | 4.29 | 4.00 | 5.00 |
| Quality: impact (1–5) | 2.43 | 2.67 | 4.00 |
| Quality: professionalism (1–5) | 4.43 | 4.00 | 5.00 |
| Tokens per CV | 20,361 | 13,818 | 18,447 |
| Cost per CV | $0.0092 | $0.0048 | $0.0078 |
| Agent time per CV, median | 300 s | 5 s | 113 s |
| Agent time per CV, slow case (p95) | 587 s | 14 s | 113 s |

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

### Runs that failed

- single_agent, a4_missing_most: ServiceUnavailable: The AI model is not responding. Your progress is saved, so please try again.
- no_fact_checker, a2_switcher_product: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a3_fresh_graduate: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a4_missing_most: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a5_vague: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a6_contradiction: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a7_refuses: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.