# Job Analyst and CV Parser

Files: `agents/job_analyst.py`, `agents/cv_parser.py`, `agents/evidence.py`

## What to know

- Both agents only read. Code decides what is stored.
- `add_findings()` keeps a job only if the employer and title are in the CV word for word. A fact needs an exact quote, and its numbers must be in the text.
- A date that is not in the text is left blank, and the interview asks about it.

## Questions you may be asked

**What if the model misreads the CV?**
The item fails the evidence check, is dropped, and is listed for the user.

**Why run both agents in parallel?**
Neither needs the other's result, so the user waits for the slower one only.
