# Writer and Fact-Checker

Files: `agents/writer.py`, `agents/fact_checker.py`, `text_match.py`

## What to know

- The Writer returns ids for jobs. It has no field in which to write an employer or a date.
- `check_with_code()` tests cited ids, the right job, wording, numbers and skills.
- The model then judges the meaning of what is left. It sees a claim and its evidence only.
- If the model skips a claim, the claim is rejected.

## Questions you may be asked

**Why two checks?**
Rules are exact but cannot read. A model can read but may miss a changed number.

**Why hide the job from the Fact-Checker?**
Knowing what the job wants could make it more generous.

**What if the Writer lies every time?**
After two rewrites, code deletes the claim. `test_rewrite_loop_stops_and_the_claim_is_deleted` shows it.
