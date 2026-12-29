# JOO HORROR FACTORY V3 — Auto Production Architecture

## Product decision

- Cost policy: flexible; prefer free tiers, allow paid providers when quality or reliability materially improves.
- Production mode: automatic end-to-end after the user submits a story idea and confirms the estimated cost.
- Primary interface: the existing mobile-first PWA.
- Development source of truth: this repository. Work on feature branches; do not replace the current MVP in place.

## Current baseline

The existing MVP is a static PWA:
- `index.html`
- `manifest.webmanifest`
- `sw.js`
- Browser-local project storage and manual prompt workflow.

The current app does not have a backend, persistent cloud database, provider credentials, or automated rendering. Those are new capabilities and must be introduced incrementally.

## Target architecture

1. **PWA frontend** — project creation, production settings, job progress, review, and final downloads.
2. **Backend API** — authentication, project/job orchestration, provider adapters, status events, retries, and cost estimates.
3. **Database** — users, projects, scenes, assets, production jobs, provider usage, and job events.
4. **Object storage** — generated images, video clips, voice files, sound effects, and final MP4 files.
5. **Story engine** — screenplay, scene breakdown, shot list, character bible, prompts, and continuity metadata.
6. **Visual engine** — pluggable image/video/3D providers. Do not hard-code a provider before evaluating quality, cost, licensing, and API access.
7. **Audio engine** — direct ElevenLabs API integration for voice generation. Existing Claude-to-ElevenLabs access is not automatically callable from the PWA; a supported API or explicit connector is required.
8. **Assembly engine** — FFmpeg-based audio/video assembly, subtitles, aspect ratio, and export.
9. **Worker queue** — asynchronous processing, retries, timeouts, idempotency, and failure recovery.

## Automatic production flow

1. User submits an idea and production settings.
2. Backend creates a job and estimates cost.
3. Job runs the story engine and persists a structured scene plan.
4. Visual and audio tasks run per scene, with bounded concurrency.
5. Assembly combines completed assets into the requested format.
6. Validation checks duration, dimensions, audio presence, and file integrity.
7. Final output and production report are saved to the project library.

The user should only need to intervene when a provider fails, a cost threshold is exceeded, or an explicit content/quality approval is configured.

## Safety, security, and cost controls

- Provider API keys must remain server-side and must never be embedded in frontend JavaScript or committed to Git.
- Use environment variables or a managed secret store.
- Estimate and display provider costs before starting a job; enforce a configurable per-film budget ceiling.
- Record provider, model, duration, usage, and estimated/actual cost per job.
- Use retries with limits and avoid duplicate charges through idempotency keys.
- Do not claim a scene is 3D unless the selected provider/renderer actually outputs 3D assets or a verified 3D-rendered result.
- Respect provider terms, content policies, output licensing, and storage retention requirements.

## Incremental implementation plan

### Phase 1 — Foundation
- Define API contracts and job lifecycle.
- Add backend health endpoint and persistent job records.
- Add secure configuration and provider adapter interfaces.
- Keep the existing PWA functional if the backend is unavailable.

### Phase 2 — Story engine
- [x] Define a provider-neutral structured screenplay JSON contract.
- [x] Add a job-specific prompt endpoint with exact scene-duration allocation.
- [x] Add a server-side OpenAI-compatible Chat Completions adapter configured only through environment variables.
- [x] Validate generated screenplay JSON, exact scene count, and exact scene durations.
- [x] Persist the validated story plan in SQLite and expose a read endpoint.
- [x] Prevent duplicate simultaneous story-generation requests and reuse an already completed story instead of charging for a duplicate request.
- [ ] Add provider-specific cost estimation, robust background execution, and user-facing production UI.

### Phase 3 — Audio engine
- [x] Integrate ElevenLabs Text-to-Speech through server-side credentials.
- [x] Generate and store narration/dialogue MP3 assets per scene, with metadata and download endpoints.
- [ ] Verify the integration with a real ElevenLabs account and selected Indonesian voice.
- [ ] Add music, ambience, sound effects, and final audio mixing.

### Phase 4 — Visual engine
- Benchmark candidate providers with the same 10–15 second test scene.
- Compare consistency, motion quality, 3D appearance, cost, API access, and commercial-use terms.
- Select a provider only after a successful end-to-end test.

### Phase 5 — Assembly and automation
- Add FFmpeg assembly worker, progress events, validation, retry handling, and final export.
- Add end-to-end production button and project asset library.

## First acceptance test

Produce a 10–15 second vertical proof-of-concept for “Rumah yang Selalu Mengetuk”:
- stylized 3D cinematic horror,
- one consistent young adult character,
- one old-house bedroom/hallway environment,
- visible character motion and deliberate camera movement,
- Indonesian voice-over,
- ambience and sound effects,
- final MP4 at 1080x1920 (or the closest provider-supported resolution).

The proof-of-concept must be rendered and inspected before the pipeline is expanded to a full three-minute film.


## Story engine contract (current implementation)

`GET /api/jobs/{job_id}/story-prompt` returns a provider-neutral prompt,
a structured JSON output contract, and exact scene-duration allocation.
It prepares the AI request but does not call a model or create a screenplay.
The response explicitly reports that a provider is required and not configured.
Next: add a server-side provider adapter, validate returned JSON, and persist
the generated story plan.


## Language-model adapter (current implementation)

Set `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` on the backend host.
The adapter calls an OpenAI-compatible `/chat/completions` endpoint, requests
JSON output, validates the result against the screenplay schema, and persists
only validated plans. API keys are never returned to clients or embedded in
the PWA. If configuration is absent, generation returns HTTP 503 rather than
fabricating a screenplay.

Endpoints:
- `POST /api/jobs/{job_id}/generate-story` — generate and validate the screenplay.
- `GET /api/jobs/{job_id}/story` — retrieve the persisted screenplay.
- Job status becomes `story_ready` only after validation and persistence.
  This status means the story plan is ready; it does not mean video production
  or rendering has started.


## Story-generation request safety

The story-generation endpoint claims a job through an atomic status update.
Requests received while a job is already planning return HTTP 409, preventing
parallel calls to the language-model provider. If a validated story already
exists, the endpoint returns the saved story with `reused: true` instead of
calling the provider again. Failed jobs remain eligible for an explicit retry.

## ElevenLabs audio adapter (implemented; real-account verification pending)

The backend adapter calls the official ElevenLabs Text-to-Speech endpoint
`POST /v1/text-to-speech/{voice_id}` with the `xi-api-key` header and stores
returned MP3 bytes on the backend host. The default model is
`eleven_multilingual_v2`; the output format defaults to `mp3_44100_128`.
The model, voice ID, output format, and storage directory are configurable
through server environment variables.

Endpoints:
- `POST /api/jobs/{job_id}/generate-audio` — generate per-scene MP3s for
  screenplay scenes with non-empty dialogue/voice-over text.
- `GET /api/jobs/{job_id}/audio` — list generated audio asset metadata.
- `GET /api/jobs/{job_id}/audio/{scene_number}` — download one MP3.

The endpoint requires a persisted validated story, guards against duplicate
in-progress requests, and reuses saved audio when the job is already
`audio_ready`. It does not generate music, ambience, or sound effects and
does not assemble the final film. A successful mocked test does not establish
that a real API key, voice, account quota, or Indonesian pronunciation has
been verified.
