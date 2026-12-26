# Study notes: start here

These notes explain the whole project in simple English. Read them with the code open beside you.

## The project in one minute

> "Proovita writes a CV for one job. The user can answer questions (Path A) or upload an old CV (Path B). Five AI agents do the work. Every line in the CV must point to a fact the user really gave. Code checks this first, then a second AI model checks the meaning. If a line has no proof after two rewrites, code deletes it."

Learn to say this in your own words. It answers the most likely first question: "What did you build?"

## The way of one request

```
Page  ->  API route  ->  Session service  ->  Graph  ->  Agent  ->  AI client  ->  Gemini
          routes.py      session_service.py   graph.py   agents/    llm/client.py
```

The answer comes back the same way. Each part knows only the next one.

## Reading order

| Day | Read | The most important idea |
|---|---|---|
| 1 | [01](01_setup_and_client.md), [06](06_graph.md) | How the parts connect, and how the graph pauses |
| 2 | [03](03_analyst_and_parser.md), [04](04_interview.md) | A fact needs proof, and code decides when to stop |
| 3 | [05](05_writer_and_fact_checker.md) | **The heart of the project.** Read it twice |
| 4 | [02](02_parsing_and_guardrails.md), [07](07_scoring_and_rendering.md) | Safety, privacy and the score |
| 5 | [09](09_evaluation.md) | How we measure the quality |
| 6 | [08](08_api_and_frontend.md), [10](10_deployment_and_monitoring.md) | How it runs online |
| 7 | [11](11_practice.md) | Answer the questions aloud, without looking |

## How to study one note

1. Read "What it does".
2. Open the code it names and find each step.
3. Close the note and explain it aloud, as if to a friend.
4. Do the "Try it" part. Changing something small and seeing what happens teaches more than reading.

If you cannot explain a part after this, ask about it, or write down that you did not understand it. The brief says that a part you do not understand should not be in the project.

## Words you need everywhere

| Word | Simple meaning |
|---|---|
| Agent | One AI worker with one job, its own prompt and a fixed form for its answer |
| Prompt | The written instructions for the AI model |
| Pydantic model | A form with named fields. Data that does not fit is refused |
| Structured output | The AI must answer as JSON that fits such a form, not as free text |
| State | Everything the program remembers about one session |
| Node | One step in the graph |
| Fact | One true thing about the user, with a source and a quote |
| Claim | One line that the AI wants to print on the CV |
| Fabrication | A claim that is not true or has no proof |
| Human in the loop | The program stops and waits for a person to decide |
