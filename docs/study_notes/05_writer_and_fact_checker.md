# 5. Writer and Fact-Checker

Files: `app/agents/writer.py`, `app/agents/fact_checker.py`, `app/text_match.py`, `app/rendering/document.py`

**This is the heart of the project. Know it best.**

## What it does

The **Writer** writes the CV from the facts. The **Fact-Checker** checks every line. They are two agents because a model that checks its own text tends to agree with itself.

## The five layers against invention

| Layer | What it does | Where |
|---|---|---|
| 1. Proof | A fact is stored only if the user really wrote it | `evidence.py` |
| 2. Locked fields | The Writer cannot write an employer, title or date. It only gives a job id, and code fills in the rest | `document.py` |
| 3. Rules in code | Wrong numbers, unknown skills and facts from another job are rejected | `check_with_code()` |
| 4. A second model | It reads the meaning: is "led the team" the same as "helped the team"? | `check()` |
| 5. Safe ending | What still has no proof after two rewrites is deleted | `finalize` in `graph.py` |

## An example

The fact is: `F3: Built a Python service for 5,000 orders a day`.

| Claim by the Writer | Result | Who found it |
|---|---|---|
| Built a Python service for 5,000 orders a day | Accepted | – |
| Built a Python service for **50,000** orders a day | Rejected | Code: the number is wrong |
| Built a Python and **Kubernetes** service | Rejected | Code: the skill is not in the fact |
| Built an **award-winning** Python service | Rejected | The model: the fact says nothing about an award |

## The rewrite loop

1. The Writer writes a draft. Every line has `fact_ids`.
2. The Fact-Checker gives each line a verdict: supported or not, with a reason.
3. If a line is rejected, the Writer gets the reason and tries again. This happens **at most twice**.
4. Lines that were already accepted are not sent to the model again. This saves time and money.
5. If something is still rejected, code deletes it.

## Two rules about skills

- "I have **never** used Kubernetes" contains the word Kubernetes, but it is no proof. `shows_skill()` understands this.
- If the job wants Docker and a fact shows Docker, but the Writer forgot it, `add_proven_skills()` adds it.

## Questions you may be asked

**Why do you need both code and a model?**
Code is exact, but it does not understand meaning. A model understands meaning, but it can miss that 5,000 became 50,000. Together they cover more.

**Why does the Fact-Checker not see the job post?**
If it knew what the job wants, it might be too friendly. It sees only the claim and the proof.

**What if the Fact-Checker forgets a line?**
Then the line counts as rejected. Only a clear yes is a yes.

**Can a false line still get through?**
A small exaggeration can, if both layers miss it. We measure this in the evaluation and show the result. Do not say that it is impossible.

**What can the user change?**
The user may edit any line, because it is their CV. The line is marked as edited, and code warns about new numbers and skills.

## Try it

Set `LLM_PROVIDER=fake` and `FAKE_PLANT_FABRICATION=true` in `.env`. The practice model now lies once. Open "Agent activity" and see the lie rejected. Then set both back.
