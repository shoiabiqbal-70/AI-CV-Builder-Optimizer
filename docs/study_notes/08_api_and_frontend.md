# 8. The API and the page

Files: `app/main.py`, `app/api/`, `app/services/session_service.py`, `frontend/src/`

## What it does

The **API** is the door to the program. The **page** in the browser sends requests to it. FastAPI makes the API and also the documentation page at `/docs`.

## The main requests

| Request | Meaning |
|---|---|
| `POST /sessions` | Start with a job post, with or without a CV |
| `POST /sessions/{id}/answers` | Send one answer |
| `PUT /sessions/{id}/profile` | Save corrected facts |
| `POST /sessions/{id}/generate` | Write the CV |
| `GET /sessions/{id}/files/pdf` | Download the CV |
| `DELETE /sessions/{id}` | Delete everything |

## Clean parts

- **Routes** (`routes.py`) only read the request and call the service. There is no logic in them.
- **Service** (`session_service.py`) has the logic: is this step allowed now, is somebody already working on this session?
- **Graph and agents** do the real work.

This makes it easy to test and to change one part without breaking another.

## Safety of a session

There is no login. When a session starts, the browser gets a long random **token**. Every later request must send it. We save only its **hash**, a kind of fingerprint. If someone stole the database, they still could not open a session.

There is also a rate limit: 60 requests a minute and 20 new sessions an hour for one visitor.

## Errors

All errors have the same shape: `code`, `message` and `request_id`.

| Number | Meaning |
|---|---|
| 400 | The input is not usable, such as an empty text |
| 404 | This session does not exist, **or the token is wrong** |
| 409 | Not possible at this step |
| 413, 415 | File too big, or wrong type |
| 422 | The request does not fit the form |
| 429 | Too many requests |
| 503 | The AI model or the database does not answer |

## The page

It is made with **React**. The server says which `stage` the session is in, and `App.jsx` shows the matching screen. So the page and the server always agree. `api.js` holds all requests.

## Questions you may be asked

**Why 404 and not 403 for a wrong token?**
403 would say "this session exists, but it is not yours". A stranger should not learn even that.

**What does `async` give you?**
While one user waits for Gemini, the server can help other users. Slow work such as making a PDF runs in a separate thread for the same reason.

**What happens if a user clicks twice?**
A lock allows one change at a time. The second click gets "Still working on your last request".

**Why is there no login?**
Users can start at once, and a session is deleted after 24 hours. Login is an optional bonus in the brief and is not built.

## Try it

Open `/docs`, choose `POST /sessions`, press "Try it out" and send the example.
