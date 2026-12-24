# Kareer

Kareer is a conversational job-search workspace with an India-oriented interface. It combines an AI career assistant, evidence-backed job matching, resume comparison and a browser-local application tracker.

**[Open the sample demo](https://arpit-voice.github.io/kareer/)** · The public demo is a static, sample-only experience; live AI features run with the configured backend described below.

## What works

- The Python/FastAPI backend uses a language model with tools to capture search preferences and find jobs.
- Job ingestion reads public Greenhouse, Lever and Ashby boards. PostgreSQL full-text search and pgvector similarity are fused, filtered and reranked. Explanations include quotes checked against the posting.
- Resume comparison sends the selected job description and user-provided resume text to the configured Groq model, and asks for grounded strengths, gaps and suggestions. Avoid including sensitive information.
- Saved job stages live only in the browser on the current device; they do not submit applications.
- Sample mode uses fictional jobs, a scripted conversation and a simple local keyword comparison. It does not make AI calls or show live job data. Switch to connected mode to use the backend.

The lightweight hosted configuration uses full-text retrieval and model reranking, rather than vector search, to fit the free service's memory limits. On the first startup it seeds India-located jobs from a small set of public boards; this is a limited snapshot, not a comprehensive or continuously refreshed feed. The public demo uses a conservative in-memory shared model-request budget; it is not production-grade authentication or abuse prevention. Avoid entering personal or confidential information. Chat sessions are stored in the database and old sessions are removed when a new session is created after 24 hours.

## Run locally

Requires Docker and a Groq API key. Copy `.env.example` to `.env`, supply `GROQ_API_KEY`, and run:

```sh
docker compose up --build
```

Open http://localhost:8000. Ingestion runs on startup and refreshes daily. The first embedding run can take several minutes. The free model tier can impose rate limits and significant latency. The selected boards are not comprehensive, so India coverage varies over time.

The frontend can also be run independently with Node 20.19+ or 22.12+:

```sh
cd frontend
npm ci
npm run dev
```

When the API is unavailable, the frontend falls back to sample mode. Do not commit `.env` or API keys. `docker-compose.yml` is for local development; its database credentials are not suitable for public deployment.

## Tests and limitations

Run backend tests with `cd backend && pytest` after installing `requirements-dev.txt`. The existing test suite mocks model calls. Model output and match quality can be wrong, and users should verify the original posting. Profile and ranking evaluations are in `backend/evals`; previous results are not a guarantee of current quality. The hosted frontend requires a separately configured backend to provide live AI features.
