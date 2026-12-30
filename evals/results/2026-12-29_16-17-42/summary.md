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