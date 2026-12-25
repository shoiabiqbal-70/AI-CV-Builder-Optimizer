# Settings, data models and the AI client

Files: `config.py`, `schemas.py`, `errors.py`, `llm/client.py`

## What to know

- `Settings` reads environment variables once. A secret is never written in the code.
- `schemas.py` holds every object that agents exchange. Pydantic checks each one, so an agent cannot pass on broken data.
- `HTTPLLMClient.complete()` asks for JSON, checks it, and shows the model its mistake once if it is wrong.
- `_call()` retries timeouts, rate limits and server errors, but not a wrong key, because that cannot fix itself.

## Questions you may be asked

**Why call the provider over HTTP and not with an SDK?**
One request type is needed. Fewer dependencies, and tests can replace the network with scripted replies.

**What happens if the model returns bad JSON twice?**
The client raises `ServiceUnavailable`, and the API returns 503.

**How would you change provider?**
Set `LLM_PROVIDER`. Agents ask only for a "fast" or "strong" model.
