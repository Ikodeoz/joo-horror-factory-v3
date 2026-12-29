# JOO HORROR FACTORY

Mobile-first AI horror-film production studio. The current PWA MVP remains usable as a local prompt workshop while the automated production backend is developed separately.

## Current PWA MVP

- Project setup: title, premise, target duration, format, visual style, language, setting, and horror type.
- Prompt workshop: story/script, shot list, image prompts, video prompts, and sound design.
- Local project persistence in the browser.
- Production notes and checklist.
- Export project data as JSON.
- Offline shell caching through a service worker.

## Backend foundation

The FastAPI backend is in `backend/`. It currently provides:
- `GET /health` — service health check.
- `POST /api/jobs` — validate and persist a production job as `queued`.
- `GET /api/jobs/{job_id}` — retrieve one job.
- `GET /api/jobs?limit=20` — list recent jobs.

The backend does **not** yet generate scripts, call AI providers, render video, or run a background worker. A `queued` response means only that the job record was saved; it does not mean production has started or completed.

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

GitHub Actions is configured to run the backend tests on pushes and pull requests targeting `feat/auto-production-foundation`.

## Security and privacy

- Never commit real API keys or the server's `.env` file.
- Provider credentials must remain server-side.
- The current PWA stores project data in browser local storage.
- The backend currently stores job metadata in SQLite. It is not yet a deployed cloud service.

## Development

The current static PWA baseline is on `build/mvp-studio`. Automated-production foundation work is isolated on `feat/auto-production-foundation`; do not merge it into `main` until the backend is tested and the end-to-end workflow is verified.
