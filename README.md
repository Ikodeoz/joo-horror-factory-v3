# JOO HORROR FACTORY

Free AI-assisted horror video production studio. Built as a lightweight, mobile-friendly PWA with a zero-cost ChatGPT-assisted workflow.

## Current MVP

- Project setup: title, premise, target duration, format, visual style, language, setting, and horror type.
- Prompt workshop: story/script, shot list, image prompts, video prompts, and sound design.
- Local project persistence in the browser.
- Production notes and checklist.
- Export project data as JSON.
- Offline shell caching through a service worker.

## Run

Open `index.html` through a static web host (for example GitHub Pages). The service worker requires HTTPS or localhost. No API key or paid AI endpoint is used: copy a generated prompt into ChatGPT, then paste the result into Production Notes.

## Development

The current MVP is being built on branch `build/mvp-studio`. Review it before merging into `main`.

## Privacy

Project data is stored in the browser's local storage. Export a JSON backup before clearing browser data or changing devices.
