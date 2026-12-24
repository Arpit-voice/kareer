# Kareer AI

Kareer AI is a conversational job-search workspace with an India-oriented interface. It combines an AI career assistant, evidence-backed job matching, resume comparison and a browser-local application tracker.

**[Open Kareer AI](https://arpit-voice.github.io/kareer/)** · The public site connects to the hosted backend when available and falls back to sample mode otherwise. The demo does not yet support accounts or sign-in.

## What works

- The Python/FastAPI backend uses a language model with tools to capture search preferences and find jobs.
- Upload a text-based PDF, DOCX or TXT resume (up to 2 MB). Kareer AI extracts a suggested profile, which the candidate can review and edit before saving. The extracted background and skills are used in later career guidance and matching.
- Job ingestion reads public Greenhouse, Lever and Ashby boards. PostgreSQL full-text search and pgvector similarity are fused, filtered and reranked. Explanations include quotes checked against the posting.
- Resume comparison sends the selected job description and user-provided resume text to the configured Groq model, and asks for grounded strengths, gaps and suggestions. Avoid including sensitive information.
- Editable preferences include roles, locations, skills, seniority, internship preference, remote work, career stage, availability and pay expectations. The tracker provides board and list views, with stages saved only in the browser on the current device; it does not submit applications.
- Sample mode uses fictional jobs, a scripted conversation and a simple local keyword comparison. It does not make AI calls or show live job data. Switch to connected mode to use the backend.

The lightweight hosted configuration uses full-text retrieval and model reranking, rather than vector search, to fit the free service's memory limits. It refreshes India-located postings from the configured public company boards on startup and every six hours while the server is running. A free service can sleep, so refreshes may be delayed. Successful refreshes update listings and mark missing jobs closed; failed feeds leave their records unchanged. Search excludes listings not checked in the past 48 hours. This is a limited collection of company boards, not a comprehensive job market or a guarantee that a posting is still open.

Resume analysis sends extracted text to Groq. Uploads are processed temporarily and may be spooled to temporary server storage by the web framework; the raw file is not kept as a resume file. Extracted text is returned to the browser until refresh, and the candidate-reviewed profile is stored with the chat session if saved. The service has no account-based authentication and uses an in-memory shared AI request budget, which is not production-grade abuse prevention. Avoid personal or confidential information. Chat sessions are stored in the database and old sessions are removed when a new session is created after 24 hours.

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
