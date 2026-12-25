# The interview

Files: `agents/interviewer.py`, `agents/interview_policy.py`

## What to know

- The agent words questions and reads answers. The policy, which is plain code, picks topics and stops the interview.
- `choose_next()` returns nothing when the limit is reached. This is the hard stop.
- `after_answer()` closes the topic or uses up a limited retry, so progress is certain.

## Questions you may be asked

**How do you know the interview always ends?**
Each question adds one to `asked`, and `choose_next()` refuses to go past `limit`. A test gives four kinds of useless answers and checks this.

**What happens when dates conflict?**
A conflict topic goes to the front, and the user picks the right date.
