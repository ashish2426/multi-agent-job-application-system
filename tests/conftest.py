"""Shared pytest fixtures for the Multi-Agent Job Application System."""

from __future__ import annotations

import pytest

from src.config.settings import Settings, build_settings
from src.models.schemas import CandidateProfile, JobTargetInput


@pytest.fixture
def mock_settings(tmp_path) -> Settings:
    return build_settings(
        openai_api_key=None,
        tavily_api_key=None,
        serper_api_key=None,
        use_mock_mode=True,
        mask_pii_for_llm=True,
        database_path=str(tmp_path / "test_jobs.db"),
    )


@pytest.fixture
def sample_candidate() -> CandidateProfile:
    return CandidateProfile(
        full_name="Alex Rivera",
        email="alex.rivera@example.com",
        phone="555-234-5678",
        location="Austin, TX",
        headline="Senior Python & AI Engineer",
        years_experience=6.0,
        skills=["Python", "LangGraph", "LangChain", "FastAPI", "SQL", "SQLite", "Docker", "pytest"],
        resume_text=(
            "Alex Rivera\n"
            "Senior Python & AI Engineer with 6 years of production experience.\n"
            "- Built multi-agent LLM orchestration pipelines using LangGraph, LangChain, and OpenAI.\n"
            "- Designed FastAPI microservices backed by PostgreSQL and SQLite.\n"
            "- Led automated testing with pytest and containerized deployments with Docker and CI/CD."
        ),
        resume_filename="alex_rivera_resume.pdf",
    )


@pytest.fixture
def sample_job_target() -> JobTargetInput:
    return JobTargetInput(
        company_name="Acme AI Labs",
        job_title="Senior AI Engineer",
        job_url="https://acme-ai.example.com/careers/senior-ai-engineer",
        location="Remote",
        job_description=(
            "Acme AI Labs is seeking a Senior AI Engineer with 5+ years of Python experience.\n"
            "Responsibilities:\n"
            "- Architect multi-agent workflows with LangGraph and LangChain.\n"
            "- Build reliable APIs with FastAPI and Pydantic.\n"
            "- Maintain comprehensive pytest test suites and Docker pipelines.\n"
            "Preferred qualifications:\n"
            "- Experience with Streamlit and Kubernetes.\n"
        ),
    )
