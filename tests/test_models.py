"""Tests for Pydantic domain models, settings, and PII utilities."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.models.schemas import CandidateProfile, JobTargetInput
from src.utils.privacy import mask_email, redact_pii


def test_candidate_profile_normalizes_skills_and_validates() -> None:
    profile = CandidateProfile(
        full_name="  Jane   Doe ",
        email="jane.doe@example.com",
        years_experience=4.5,
        skills=["Python", " python ", "LangGraph", "  "],
        resume_text="Experienced Python developer building scalable APIs and data systems.",
    )
    assert profile.full_name == "Jane Doe"
    assert profile.skills == ["Python", "LangGraph"]


def test_candidate_profile_rejects_short_resume_and_bad_email() -> None:
    with pytest.raises(ValidationError):
        CandidateProfile(
            full_name="Jane Doe",
            email="not-an-email",
            resume_text="Experienced Python engineer with 5 years of production backend work.",
        )

    with pytest.raises(ValidationError):
        CandidateProfile(
            full_name="Jane Doe",
            resume_text="Too short",
        )


def test_job_target_validates_url() -> None:
    with pytest.raises(ValidationError):
        JobTargetInput(
            company_name="Acme",
            job_title="Engineer",
            job_url="ftp://invalid.example.com",
        )


def test_pii_redaction_and_email_masking() -> None:
    raw = (
        "Contact me at jane.doe@example.com or (555) 123-4567. "
        "SSN: 123-45-6789. Address: 742 Evergreen Terrace Street."
    )
    res = redact_pii(raw)
    assert "jane.doe@example.com" not in res.sanitized_text
    assert "555" not in res.sanitized_text
    assert "123-45-6789" not in res.sanitized_text
    assert "SSN" in res.redacted_types
    assert "EMAIL" in res.redacted_types
    assert "PHONE" in res.redacted_types
    assert mask_email("jane.doe@example.com") == "j****@example.com"


def test_env_example_and_gitignore_cover_all_settings() -> None:
    from pathlib import Path
    from src.config.settings import Settings

    root = Path(__file__).resolve().parents[1]
    env_example = (root / ".env.example").read_text(encoding="utf-8")
    gitignore = (root / ".gitignore").read_text(encoding="utf-8")

    for field_name in Settings.model_fields:
        assert f"{field_name.upper()}=" in env_example

    assert ".env" in gitignore.splitlines()
    assert "*.env" in gitignore.splitlines()


def test_mock_mode_works_without_api_keys() -> None:
    from src.config.settings import build_settings

    settings = build_settings(
        _env_file=None,
        openai_api_key=None,
        tavily_api_key=None,
        serper_api_key=None,
        use_mock_mode=False,
    )
    assert settings.is_llm_mock_mode is True
    assert settings.active_search_provider == "mock"
    assert settings.has_search_api is False
