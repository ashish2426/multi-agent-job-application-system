"""Tests for PDF/text resume upload parsing, privacy, and pipeline service."""

from __future__ import annotations

import pytest
from pypdf import PdfWriter

from src.database.repository import JobApplicationRepository
from src.services.pipeline_service import ApplicationPipelineService
from src.utils.pdf_parser import extract_text_from_upload


def test_extract_text_from_txt_upload() -> None:
    raw = b"Alex Rivera\nSenior Python Engineer using LangGraph, FastAPI, Docker, and SQLite."
    parsed = extract_text_from_upload("resume.txt", raw)
    assert "Alex Rivera" in parsed.text
    assert "Python" in parsed.detected_skills
    assert "LangGraph" in parsed.detected_skills


def test_extract_text_rejects_empty_pdf(tmp_path) -> None:
    pdf_path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with pdf_path.open("wb") as f:
        writer.write(f)

    with pytest.raises(ValueError, match="sufficient readable text"):
        extract_text_from_upload("blank.pdf", pdf_path.read_bytes())


def test_pipeline_service_executes_and_persists(
    tmp_path, mock_settings, sample_candidate, sample_job_target
) -> None:
    repo = JobApplicationRepository(tmp_path / "service.db")
    service = ApplicationPipelineService(settings=mock_settings, repository=repo)

    output = service.execute_and_persist(sample_candidate, sample_job_target)
    assert output.candidate.id is not None
    assert output.job_posting is not None
    assert output.application is not None
    assert output.application.status == "Validated"
    assert len(repo.list_applications()) == 1
