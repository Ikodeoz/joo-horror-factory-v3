"""API foundation for JOO HORROR FACTORY V3.

This phase persists production jobs. Provider execution and workers are added
only after the API contract is tested.
"""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from story_engine import build_story_prompt
from llm_provider import ProviderRequestError, generate_json, provider_configured
from story_schema import StoryPlan
from audio_provider import AudioProviderRequestError, audio_provider_configured, generate_speech

DATABASE_PATH = Path(os.getenv("DATABASE_PATH", "./data/joo_factory.sqlite3"))
AUDIO_OUTPUT_DIR = Path(os.getenv("AUDIO_OUTPUT_DIR", "./data/audio"))


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE_PATH)
    db.row_factory = sqlite3.Row
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def initialize_database() -> None:
    with connect() as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS production_jobs (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                idea TEXT NOT NULL,
                status TEXT NOT NULL,
                visual_style TEXT NOT NULL,
                aspect_ratio TEXT NOT NULL,
                target_duration_seconds INTEGER NOT NULL,
                budget_limit_usd REAL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                error TEXT
            )
            """
        )
        db.execute(
            "CREATE INDEX IF NOT EXISTS idx_jobs_created_at "
            "ON production_jobs(created_at DESC)"
        )
        db.execute("""CREATE TABLE IF NOT EXISTS story_plans (job_id TEXT PRIMARY KEY, story_json TEXT NOT NULL, created_at TEXT NOT NULL, FOREIGN KEY(job_id) REFERENCES production_jobs(id))""")
        db.execute("""CREATE TABLE IF NOT EXISTS audio_assets (id TEXT PRIMARY KEY, job_id TEXT NOT NULL, scene_number INTEGER NOT NULL, file_name TEXT NOT NULL, content_type TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(job_id, scene_number), FOREIGN KEY(job_id) REFERENCES production_jobs(id))""")


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="JOO HORROR FACTORY API",
    version="0.2.0",
    description="Backend foundation for automated horror-film production.",
    lifespan=lifespan,
)


class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    idea: str = Field(min_length=10, max_length=12000)
    visual_style: str = "stylized_3d_cinematic_horror"
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = "9:16"
    target_duration_seconds: int = Field(default=180, ge=10, le=1800)
    budget_limit_usd: float | None = Field(default=None, ge=0)


class JobResponse(BaseModel):
    id: str
    title: str
    idea: str
    status: str
    visual_style: str
    aspect_ratio: str
    target_duration_seconds: int
    budget_limit_usd: float | None
    created_at: str
    updated_at: str
    error: str | None = None


def row_to_job(row: sqlite3.Row) -> JobResponse:
    return JobResponse(**dict(row))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "joo-horror-factory-api"}


@app.post("/api/jobs", response_model=JobResponse, status_code=201)
def create_job(payload: JobCreate) -> JobResponse:
    now = datetime.now(timezone.utc).isoformat()
    job_id = str(uuid.uuid4())
    with connect() as db:
        db.execute(
            """
            INSERT INTO production_jobs (
                id, title, idea, status, visual_style, aspect_ratio,
                target_duration_seconds, budget_limit_usd, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id, payload.title, payload.idea, "queued",
                payload.visual_style, payload.aspect_ratio,
                payload.target_duration_seconds, payload.budget_limit_usd,
                now, now,
            ),
        )
        row = db.execute(
            "SELECT * FROM production_jobs WHERE id = ?", (job_id,)
        ).fetchone()
    assert row is not None
    return row_to_job(row)


@app.get("/api/jobs", response_model=list[JobResponse])
def list_jobs(limit: int = Query(default=20, ge=1, le=100)) -> list[JobResponse]:
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM production_jobs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [row_to_job(row) for row in rows]


@app.get("/api/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: str) -> JobResponse:
    with connect() as db:
        row = db.execute(
            "SELECT * FROM production_jobs WHERE id = ?", (job_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Production job not found")
    return row_to_job(row)



@app.get("/api/jobs/{job_id}/story-prompt")
def get_story_prompt(job_id: str) -> dict:
    """Prepare a strict screenplay request; no model is called at this stage."""
    with connect() as db:
        row = db.execute(
            "SELECT * FROM production_jobs WHERE id = ?", (job_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Production job not found")
    result = build_story_prompt(dict(row))
    result["provider_configured"] = provider_configured()
    return result


@app.post("/api/jobs/{job_id}/generate-story")
async def generate_story(job_id: str) -> dict:
    """Generate, validate, and persist a screenplay using the configured LLM."""
    with connect() as db:
        row = db.execute("SELECT * FROM production_jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Production job not found")
    if not provider_configured():
        raise HTTPException(status_code=503, detail="Language-model provider is not configured on the server")

    # Claim the job atomically so simultaneous requests cannot trigger duplicate
    # provider calls (and potentially duplicate charges).
    with connect() as db:
        current = db.execute(
            "SELECT status FROM production_jobs WHERE id = ?", (job_id,)
        ).fetchone()
        if current is None:
            raise HTTPException(status_code=404, detail="Production job not found")
        if current["status"] == "planning":
            raise HTTPException(status_code=409, detail="Story generation is already in progress")
        if current["status"] == "story_ready":
            saved = db.execute(
                "SELECT story_json FROM story_plans WHERE job_id = ?", (job_id,)
            ).fetchone()
            if saved is not None:
                return {
                    "job_id": job_id,
                    "status": "story_ready",
                    "story": json.loads(saved["story_json"]),
                    "reused": True,
                }
        now = datetime.now(timezone.utc).isoformat()
        claimed = db.execute(
            """UPDATE production_jobs
               SET status = ?, error = NULL, updated_at = ?
               WHERE id = ? AND status NOT IN ('planning', 'story_ready')""",
            ("planning", now, job_id),
        )
        if claimed.rowcount != 1:
            raise HTTPException(
                status_code=409,
                detail="Story generation is already in progress or already completed",
            )
    try:
        bundle = build_story_prompt(dict(row))
        raw = await generate_json(bundle["prompt"])
        story = StoryPlan.model_validate(raw)
        if len(story.scenes) != bundle["scene_count"]:
            raise ValueError("Generated scene count does not match the requested contract")
        if [scene.duration_seconds for scene in story.scenes] != bundle["scene_durations_seconds"]:
            raise ValueError("Generated scene durations do not match the requested allocation")
        now = datetime.now(timezone.utc).isoformat()
        with connect() as db:
            db.execute("""INSERT INTO story_plans (job_id, story_json, created_at) VALUES (?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET story_json=excluded.story_json, created_at=excluded.created_at""",
                (job_id, story.model_dump_json(), now))
            db.execute("UPDATE production_jobs SET status = ?, error = NULL, updated_at = ? WHERE id = ?", ("story_ready", now, job_id))
        return {"job_id": job_id, "status": "story_ready", "story": story.model_dump()}
    except (ProviderRequestError, ValueError) as exc:
        now = datetime.now(timezone.utc).isoformat()
        with connect() as db:
            db.execute("UPDATE production_jobs SET status = ?, error = ?, updated_at = ? WHERE id = ?", ("failed", str(exc)[:500], now, job_id))
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/jobs/{job_id}/story")
def get_generated_story(job_id: str) -> dict:
    with connect() as db:
        job = db.execute("SELECT id FROM production_jobs WHERE id = ?", (job_id,)).fetchone()
        if job is None:
            raise HTTPException(status_code=404, detail="Production job not found")
        row = db.execute("SELECT story_json, created_at FROM story_plans WHERE job_id = ?", (job_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Generated story not found")
    return {"job_id": job_id, "created_at": row["created_at"], "story": json.loads(row["story_json"])}

@app.post("/api/jobs/{job_id}/generate-audio")
async def generate_audio(job_id: str) -> dict:
    """Generate one narration MP3 for each non-empty screenplay scene."""
    if not audio_provider_configured():
        raise HTTPException(status_code=503, detail="ElevenLabs is not configured on the server")

    with connect() as db:
        job = db.execute("SELECT id, status FROM production_jobs WHERE id = ?", (job_id,)).fetchone()
        if job is None:
            raise HTTPException(status_code=404, detail="Production job not found")
        story_row = db.execute("SELECT story_json FROM story_plans WHERE job_id = ?", (job_id,)).fetchone()
        if story_row is None:
            raise HTTPException(status_code=409, detail="Generate and validate the screenplay before generating audio")
        if job["status"] == "audio_generating":
            raise HTTPException(status_code=409, detail="Audio generation is already in progress")
        if job["status"] == "audio_ready":
            rows = db.execute("SELECT scene_number, file_name, content_type FROM audio_assets WHERE job_id = ? ORDER BY scene_number", (job_id,)).fetchall()
            if rows:
                return {"job_id": job_id, "status": "audio_ready", "reused": True, "assets": [dict(row) for row in rows]}
        now = datetime.now(timezone.utc).isoformat()
        claimed = db.execute(
            """UPDATE production_jobs SET status = ?, error = NULL, updated_at = ?
               WHERE id = ? AND status != 'audio_generating'""",
            ("audio_generating", now, job_id),
        )
        if claimed.rowcount != 1:
            raise HTTPException(status_code=409, detail="Audio generation is already in progress")

    story = StoryPlan.model_validate(json.loads(story_row["story_json"]))
    spoken_scenes = [scene for scene in story.scenes if scene.dialogue_or_voiceover.strip()]
    if not spoken_scenes:
        with connect() as db:
            db.execute(
                "UPDATE production_jobs SET status = ?, error = ?, updated_at = ? WHERE id = ?",
                ("story_ready", "No narration or dialogue text was found in the screenplay", datetime.now(timezone.utc).isoformat(), job_id),
            )
        raise HTTPException(status_code=422, detail="The screenplay contains no narration or dialogue to voice")

    AUDIO_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    created_files: list[Path] = []
    assets: list[dict] = []
    try:
        for scene in spoken_scenes:
            audio_bytes = await generate_speech(scene.dialogue_or_voiceover)
            file_name = f"{job_id}_scene_{scene.scene_number}_{uuid.uuid4().hex}.mp3"
            output_path = AUDIO_OUTPUT_DIR / file_name
            output_path.write_bytes(audio_bytes)
            created_files.append(output_path)
            assets.append({
                "id": str(uuid.uuid4()),
                "job_id": job_id,
                "scene_number": scene.scene_number,
                "file_name": file_name,
                "content_type": "audio/mpeg",
            })

        now = datetime.now(timezone.utc).isoformat()
        with connect() as db:
            db.execute("DELETE FROM audio_assets WHERE job_id = ?", (job_id,))
            db.executemany(
                """INSERT INTO audio_assets (id, job_id, scene_number, file_name, content_type, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [(asset["id"], job_id, asset["scene_number"], asset["file_name"], asset["content_type"], now) for asset in assets],
            )
            db.execute("UPDATE production_jobs SET status = ?, error = NULL, updated_at = ? WHERE id = ?", ("audio_ready", now, job_id))
        return {
            "job_id": job_id,
            "status": "audio_ready",
            "reused": False,
            "assets": [{key: value for key, value in asset.items() if key != "id"} for asset in assets],
        }
    except (AudioProviderRequestError, ValueError, OSError) as exc:
        for path in created_files:
            path.unlink(missing_ok=True)
        now = datetime.now(timezone.utc).isoformat()
        with connect() as db:
            db.execute("UPDATE production_jobs SET status = ?, error = ?, updated_at = ? WHERE id = ?", ("failed", str(exc)[:500], now, job_id))
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/jobs/{job_id}/audio")
def get_generated_audio(job_id: str) -> dict:
    with connect() as db:
        job = db.execute("SELECT id FROM production_jobs WHERE id = ?", (job_id,)).fetchone()
        if job is None:
            raise HTTPException(status_code=404, detail="Production job not found")
        rows = db.execute(
            "SELECT scene_number, file_name, content_type, created_at FROM audio_assets WHERE job_id = ? ORDER BY scene_number",
            (job_id,),
        ).fetchall()
    return {"job_id": job_id, "assets": [dict(row) for row in rows]}



@app.get("/api/jobs/{job_id}/audio/{scene_number}")
def download_scene_audio(job_id: str, scene_number: int):
    with connect() as db:
        job = db.execute(
            "SELECT id FROM production_jobs WHERE id = ?", (job_id,)
        ).fetchone()
        if job is None:
            raise HTTPException(status_code=404, detail="Production job not found")
        asset = db.execute(
            "SELECT file_name, content_type FROM audio_assets "
            "WHERE job_id = ? AND scene_number = ?",
            (job_id, scene_number),
        ).fetchone()
    if asset is None:
        raise HTTPException(status_code=404, detail="Audio asset not found")
    file_path = (AUDIO_OUTPUT_DIR / asset["file_name"]).resolve()
    if file_path.parent != AUDIO_OUTPUT_DIR.resolve() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Audio file not found")
    return FileResponse(
        file_path,
        media_type=asset["content_type"],
        filename=asset["file_name"],
    )
