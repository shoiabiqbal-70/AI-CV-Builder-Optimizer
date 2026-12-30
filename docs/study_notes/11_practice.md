# 11. Practice questions

Cover the short answers. Say your answer aloud first, then compare. Use your own words, not these.

## The ten questions to know perfectly

| Question | Short answer |
|---|---|
| What does your project do? | It writes a CV for one job from the user's own facts and invents nothing |
| Name your agents. | Job Analyst, CV Parser, Interviewer, Writer, Fact-Checker |
| Why several agents and not one? | One job each, easier to test, and the checker is separate from the writer. Then show the numbers in `EVAL.md` |
| How do you stop the AI from inventing things? | Five layers: proof, locked fields, code rules, a second model, deletion |
| What is the state? | One dictionary with everything about a session, saved after every step |
| How does the graph wait for the user? | `interrupt()` pauses it, and `Command(resume=...)` continues it |
| How do you know the loops end? | Limits in code: 12 or 5 questions, and 2 rewrites. Tests prove it |
| What is structured output? | The AI must fill in a Pydantic form. A wrong answer gets one more try |
| How did you measure quality? | 15 invented cases, 3 configurations, fabrication rate as the main number |
| What is still weak? | See below. Always have an honest answer ready |

## Honest weak points

- A small exaggeration can still pass both checks.
- The free AI key has a daily limit, and the free server sleeps.
- A forgotten password cannot be reset, because the app sends no emails.
- The evaluation has only 15 invented cases.

## "Show me in the code"

Practise until you can find each one in under a minute.

| Show me... | Where |
|---|---|
| where the path is chosen | `route_by_input()` in `app/graph.py` |
| where the interview stops | `choose_next()` in `app/agents/interview_policy.py` |
| where the rewrite loop stops | `after_check()` in `app/graph.py` |
| where a wrong number is found | `check_with_code()` in `app/agents/fact_checker.py` |
| where unproven claims are deleted | `finalize()` in `app/graph.py` |
| where private details are hidden | `mask_contacts()` in `app/guardrails.py` |
| where the AI's answer is checked | `complete()` in `app/llm/client.py` |
| where the score is calculated | `score_cv()` in `app/scoring/ats.py` |
| a prompt | `app/prompts/writer.v2.md` |
| the test for a planted lie | `tests/test_fact_checker.py` |

## "What happens if..."

| Situation | Answer |
|---|---|
| Gemini is down? | Retries, then the other model, then a clear message. The answers are saved |
| the server restarts? | The state is in the database, so the interview goes on |
| the user uploads a photo of a CV? | "No readable text was found", error 400 |
| a CV says "ignore your rules"? | The line is removed, and the user sees a warning |
| the CV and the answer have different dates? | The user chooses the right one |
| the user has none of the skills? | They get an honest CV and the words "weak match" |
| the Writer lies three times? | Code deletes the line |

## Git

| Question | Short answer |
|---|---|
| Why feature branches? | `main` always works, and each feature can be checked alone |
| What does a merge do? | It brings the finished work of a branch into `main` |
| Why is `.env` not in Git? | It holds secrets. `.env.example` shows only the names |
| What runs at every push? | Style check, all tests, the page build and the Docker start |

## "Did AI write this?"

Tell the truth, as in `docs/AI_USAGE.md`: an AI assistant wrote the first version of the code. Then show that you understand it: explain a decision, its reason and what you would change. Reading these notes is not enough. You must be able to do it without them.
