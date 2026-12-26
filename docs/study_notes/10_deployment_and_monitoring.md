# 10. Going online, and watching the system

Files: `Dockerfile`, `render.yaml`, `.github/workflows/tests.yml`, `app/storage/`, `app/observability/`

## The services we use

| Service | Job |
|---|---|
| GitHub | Keeps the code and runs the tests at every push |
| Render | Runs the program online |
| Neon | The Postgres database |
| Gemini | The AI model |
| Langfuse | Shows what the agents did |

## Docker

A **Docker image** is a box with the program and everything it needs. It runs the same way everywhere. Our `Dockerfile` has two stages:

1. Node builds the React page into simple files.
2. Python installs the libraries, takes these files and starts the server.

The finished image does not contain Node, so it is smaller. The program runs as a normal user, not as root. If someone breaks in, they can do less damage.

## From your computer to the internet

1. You push a branch to GitHub.
2. **GitHub Actions** checks the style, runs all tests, builds the page and starts the Docker image.
3. If all is green, the branch is merged into `main`.
4. Render builds the image from `main` and starts it. This is automatic only if Auto-Deploy is on. If not, you click "Manual Deploy".
5. Render calls `/api/v1/health` to see if the program is alive.

`render.yaml` describes the service. The secrets are not in it. `sync: false` means "ask the owner for this value".

## Why two databases?

On your computer the program uses **SQLite**, one simple file. Online it uses **Postgres** at Neon, because the free Render server loses its files when it sleeps. The code chooses: if `DATABASE_URL` is set, it uses Postgres.

The database is an outside service, so it has a time limit too. `Store` tries to connect three times. A query is stopped after 15 seconds.

## Monitoring

`tracing.py` writes down every agent step: which agent, how long, how many tokens, the cost, and the type of an error. **It never writes down CV text.**

These numbers go to three places:

| Place | For what |
|---|---|
| The log in Render | Follow one request with its `request_id` |
| The Monitoring screen (`/metrics`) | Totals for each agent and path |
| Langfuse | One session as a timeline, step by step |

| Word | Meaning |
|---|---|
| Trace | Everything that happened in one request |
| Span | One step in a trace |
| Token | A piece of a word. Models count and charge in tokens |
| Latency | How long something takes |
| p50 | Half of the steps were faster than this. A normal case |
| p95 | 95 of 100 steps were faster. This shows the slow cases |

Practice runs with the fake model are never sent to Langfuse. If Langfuse does not answer, we try once more and then go on. **Monitoring must never stop the user's work.**

## Questions you may be asked

**Why is the first visit slow?**
The free Render server sleeps when nobody uses it. Waking up can take about a minute.

**Why p95 and not only the average?**
An average hides slow cases. If 95 people wait 2 seconds and 5 people wait 60, the average looks fine, but 5 people are unhappy.

**The app is slow. How would you find the reason?**
Open Monitoring, look at p95 for each agent and find the slowest one. Then open that session in Langfuse and look at the steps.

**What would you change for many users?**
Use a paid server that does not sleep and a paid AI key. Count the rate limit in the database and not in memory, because several servers do not share memory. Move the writing of the CV to a job queue.

**What happens if a key leaks?**
Make a new key at the provider, delete the old one and change it in Render. Deleting it from the code is not enough, because Git keeps old versions.

## Try it

Open the Actions page of the repository on GitHub and look at one run. Find the step that starts the Docker image.
