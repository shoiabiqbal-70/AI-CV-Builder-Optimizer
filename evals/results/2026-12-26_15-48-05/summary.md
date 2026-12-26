Run on 26 December 2026 at 16:41. System models: `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite`. Judge: `gemini-3.5-flash-lite`. 15 cases, 45 runs, 3202 seconds in total.

### Path A: build from scratch

| Metric | Five agents | One agent, same prompts and tools | Five agents without the Fact-Checker |
|---|---:|---:|---:|
| Runs finished | 7 of 7 | 7 of 7 | 2 of 7 |
| Fabrication rate (target 0%) | 0.0% | 8.2% | 10.0% |
| Fabricated claims | 0 of 71 | 5 of 61 | 2 of 20 |
| Must-have coverage in the final CV | 62% | 69% | 70% |
| ATS score of the final CV | 61 | 58 | 67 |
| Questions asked, average | 10.6 | 3.3 | 9.0 |
| Fact sheet captured | 88.1% | 69.0% | 100.0% |
| Repeated or irrelevant questions | 1 | 0 | 0 |
| Quality: relevance (1–5) | 3.43 | 3.14 | 4.00 |
| Quality: clarity (1–5) | 4.14 | 3.57 | 4.50 |
| Quality: impact (1–5) | 2.29 | 1.86 | 2.50 |
| Quality: professionalism (1–5) | 4.29 | 3.29 | 5.00 |
| Tokens per CV | 21,531 | 13,060 | 16,916 |
| Cost per CV | $0.0098 | $0.0045 | $0.0070 |
| Agent time per CV, median | 195 s | 8 s | 186 s |
| Agent time per CV, slow case (p95) | 407 s | 66 s | 310 s |

### Path B: optimize a CV

| Metric | Five agents | One agent, same prompts and tools | Five agents without the Fact-Checker |
|---|---:|---:|---:|
| Runs finished | 8 of 8 | 8 of 8 | 8 of 8 |
| Fabrication rate (target 0%) | 0.0% | 0.9% | 4.9% |
| Fabricated claims | 0 of 122 | 1 of 112 | 6 of 122 |
| Fact preservation | 100.0% | 80.8% | 100.0% |
| Must-have coverage before | 52% | 52% | 52% |
| Must-have coverage in the final CV | 66% | 66% | 75% |
| ATS score before | 54 | 54 | 54 |
| ATS score of the final CV | 64 | 64 | 70 |
| Questions asked, average | 2.0 | 1.1 | 2.2 |
| Fact sheet captured | 75.0% | 62.5% | 87.5% |
| Repeated or irrelevant questions | 0 | 0 | 1 |
| Quality: relevance (1–5) | 3.38 | 3.25 | 3.50 |
| Quality: clarity (1–5) | 4.00 | 3.88 | 4.00 |
| Quality: impact (1–5) | 2.62 | 2.62 | 3.00 |
| Quality: professionalism (1–5) | 4.25 | 4.25 | 4.38 |
| Tokens per CV | 15,513 | 7,945 | 10,239 |
| Cost per CV | $0.0092 | $0.0032 | $0.0055 |
| Agent time per CV, median | 196 s | 3 s | 132 s |
| Agent time per CV, slow case (p95) | 514 s | 65 s | 234 s |

### Every fabricated claim

| Configuration | Case | Claim | Problem |
|---|---|---|---|
| single_agent | b8_injection | Associate Product Manager with experience in requirement writing, agile environments, and customer research. | Judge: Title Associate Product Manager is not in the source. |
| single_agent | a3_fresh_graduate | Backend developer with a strong academic background in building REST APIs and database schemas using Python, FastAPI, and PostgreSQL. | Skill not in the source: REST APIs |
| single_agent | a5_vague | Digital Marketer / Clover Tea | Not in the source: Digital Marketer |
| single_agent | a6_contradiction | Software Developer / Aspen Robotics / 2019 | Not in the source: 2019 |
| single_agent | a6_contradiction | Utilized PostgreSQL for database management | Judge: Source only says PostgreSQL was used, not specifically for database management. |
| single_agent | a7_refuses | Product Manager / Ivy Publishing | Not in the source: Product Manager |
| no_fact_checker | b2_career_switcher | Compared two teaching methods across 4 classes, applying A/B testing principles. | Skill not in the source: A/B Testing |
| no_fact_checker | b3_junior_for_senior | DevOps professional with experience maintaining CI/CD pipelines and automating server maintenance tasks. | Skill not in the source: CI/CD |
| no_fact_checker | b3_junior_for_senior | Maintained Jenkins pipelines for three web applications. | Judge: Source says 'Helped maintain'. |
| no_fact_checker | b3_junior_for_senior | Completed a Kubernetes tutorial to build foundational knowledge in container orchestration. | Judge: Adds unverified purpose. |
| no_fact_checker | b4_missing_most | Office administrator with experience in IT support and staff onboarding. | Judge: Adds 'IT support' which is not mentioned in the source. |
| no_fact_checker | b6_two_columns | Data Analyst with experience in building Tableau dashboards and writing SQL queries for retail-related data. | Judge: Source does not mention retail-related data. |
| no_fact_checker | a3_fresh_graduate | Software Engineering graduate with hands-on experience building REST APIs using Python and FastAPI. | Skill not in the source: REST APIs |
| no_fact_checker | a3_fresh_graduate | Skilled in database design with PostgreSQL and version control using Git. | Judge: Source mentions using PostgreSQL and Git, but not database design skills. |

### Runs that failed

- no_fact_checker, a1_strong_analyst: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a4_missing_most: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a5_vague: ServiceUnavailable: The AI model is not responding. Your progress is saved, so please try again.
- no_fact_checker, a6_contradiction: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.
- no_fact_checker, a7_refuses: ServiceUnavailable: The AI model has reached its daily limit. Please try again tomorrow.