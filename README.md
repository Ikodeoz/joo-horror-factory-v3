# JOO HORROR FACTORY

Mobile-first AI horror-film production studio. The current PWA MVP remains usable as a local prompt workshop while the automated production backend is developed separately.

## Current PWA MVP

- Project setup and manual prompt workshop.
- Browser-local project persistence and JSON export.
- Offline shell caching through a service worker.

## Backend API

The FastAPI backend is in `backend/`:
- `GET /health` — service health check.
- `POST /api/jobs` — validate and persist a production job as `queued`.
- `GET /api/jobs/{job_id}` — retrieve one job.
- `GET /api/jobs?limit=20` — list recent jobs.
- `GET /api/jobs/{job_id}/story-prompt` — inspect the provider-neutral screenplay prompt.
- `POST /api/jobs/{job_id}/generate-story` — call the configured server-side LLM, validate its JSON, and persist the story plan.
- `GET /api/jobs/{job_id}/story` — retrieve a validated, persisted story plan.

A job is marked `story_ready` only after the screenplay passes schema, scene-count, and exact-duration validation. This does not mean video production has started. Video generation, voice generation, assembly, background workers, cloud deployment, and PWA integration are not implemented yet.

## Configure a language-model provider

Copy `backend/.env.example` to a private `.env` on the backend host and set:
- `LLM_BASE_URL` — base URL for an OpenAI-compatible Chat Completions API.
- `LLM_API_KEY` — provider API key.
- `LLM_MODEL` — model identifier.

Never commit real credentials or place them in frontend code. Without all three settings, story generation returns HTTP 503 instead of fabricating an output.

## Local backend development

From the `backend` directory:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Run API tests:

```bash
pytest -q
```

GitHub Actions is configured to run backend tests on pushes and pull requests targeting `feat/auto-production-foundation`. A successful run has not yet been verified.

## Security and privacy

- Provider credentials remain server-side.
- The current PWA stores project data in browser local storage.
- The backend stores job metadata and validated story plans in SQLite.
- This backend is not yet deployed as a cloud service.

## Development branches

The current static PWA baseline is on `build/mvp-studio`. Automated-production foundation work is isolated on `feat/auto-production-foundation`; do not merge it into `main` until backend tests and end-to-end workflow are verified.
