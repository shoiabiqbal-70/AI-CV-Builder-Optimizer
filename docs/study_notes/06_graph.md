# The graph

Files: `graph.py`, `services/session_service.py`

## What to know

- Nodes return only the keys they change. LangGraph merges them and saves the result.
- `interrupt()` pauses. The API returns, and `Command(resume=...)` continues later with the saved state.
- On resume, a node runs again from its first line. That is why `wait_for_answer` does nothing except wait.
- `ainvoke(None)` continues from a failed step.

## Questions you may be asked

**Why is `ask_question` a separate node from `wait_for_answer`?**
Otherwise resuming would call the model again and could change the question.

**How is state kept apart for two users?**
Each session has its own `thread_id`.

**Why does `events` use `operator.add`?**
Two parallel agents write to it in the same step, and the reducer joins both lists.
