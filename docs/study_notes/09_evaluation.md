# 9. The evaluation

Files: `evals/`, results in `EVAL.md`

## What it does

Tests show that the code works. The **evaluation** shows how good the CVs are with the real AI model. These are two different things. Know the difference.

## The parts

| Part | Simple meaning |
|---|---|
| Golden set (`cases.py`) | 15 invented people: 8 for Path B and 7 for Path A, with hard cases |
| Simulated candidate | An AI that plays the user. It may use only a hidden fact sheet |
| Claim judge | An AI that checks if each line is true |
| Quality judge | An AI that scores the CV like a recruiter, from 1 to 5 |
| Metrics (`metrics.py`) | Code that counts everything |

## The three configurations

| Configuration | What it shows |
|---|---|
| Five agents | Our system |
| One agent | Is a team really better than one agent? |
| Five agents without the Fact-Checker | How many false lines does the Fact-Checker stop? |

15 cases x 3 configurations = **45 runs**.

## The numbers

| Metric | Question it answers |
|---|---|
| **Fabrication rate** | How many lines are not true? The goal is 0%. The most important number |
| Fact preservation | Are employers, titles and dates still exactly right? |
| ATS score before and after | Does the CV fit the job better now? |
| Interview efficiency | How many questions, and how much was found? |
| CV quality | Does it read well? |
| Cost and latency | How much money and time? |

## Can we trust a judge that is also AI?

Not blindly. So:

1. Code checks numbers, skills, employers and dates first. The judge gets only the rest.
2. The judge does not see what our Fact-Checker said.
3. **You** label at least 10 lines yourself. `python -m evals.agreement` shows how often the judge agrees with you.

## Questions you may be asked

**Why not use the Fact-Checker as the judge?**
It would give marks to its own work.

**Why invented people?**
Real CVs are private. We also know the full truth about invented people, so we can count mistakes exactly.

**Which configuration won, and why?**
Learn this from the tables in `EVAL.md` after the last run. Also say where the other configurations were better, such as cost or speed. An honest answer is stronger than a perfect one.

**What did you change because of the evaluation?**
Read the failure table in `EVAL.md`. Choose two problems and explain the reason and the fix.

**What are the limits of your evaluation?**
Only 15 cases, all invented, and the Writer, the checker and the judge are models from the same company. They may share the same blind spots.

## Try it

`LLM_PROVIDER=fake python -m evals.run --cases b1_strong_backend` runs one case without Gemini. Those numbers mean nothing, but you see how it works. In PowerShell, write `$env:LLM_PROVIDER='fake'` first, on its own line.
