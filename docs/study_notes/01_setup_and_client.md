# 1. Settings, forms and the AI client

Files: `app/config.py`, `app/schemas.py`, `app/errors.py`, `app/llm/client.py`

## What it does

This is the base that everything else stands on. It holds the settings, describes the data, and is the only place that talks to the AI model.

## Settings (`config.py`)

- The class `Settings` holds every number and choice, such as "at most 12 questions".
- Secrets such as the Gemini key come from **environment variables**. On your computer they are in the `.env` file. Online they are in Render. They are never in the code.
- An agent asks for a "fast" or a "strong" model. Only `config.py` knows the real model names, so changing the model means changing one file.

## Forms (`schemas.py`)

Every answer from an agent must fit a Pydantic model. For example, `JobProfile` has a title, must-have skills and nice-to-have skills. If the AI sends something else, it is refused.

`AgentOutput` forgives small mistakes. If the AI sends `null`, the normal empty value is used. A small mistake should not stop the whole program.

## The AI client, step by step (`HTTPLLMClient`)

1. `build_messages()` puts our rules in the **system message** and the user's text in the **user message**. The user's text is inside tags and is called data.
2. `_call()` sends the request to Gemini.
3. If the network fails, the server is busy (429) or broken (5xx), it waits and tries again. It tries at most three times.
4. If the key is wrong (4xx), it stops at once. Trying again cannot help.
5. `complete()` checks the JSON with Pydantic. If it is wrong, the model sees its mistake and gets **one** more chance.
6. If that fails too, the user gets a clear message and an error 503.

**Fallback:** if the "strong" model does not answer, the "fast" model does the job for five minutes. The user gets a CV and not an error.

## Questions you may be asked

**Why do you send plain HTTP requests and not use Google's library?**
We need only one type of request. One library less can break, and tests can replace the network with ready answers.

**What is the difference between a retry and a repair?**
A retry is for the network: the same question again. A repair is for a wrong answer: we show the model what was wrong.

**What happens when the free daily limit is used up?**
Gemini tells us to wait for hours. The code sees a wait longer than one hour, stops at once and says "please try again tomorrow".

**Why is the temperature 0.2?**
Temperature is how freely the model chooses words. We want it to stay close to the facts, so it is low.

**How do the tests work without a key?**
`FakeLLM` follows simple rules instead of using AI. It has the same `complete()` function, so the agents do not notice the difference.

## Try it

Set `LLM_PROVIDER=fake` in `.env` and start the app. Everything works without Gemini. Then set it back.
