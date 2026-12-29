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
- `POST /api/jobs/{job_id}/generate-audio` — generate one ElevenLabs narration MP3 per scene with dialogue/voice-over.
- `GET /api/jobs/{job_id}/audio` — list generated scene-audio assets.
- `GET /api/jobs/{job_id}/audio/{scene_number}` — download one generated MP3.

A job is marked `story_ready` only after the screenplay passes schema, scene-count, and exact-duration validation. This does not mean video production has started. Video generation, final audio/video assembly, background workers, cloud deployment, and PWA integration are not implemented yet. ElevenLabs per-scene speech generation is implemented behind server-side configuration, but has not been tested with a real account/key.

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

GitHub Actions is configured to run backend tests on pushes and pull requests targeting `feat/auto-production-foundation`. The story/audio provider adapter and endpoint tests have passed in GitHub Actions; the Docker image itself has not yet been built or deployed.

## Security and privacy

- Provider credentials remain server-side.
- The current PWA stores project data in browser local storage.
- The backend stores job metadata and validated story plans in SQLite.
- This backend is not yet deployed as a cloud service.

## Development branches

The current static PWA baseline is on `build/mvp-studio`. Automated-production foundation work is isolated on `feat/auto-production-foundation`; do not merge it into `main` until backend tests and end-to-end workflow are verified.

## Configure ElevenLabs audio

Set these values privately on the backend host (never in the PWA or Git):
- `ELEVENLABS_API_KEY` — API key with text-to-speech access.
- `ELEVENLABS_VOICE_ID` — selected voice ID.
- `ELEVENLABS_MODEL_ID` — defaults to `eleven_multilingual_v2`.
- `ELEVENLABS_OUTPUT_FORMAT` — defaults to `mp3_44100_128`.
- `AUDIO_OUTPUT_DIR` — server directory for generated MP3 assets.

The audio endpoint reads the validated screenplay and generates an MP3 for each scene with non-empty dialogue/voice-over text. Assets are stored on the backend host and can be listed or downloaded through the API. This is not yet a final mixed soundtrack: ambience, music, sound effects, subtitles, and video assembly are separate future steps. Repeated requests reuse completed assets rather than generating them again.

## Server deployment

See [docs/server-deployment.md](docs/server-deployment.md) for the Docker image,
persistent storage requirements, environment-variable setup, and pre-launch
security checklist. The API must remain private until authentication and rate
limiting are implemented.
