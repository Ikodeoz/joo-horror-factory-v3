# Backend server deployment

This repository now includes a container image definition for the FastAPI
backend. It is a packaging baseline, not a public deployment: the API does not
yet have user authentication, rate limiting, or a production worker queue.

## Required persistent storage

Mount a persistent volume at `/data`. The container stores:
- SQLite job and screenplay database: `/data/joo_factory.sqlite3`
- Generated MP3 files: `/data/audio/`

Do not deploy with ephemeral container storage if you need jobs and generated
audio to survive restarts or redeployments. Back up the persistent volume.

## Build and run

From the repository root:

```bash
docker build -t joo-horror-factory-api .
docker run --rm -p 8000:8000 \
  -v joo-horror-data:/data \
  -e LLM_BASE_URL="https://YOUR_PROVIDER/v1" \
  -e LLM_API_KEY="SET_ON_SERVER_ONLY" \
  -e LLM_MODEL="YOUR_MODEL_ID" \
  -e ELEVENLABS_API_KEY="SET_ON_SERVER_ONLY" \
  -e ELEVENLABS_VOICE_ID="YOUR_VOICE_ID" \
  joo-horror-factory-api
```

Then check `http://localhost:8000/health`. Never put real credentials in
Docker build arguments, source files, GitHub commits, screenshots, or the PWA.

## Hosting platform settings

For a container-based host:
- Build context: repository root.
- Dockerfile: `Dockerfile`.
- Start command: use the image default.
- Health check path: `/health`.
- Persistent disk mount: `/data`.
- Set provider credentials as encrypted environment variables / secrets.
- Keep the service private until authentication and rate limiting are added.

## Before public launch

The current API is not safe to expose to the public internet yet. The next
deployment-hardening tasks are API authentication, request rate limiting,
CORS policy for the eventual PWA origin, secret rotation, backup/restore
verification, and a background job worker. Do not share a public production
URL or connect the PWA to this API until those tasks are completed.

The current Docker image includes FFmpeg for the later media-assembly stage,
but no video rendering pipeline is implemented yet.
