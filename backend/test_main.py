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
