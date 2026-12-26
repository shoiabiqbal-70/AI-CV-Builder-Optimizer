# 4. The interview

Files: `app/agents/interviewer.py`, `app/agents/interview_policy.py`

## What it does

It asks the user for facts that are missing. The work is split in two:

| Part | Who does it | Why |
|---|---|---|
| Writing the question, understanding the answer | AI (`interviewer.py`) | Language is difficult for code |
| Choosing the topic, counting, stopping | Code (`interview_policy.py`) | Rules must always hold |

**The AI can never make the interview longer.** This is the key sentence of this note.

## Step by step

1. **Plan.** Path A (`plan_build`) starts with work history, then must-have skills, education and results. Path B (`plan_optimize`) asks only about missing skills and missing dates.
2. **Choose.** `choose_next()` takes the next open topic. If the limit is reached, it returns nothing, and the interview ends.
3. **Ask.** The Interviewer writes the question. For past jobs and dates, code uses fixed words, because the model once asked about the wrong job.
4. **Wait** for the user.
5. **Read.** `read_answer()` finds facts in the answer. They need a quote, exactly as in the CV Parser.
6. **Update.** `after_answer()` closes the topic, or uses one of the few extra tries.

## What happens with difficult answers

| Answer | Reaction |
|---|---|
| "a bit" (vague) | One follow-up question, then move on |
| "I don't have it" | Accept it. Maybe ask once about something related |
| "I like football" (off topic) | One friendly reminder, then skip the topic |
| "I'd rather not say" | Leave it out |
| 2019 in the CV, 2020 in the answer | Show both dates. **The user chooses, never the system** |
| "I have never had a job" | Ask about projects and volunteer work instead |
| Many times "no" | After three missing skills, ask about the rest in one question |

Limits: 12 questions in Path A and 5 in Path B.

## Questions you may be asked

**How do you know that the interview always stops?**
Each question adds one to `asked`. `choose_next()` never goes past the limit. A test gives four kinds of useless answers and checks that it stops.

**Why does the AI not decide when it has enough?**
It could go on forever, or stop too early. A number in code cannot be talked into one more question.

**How do you stop asking about something the user already said?**
`_close_answered_topics()` looks through all facts. If Docker was already mentioned, the Docker topic is closed.

## Try it

Change `max_questions_build` to 3 in `config.py`, start the app and count the questions. Then change it back.
