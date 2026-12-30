"""Integration tests for the 3D Web Studio Starlette server and JSON API."""

from __future__ import annotations

from starlette.testclient import TestClient

from src.database.repository import JobApplicationRepository
from web_server import create_app


def test_web_studio_end_to_end_api(tmp_path, mock_settings) -> None:
    repo = JobApplicationRepository(tmp_path / "web_test.db")
    app = create_app(repository=repo, settings_override=mock_settings)
    client = TestClient(app)

    # 1. Frontend assets load cleanly
    home = client.get("/")
    assert home.status_code == 200
    assert "AetherApply" in home.text

    css = client.get("/static/styles.css")
    assert css.status_code == 200
    assert "hero-stage" in css.text

    js = client.get("/static/app.js")
    assert js.status_code == 200
    assert "initHero3DCanvas" in js.text

    # 2. Status endpoint reports configuration safely
    status_resp = client.get("/api/status")
    assert status_resp.status_code == 200
    assert "valid_statuses" in status_resp.json()

    # 3. Resume upload endpoint parses skills
    upload_resp = client.post(
        "/api/upload-resume",
        files={"file": ("resume.txt", b"Senior Python & LangGraph developer using FastAPI and SQL.", "text/plain")},
    )
    assert upload_resp.status_code == 200
    assert "Python" in upload_resp.json()["detected_skills"]

    # 4. Run full 4-agent pipeline via API
    run_resp = client.post(
        "/api/pipeline/run",
        json={
            "candidate": {
                "full_name": "Jordan Blake",
                "email": "jordan@example.com",
                "years_experience": 5,
                "skills": "Python, LangGraph, FastAPI, SQL, Docker, pytest",
                "resume_text": (
                    "Jordan Blake is a Senior Python Engineer with 5 years building LangGraph, "
                    "FastAPI, SQL, Docker, and pytest production applications."
                ),
            },
            "job_target": {
                "company_name": "Stripe",
                "job_title": "Senior AI Platform Engineer",
                "job_description": "Seeking 4+ years of Python, LangGraph, FastAPI, SQL, and pytest.",
            },
            "options": {"force_mock": True, "mask_pii": True, "tone": "professional", "max_revisions": 1},
        },
    )
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    assert run_data["status"] == "Validated"
    assert run_data["validation_result"]["is_valid"] is True
    app_id = run_data["application"]["id"]

    # 5. Tracker CRUD lifecycle
    list_resp = client.get("/api/applications")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["applications"]) == 1

    patch_resp = client.patch(
        f"/api/applications/{app_id}",
        json={"status": "Applied (Manual)", "notes": "Reviewed and submitted manually."},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["application"]["status"] == "Applied (Manual)"

    get_resp = client.get(f"/api/applications/{app_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["research_report"]["company_name"] == "Stripe"

    del_resp = client.delete(f"/api/applications/{app_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
