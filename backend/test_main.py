from fastapi.testclient import TestClient

import main
from story_engine import build_story_prompt


def test_health():
    with TestClient(main.app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_read_list_and_story_prompt(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "test.sqlite3")
    payload = {
        "title": "Rumah yang Selalu Mengetuk",
        "idea": "Seorang pemuda mendengar ketukan misterius setiap pukul tiga pagi.",
        "target_duration_seconds": 180,
    }
    with TestClient(main.app) as client:
        created = client.post("/api/jobs", json=payload)
        assert created.status_code == 201
        job = created.json()
        assert job["status"] == "queued"
        assert job["aspect_ratio"] == "9:16"
        assert client.get(f"/api/jobs/{job['id']}").status_code == 200
        assert len(client.get("/api/jobs").json()) == 1

        story = client.get(f"/api/jobs/{job['id']}/story-prompt")
        assert story.status_code == 200
        result = story.json()
        assert result["provider_required"] is True
        assert result["provider_configured"] is False
        assert result["scene_count"] == 12
        assert sum(result["scene_durations_seconds"]) == 180
        assert "JSON CONTRACT" in result["prompt"]


def test_story_prompt_duration_allocation_is_exact():
    job = {"title": "Test", "idea": "A mysterious event in an old house.",
           "target_duration_seconds": 181, "aspect_ratio": "9:16",
           "visual_style": "stylized_3d_cinematic_horror"}
    result = build_story_prompt(job)
    assert result["scene_count"] == 13
    assert sum(result["scene_durations_seconds"]) == 181


def test_validation_and_missing_job(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "test.sqlite3")
    with TestClient(main.app) as client:
        assert client.post("/api/jobs", json={"title": "x", "idea": "short"}).status_code == 422
        assert client.get("/api/jobs/not-a-real-id").status_code == 404
        assert client.get("/api/jobs/not-a-real-id/story-prompt").status_code == 404


def valid_story():
    return {
        "title": "Rumah yang Selalu Mengetuk",
        "logline": "Ketukan misterius menguji kewarasan seorang pemuda.",
        "synopsis": "Seorang pemuda tinggal sendirian di rumah tua.",
        "tone": ["mencekam"],
        "character_bible": [{"name": "Arka"}],
        "environment_bible": [{"name": "Rumah tua"}],
        "scenes": [{
            "scene_number": i,
            "duration_seconds": 15,
            "location": "Kamar tidur",
            "time_of_day": "03:00",
            "dramatic_purpose": "Membangun ketegangan",
            "visual_action": "Arka menoleh ke pintu.",
            "dialogue_or_voiceover": "Siapa di sana?",
            "shot_list": [{
                "shot_number": 1, "framing": "medium shot",
                "camera_movement": "slow push-in", "subject_action": "Arka menoleh",
                "lighting_and_mood": "low-key horror"
            }],
            "image_prompt_en": "Stylized 3D cinematic horror bedroom",
            "image_to_video_prompt_en": "Arka turns toward the door, camera slowly pushes in",
            "sound_design": ["soft knocking"],
            "transition": "cut"
        } for i in range(1, 13)],
        "ending": "Ketukan terdengar dari dalam lemari.",
        "continuity_checklist": ["Arka memakai kaus gelap."]
    }


def test_generate_story_requires_provider(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "test.sqlite3")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    with TestClient(main.app) as client:
        job = client.post("/api/jobs", json={
            "title": "Rumah yang Selalu Mengetuk",
            "idea": "Seorang pemuda mendengar ketukan misterius setiap pukul tiga pagi.",
            "target_duration_seconds": 180,
        }).json()
        response = client.post(f"/api/jobs/{job['id']}/generate-story")
        assert response.status_code == 503
        assert client.get(f"/api/jobs/{job['id']}/story").status_code == 404


def test_generate_and_persist_valid_story(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "test.sqlite3")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("LLM_MODEL", "test-model")

    calls = {"count": 0}

    async def fake_generate(_prompt):
        calls["count"] += 1
        return valid_story()

    monkeypatch.setattr(main, "generate_json", fake_generate)
    with TestClient(main.app) as client:
        job = client.post("/api/jobs", json={
            "title": "Rumah yang Selalu Mengetuk",
            "idea": "Seorang pemuda mendengar ketukan misterius setiap pukul tiga pagi.",
            "target_duration_seconds": 180,
        }).json()
        response = client.post(f"/api/jobs/{job['id']}/generate-story")
        assert response.status_code == 200
        assert response.json()["status"] == "story_ready"
        assert client.get(f"/api/jobs/{job['id']}").json()["status"] == "story_ready"
        saved = client.get(f"/api/jobs/{job['id']}/story")
        assert saved.status_code == 200
        assert len(saved.json()["story"]["scenes"]) == 12
        repeated = client.post(f"/api/jobs/{job['id']}/generate-story")
        assert repeated.status_code == 200
        assert repeated.json()["reused"] is True
        assert calls["count"] == 1


def test_generate_story_rejects_request_while_planning(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "test.sqlite3")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    calls = {"count": 0}

    async def fake_generate(_prompt):
        calls["count"] += 1
        return valid_story()

    monkeypatch.setattr(main, "generate_json", fake_generate)
    with TestClient(main.app) as client:
        job = client.post("/api/jobs", json={
            "title": "Rumah yang Selalu Mengetuk",
            "idea": "Seorang pemuda mendengar ketukan misterius setiap pukul tiga pagi.",
            "target_duration_seconds": 180,
        }).json()
        with main.connect() as db:
            db.execute(
                "UPDATE production_jobs SET status = 'planning' WHERE id = ?",
                (job["id"],),
            )
        response = client.post(f"/api/jobs/{job['id']}/generate-story")
        assert response.status_code == 409
        assert calls["count"] == 0


def test_generate_story_rejects_invalid_provider_output(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "test.sqlite3")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "test-secret")
    monkeypatch.setenv("LLM_MODEL", "test-model")

    async def fake_generate(_prompt):
        return {"title": "Incomplete"}

    monkeypatch.setattr(main, "generate_json", fake_generate)
    with TestClient(main.app) as client:
        job = client.post("/api/jobs", json={
            "title": "Rumah yang Selalu Mengetuk",
            "idea": "Seorang pemuda mendengar ketukan misterius setiap pukul tiga pagi.",
            "target_duration_seconds": 180,
        }).json()
        response = client.post(f"/api/jobs/{job['id']}/generate-story")
        assert response.status_code == 502
        assert client.get(f"/api/jobs/{job['id']}").json()["status"] == "failed"


import json
import httpx
import pytest
import anyio
import llm_provider


def test_llm_provider_sends_server_key_and_parses_json(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://provider.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "server-only-test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    captured = {}

    async def handler(request):
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers.get("authorization")
        captured["payload"] = json.loads(request.content)
        return httpx.Response(200, json={
            "choices": [{"message": {"content": json.dumps({"title": "Test story"})}}]
        })

    async def run():
        return await llm_provider.generate_json(
            "Write a test story", transport=httpx.MockTransport(handler)
        )
    result = anyio.run(run)
    assert result == {"title": "Test story"}
    assert captured["url"] == "https://provider.example/v1/chat/completions"
    assert captured["authorization"] == "Bearer server-only-test-key"
    assert captured["payload"]["model"] == "test-model"
    assert captured["payload"]["response_format"] == {"type": "json_object"}


def test_llm_provider_rejects_non_object_json(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://provider.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "server-only-test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")

    async def handler(_request):
        return httpx.Response(200, json={
            "choices": [{"message": {"content": json.dumps(["not", "an", "object"])}}]
        })

    async def run():
        return await llm_provider.generate_json(
            "Write a test story", transport=httpx.MockTransport(handler)
        )
    with pytest.raises(llm_provider.ProviderRequestError):
        anyio.run(run)


def test_llm_provider_requires_all_configuration(monkeypatch):
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    async def run():
        return await llm_provider.generate_json("Write a test story")
    with pytest.raises(llm_provider.ProviderNotConfigured):
        anyio.run(run)



def test_generate_audio_for_each_scene_and_reuse_saved_assets(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "test.sqlite3")
    monkeypatch.setattr(main, "AUDIO_OUTPUT_DIR", tmp_path / "audio")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "test-voice")
    calls = {"count": 0}

    async def fake_speech(text):
        calls["count"] += 1
        assert text == "Siapa di sana?"
        return b"fake-mp3"

    monkeypatch.setattr(main, "generate_speech", fake_speech)
    with TestClient(main.app) as client:
        job = client.post("/api/jobs", json={
            "title": "Rumah yang Selalu Mengetuk",
            "idea": "Seorang pemuda mendengar ketukan misterius setiap pukul tiga pagi.",
            "target_duration_seconds": 180,
        }).json()
        with main.connect() as db:
            db.execute(
                "INSERT INTO story_plans (job_id, story_json, created_at) VALUES (?, ?, ?)",
                (job["id"], __import__("json").dumps(valid_story()), "2026-12-30T00:00:00+00:00"),
            )
        response = client.post(f"/api/jobs/{job['id']}/generate-audio")
        assert response.status_code == 200
        result = response.json()
        assert result["status"] == "audio_ready"
        assert result["reused"] is False
        assert len(result["assets"]) == 12
        assert calls["count"] == 12
        assert all((tmp_path / "audio" / asset["file_name"]).read_bytes() == b"fake-mp3" for asset in result["assets"])
        audio_file = client.get(f"/api/jobs/{job['id']}/audio/1")
        assert audio_file.status_code == 200
        assert audio_file.content == b"fake-mp3"
        repeated = client.post(f"/api/jobs/{job['id']}/generate-audio")
        assert repeated.status_code == 200
        assert repeated.json()["reused"] is True
        assert calls["count"] == 12
        assert len(client.get(f"/api/jobs/{job['id']}/audio").json()["assets"]) == 12


def test_generate_audio_requires_story_and_provider(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "test.sqlite3")
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVENLABS_VOICE_ID", raising=False)
    with TestClient(main.app) as client:
        job = client.post("/api/jobs", json={
            "title": "Rumah yang Selalu Mengetuk",
            "idea": "Seorang pemuda mendengar ketukan misterius setiap pukul tiga pagi.",
        }).json()
        assert client.post(f"/api/jobs/{job['id']}/generate-audio").status_code == 503
        monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
        monkeypatch.setenv("ELEVENLABS_VOICE_ID", "test-voice")
        assert client.post(f"/api/jobs/{job['id']}/generate-audio").status_code == 409
