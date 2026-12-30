"""Unit tests for SQLite database storage and application tracking."""

from __future__ import annotations

import pytest

from src.database.repository import JobApplicationRepository
from src.graph.workflow import run_application_workflow
from src.models.schemas import ApplicationRecord, JobPostingRecord


def test_candidate_and_job_crud(tmp_path, sample_candidate) -> None:
    repo = JobApplicationRepository(tmp_path / "app.db")

    saved_candidate = repo.save_candidate(sample_candidate)
    assert saved_candidate.id is not None
    fetched_candidate = repo.get_candidate(saved_candidate.id)
    assert fetched_candidate is not None
    assert fetched_candidate.full_name == sample_candidate.full_name
    assert fetched_candidate.skills == sample_candidate.skills

    saved_job = repo.save_job_posting(
        JobPostingRecord(
            company_name="Acme AI Labs",
            job_title="Senior AI Engineer",
            job_url="https://acme-ai.example.com/jobs/1",
            job_description="Build Python and LangGraph systems.",
        )
    )
    assert saved_job.id is not None
    fetched_job = repo.get_job_posting(saved_job.id)
    assert fetched_job is not None
    assert fetched_job.company_name == "Acme AI Labs"


def test_application_tracking_lifecycle(
    tmp_path, mock_settings, sample_candidate, sample_job_target
) -> None:
    repo = JobApplicationRepository(tmp_path / "tracker.db")
    saved_candidate = repo.save_candidate(sample_candidate)
    state = run_application_workflow(sample_candidate, sample_job_target, settings=mock_settings)

    saved_job = repo.save_job_posting(
        JobPostingRecord(
            company_name=sample_job_target.company_name,
            job_title=sample_job_target.job_title,
            job_url=sample_job_target.job_url,
            location=sample_job_target.location,
            job_description=sample_job_target.job_description,
            research_report=state["research_report"],
        )
    )

    assert saved_candidate.id is not None
    assert saved_job.id is not None

    record = ApplicationRecord(
        run_id=state["run_id"],
        candidate_id=saved_candidate.id,
        job_id=saved_job.id,
        status="Validated" if state["validation_result"].is_valid else "Needs Review",
        compatibility_score=state["match_result"].compatibility_score,
        validation_passed=state["validation_result"].is_valid,
        match_result=state["match_result"],
        generated_documents=state["generated_documents"],
        validation_result=state["validation_result"],
        notes="Initial multi-agent run.",
    )
    saved_app = repo.save_application(record)
    assert saved_app.id is not None
    assert saved_app.company_name == "Acme AI Labs"
    assert saved_app.candidate_name == "Alex Rivera"

    updated = repo.update_application_status(
        saved_app.id, "Applied (Manual)", notes="Submitted manually by candidate."
    )
    assert updated is not None
    assert updated.status == "Applied (Manual)"
    assert updated.notes == "Submitted manually by candidate."

    counts = repo.get_status_counts()
    assert counts == {"Applied (Manual)": 1}

    with pytest.raises(ValueError):
        repo.update_application_status(saved_app.id, "AutoSubmitted")  # type: ignore[arg-type]

    assert repo.delete_application(saved_app.id) is True
    assert repo.get_application(saved_app.id) is None
