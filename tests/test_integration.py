"""End-to-end integration tests for the complete Multi-Agent Job Application System."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.config.settings import build_settings
from src.database.repository import JobApplicationRepository
from src.models.schemas import CandidateProfile, JobTargetInput
from src.services.pipeline_service import ApplicationPipelineService


def test_full_end_to_end_pipeline_with_pii_masking_and_sqlite(tmp_path) -> None:
    db_path = tmp_path / "integration.db"
    settings = build_settings(
        use_mock_mode=True,
        mask_pii_for_llm=True,
        database_path=str(db_path),
    )
    repo = JobApplicationRepository(db_path)
    service = ApplicationPipelineService(settings=settings, repository=repo)

    candidate = CandidateProfile(
        full_name="Jordan Blake",
        email="jordan.blake@example.com",
        phone="415-555-0199",
        location="San Francisco, CA",
        headline="AI & Backend Engineer",
        years_experience=5.0,
        skills=["Python", "LangGraph", "LangChain", "FastAPI", "SQL", "Docker", "pytest"],
        resume_text=(
            "Jordan Blake | jordan.blake@example.com | 415-555-0199 | 120 Market Street\n"
            "SSN: 123-45-6789\n"
            "AI & Backend Engineer with 5 years building LangGraph workflows, FastAPI APIs, "
            "SQL databases, Docker containers, and pytest test suites."
        ),
    )
    job_target = JobTargetInput(
        company_name="VectorFlow Systems",
        job_title="Senior AI Application Engineer",
        job_url="https://vectorflow.example.com/careers/ai-app-eng",
        location="Remote",
        job_description=(
            "Seeking Senior AI Application Engineer with 4+ years in Python, LangGraph, "
            "LangChain, FastAPI, SQL, and pytest. Preferred: Streamlit and Docker."
        ),
    )

    output = service.execute_and_persist(candidate, job_target, tone="professional", max_revisions=1)

    # 1. Verify PII redaction occurred before agent processing
    assert "SSN" in output.state["pii_redacted_types"]
    assert "EMAIL" in output.state["pii_redacted_types"]
    assert "PHONE" in output.state["pii_redacted_types"]
    assert "123-45-6789" not in output.state["sanitized_resume_text"]

    # 2. Verify all 4 agents completed cleanly
    assert output.state["errors"] == []
    assert output.state["completed_steps"] == [
        "prepare_privacy",
        "research_agent",
        "matcher_agent",
        "writer_agent",
        "validator_agent",
    ]
    assert output.state["match_result"].compatibility_score >= 80.0
    assert output.state["match_result"].readiness_level == "Strong Match"
    assert output.state["validation_result"].is_valid is True
    assert output.state["validation_result"].pii_leak_warnings == []

    # 3. Verify SQLite persistence and application status lifecycle
    assert output.application is not None and output.application.id is not None
    stored_apps = repo.list_applications()
    assert len(stored_apps) == 1
    assert stored_apps[0].company_name == "VectorFlow Systems"
    assert stored_apps[0].validation_passed is True

    updated = repo.update_application_status(
        output.application.id, "Ready to Apply", notes="Reviewed cover letter manually."
    )
    assert updated is not None
    assert updated.status == "Ready to Apply"


def test_streamlit_frontend_renders_cleanly_in_apptest(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("USE_MOCK_MODE", "true")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "ui_test.db"))

    from src.config.settings import get_settings

    get_settings.cache_clear()
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    at = AppTest.from_file(str(app_path)).run(timeout=30)
    assert not at.exception
    assert len(at.tabs) == 4

    # Fill candidate & job fields and execute the pipeline from the Streamlit UI
    at.text_input(key="candidate_name_input").set_value("Taylor Morgan")
    at.text_input(key="candidate_email_input").set_value("taylor.morgan@example.com")
    at.text_input(key="skills_text_input").set_value("Python, LangGraph, FastAPI, SQL, pytest")
    at.text_area(key="resume_text_input").set_value(
        "Taylor Morgan is a Senior Python Engineer with 4 years building LangGraph, FastAPI, SQL, and pytest systems."
    )
    at.text_input(key="job_company_input").set_value("NovaTech AI")
    at.text_input(key="job_title_input").set_value("AI Platform Engineer")
    at.text_area(key="job_description_input").set_value(
        "Looking for 3+ years of Python, LangGraph, FastAPI, SQL, and pytest experience."
    )
    at.button(key="run_pipeline_btn").click().run(timeout=30)

    assert not at.exception
    assert any("Pipeline complete!" in msg.value for msg in at.success)

    repo = JobApplicationRepository(tmp_path / "ui_test.db")
    apps = repo.list_applications()
    assert len(apps) == 1
    assert apps[0].company_name == "NovaTech AI"
    get_settings.cache_clear()
