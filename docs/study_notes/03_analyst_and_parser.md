# 3. Job Analyst and CV Parser

Files: `app/agents/base.py`, `job_analyst.py`, `cv_parser.py`, `evidence.py`

## What it does

The **Job Analyst** reads the job post and lists what the job needs. The **CV Parser** reads the old CV and copies out facts. Both only read. They do not decide anything.

## How every agent is built (`base.py`)

An agent has a name, a model type ("fast" or "strong") and one job. `ask()` loads the prompt file, sends the data and gets back a checked form. The prompts are in `app/prompts/`, with a version in the name, such as `cv_parser.v1.md`.

## The most important idea: a fact needs proof

The AI can misread a CV. So its answer is only a **suggestion**. `add_findings()` in `evidence.py` decides what becomes a fact:

- A job is kept only if the employer and title are really in the CV text.
- A fact needs an exact **quote** from the CV.
- A number must be in the text too.
- A date that is not in the text is left empty. The interview asks about it later.

What fails is dropped, and the user sees a list of dropped items. Nothing disappears in secret.

Each fact gets an id such as `F3` and remembers its source: the place and the quote. The Writer must use these ids later.

## Real problems we found and fixed

| Problem | Fix |
|---|---|
| In a six-page CV, the model skipped all 81 bullets | `add_missed_bullets()` lets code read the bullets the model missed |
| Someone had two jobs at one employer, and a task went to the wrong one | `_owner()` looks at where the text stands. If it is still unclear, it does not guess |

These are good examples if you are asked "What went wrong in your project?"

## Questions you may be asked

**Why do both agents run at the same time?**
Neither needs the other's answer. The user waits only for the slower one, not for both.

**Why is the Job Analyst an agent and not code?**
Job posts are written in many ways. Deciding whether "Docker would be great" is a must-have needs reading, and AI is good at that.

**What if the model invents a job that is not in the CV?**
Code does not find the employer in the text, so the job is dropped.

## Try it

Open `notebooks/02_cv_parser.ipynb`. Find the line that prints the dropped items.
