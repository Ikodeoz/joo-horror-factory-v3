from fastapi.testclient import TestClient

import main


def test_health():
    with TestClient(main.app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_and_read_job(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "test.sqlite3")
    payload = {
        "title": "Rumah yang Selalu Mengetuk",
        "idea": "Seorang pemuda mendengar ketukan misterius setiap pukul tiga pagi.",
    }
    with TestClient(main.app) as client:
        created = client.post("/api/jobs", json=payload)
        assert created.status_code == 201
        job = created.json()
        assert job["status"] == "queued"
        assert job["aspect_ratio"] == "9:16"

        fetched = client.get(f"/api/jobs/{job['id']}")
        assert fetched.status_code == 200
        assert fetched.json()["title"] == payload["title"]

        listed = client.get("/api/jobs")
        assert listed.status_code == 200
        assert len(listed.json()) == 1


def test_validation_and_missing_job(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "test.sqlite3")
    with TestClient(main.app) as client:
        invalid = client.post("/api/jobs", json={"title": "x", "idea": "short"})
        assert invalid.status_code == 422
        missing = client.get("/api/jobs/not-a-real-id")
        assert missing.status_code == 404
