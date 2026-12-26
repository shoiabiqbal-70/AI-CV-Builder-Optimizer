# 6. The graph

Files: `app/graph.py`, `app/services/session_service.py`, `app/storage/checkpoints.py`

## What it does

The graph is the plan of the work. It says which step comes next, when to wait for the user, and when to repeat something. We use the library **LangGraph**.

## The whole way

```
START
  |-- with a CV: Job Analyst AND CV Parser at the same time (Path B)
  |-- without a CV: only the Job Analyst (Path A)
plan_interview
ask_question -> wait_for_answer (PAUSE) -> record_answer --+
     ^------------- more questions? -----------------------+
review_profile (PAUSE: the user checks the facts)
writer -> fact_checker --+
  ^--- something rejected? (at most 2 times)
finalize -> END
```

There are **two loops** (interview and rewrite) and **two pauses** (answer and review). Both loops have a limit.

## The most important ideas

**State.** `CVState` is one big dictionary: job, facts, interview, draft and so on. A node returns only the keys it changed. LangGraph puts them into the state.

**Pause.** `interrupt()` stops the graph. The API answers the browser, and nothing runs while the user thinks. Later, `Command(resume=...)` goes on from there.

**Checkpointer.** After every step, the state is saved in the database. If the server restarts, the interview goes on at the same question.

**Router.** `route_by_input()` is normal code. Is there a CV? Then Path B. If not, Path A. No AI is needed for that.

## Three details that show you understand it

1. When a paused node continues, it runs **again from its first line**. So `wait_for_answer` does nothing except wait. If it also wrote the question, the question could change.
2. Job Analyst and CV Parser both write to `events` at the same time. `operator.add` joins both lists. Without it, LangGraph would report an error.
3. If the AI fails after an answer, the answer is already saved. `ainvoke(None)` means "go on from the step that failed". The user does not have to type it again.

## Questions you may be asked

**Why LangGraph and not CrewAI?**
We need to stop at an exact step, wait for a person and save everything. LangGraph has this built in. CrewAI is more about agents that talk to each other.

**Why no "manager" agent that chooses the next step?**
The order is always the same. A manager would cost one more AI call per step and could choose wrongly.

**How do you keep two users apart?**
Each session has its own `thread_id`. A test lets five users work at the same moment and checks that each gets only their own CV.

**What is "human in the loop" here?**
The user answers the questions, and must check and confirm the facts before any CV is written.

## Try it

Start an interview, stop the server, start it again and reload the page. The same question is still there.
