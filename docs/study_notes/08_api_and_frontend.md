# API and page

Files: `main.py`, `api/`, `frontend/`

## What to know

- Routes read the request and call the service. There is no logic in them.
- One handler turns every `AppError` into the same JSON shape.
- Each session has a secret token. Only its hash is stored.
- The page shows the screen that matches the server's `stage`.

## Questions you may be asked

**Why 404 for a wrong token and not 403?**
403 would confirm that the session exists.

**Why is a file downloaded with JavaScript?**
A normal link cannot send the token header.
