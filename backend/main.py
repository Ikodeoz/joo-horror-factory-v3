"""Minimal API foundation for JOO HORROR FACTORY V3.

This phase provides persistent production-job records only. Provider calls and
background workers are intentionally added in later phases.
"""
from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

DATABASE_PATH = Path(os.getenv("DATABASE_PATH", "./data/joo_factory.sqlite3"))
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="JOO HORROR FACTORY API",
    version="0.1.0",
    description="Backend foundation for automated horror-film production.",
)


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(DATABASE_PATH)
    db.row_factory = sqlite3.Row
    return db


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


@app.on_event("startup")
def on_startup() -> None:
    initialize_database()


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
                job_id,
                payload.title,
                payload.idea,
                "queued",
                payload.visual_style,
                payload.aspect_ratio,
                payload.target_duration_seconds,
                payload.budget_limit_usd,
                now,
                now,
            ),
        )
        row = db.execute(
            "SELECT * FROM production_jobs WHERE id = ?", (job_id,)
        ).fetchone()
    return JobResponse(**dict(row))


@app.get("/api/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: str) -> JobResponse:
    with connect() as db:
        row = db.execute(
            "SELECT * FROM production_jobs WHERE id = ?", (job_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Production job not found")
    return JobResponse(**dict(row))
