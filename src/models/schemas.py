"""Pydantic v2 domain models for the Multi-Agent Job Application System."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator


ApplicationStatus = Literal[
    "Drafted",
    "Validated",
    "Needs Review",
    "Ready to Apply",
    "Applied (Manual)",
    "Interviewing",
    "Archived",
]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_str_list(values: list[str]) -> list[str]:
    seen: set[str] = set()
    normalized: list[str] = []
    for item in values:
        cleaned = " ".join(item.strip().split())
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            normalized.append(cleaned)
    return normalized


class SourceCitation(BaseModel):
    """Traceable source reference used by Research and Validator agents."""

    title: str = Field(..., min_length=1)
    url: str = Field(..., min_length=1)
    snippet: str = ""
    source_type: Literal["job_posting", "company_site", "web_search", "user_input", "mock"] = (
        "web_search"
    )
    retrieved_at: datetime = Field(default_factory=_utc_now)


class CandidateProfile(BaseModel):
    """Validated candidate profile and resume data."""

    id: int | None = None
    full_name: str = Field(..., min_length=1, max_length=150)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    location: str | None = Field(default=None, max_length=150)
    headline: str = Field(default="", max_length=200)
    years_experience: float = Field(default=0.0, ge=0.0, le=70.0)
    skills: list[str] = Field(default_factory=list)
    resume_text: str = Field(..., min_length=20)
    resume_filename: str | None = None
    created_at: datetime = Field(default_factory=_utc_now)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Candidate full_name cannot be blank.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Invalid email address format.")
        return cleaned

    @field_validator("skills")
    @classmethod
    def normalize_skills(cls, value: list[str]) -> list[str]:
        return _normalize_str_list(value)

    @field_validator("resume_text")
    @classmethod
    def validate_resume_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 20:
            raise ValueError("Resume text must contain at least 20 characters.")
        return cleaned


class JobTargetInput(BaseModel):
    """Input target describing a job role to research and apply for."""

    company_name: str = Field(..., min_length=1, max_length=150)
    job_title: str = Field(..., min_length=1, max_length=200)
    job_url: str | None = None
    job_description: str = ""
    location: str | None = None
    research_query_override: str | None = None

    @field_validator("company_name", "job_title")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("job_url")
    @classmethod
    def validate_job_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            raise ValueError("job_url must start with http:// or https://")
        return cleaned


class ResearchReport(BaseModel):
    """Structured intelligence compiled by the Research Agent."""

    company_name: str
    job_title: str
    job_url: str | None = None
    company_summary: str = Field(..., min_length=10)
    role_summary: str = Field(..., min_length=10)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    application_details: str = ""
    salary_or_benefits: str | None = None
    citations: list[SourceCitation] = Field(default_factory=list)
    used_mock_data: bool = False
    search_provider: str = "mock"

    @field_validator("required_skills", "preferred_skills", "responsibilities")
    @classmethod
    def normalize_lists(cls, value: list[str]) -> list[str]:
        return _normalize_str_list(value)


class SkillMatchDetail(BaseModel):
    """Evidence-backed comparison for an individual skill."""

    skill: str
    category: Literal["required", "preferred"]
    matched: bool
    evidence_excerpt: str = ""
    weight: float = Field(default=1.0, ge=0.0)


class ScoreBreakdown(BaseModel):
    """Explainable component breakdown behind the overall compatibility score."""

    required_skills_score: float = Field(ge=0.0, le=100.0)
    preferred_skills_score: float = Field(ge=0.0, le=100.0)
    experience_alignment_score: float = Field(ge=0.0, le=100.0)
    domain_keyword_score: float = Field(ge=0.0, le=100.0)
    formula_explanation: str


class MatchResult(BaseModel):
    """Structured compatibility evaluation produced by the Matcher Agent."""

    compatibility_score: float = Field(ge=0.0, le=100.0)
    readiness_level: Literal["Strong Match", "Good Match", "Moderate Match", "Low Match"]
    matching_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    preferred_matching_skills: list[str] = Field(default_factory=list)
    skill_details: list[SkillMatchDetail] = Field(default_factory=list)
    score_breakdown: ScoreBreakdown
    strengths: list[str] = Field(default_factory=list)
    gaps_and_recommendations: list[str] = Field(default_factory=list)
    summary: str = Field(..., min_length=10)


class GeneratedDocuments(BaseModel):
    """Personalized application artifacts produced by the Writer Agent."""

    cover_letter: str = Field(..., min_length=50)
    recruiter_outreach_email: str = Field(..., min_length=20)
    linkedin_connection_note: str = Field(..., min_length=20, max_length=600)
    key_talking_points: list[str] = Field(default_factory=list)
    tone: str = "professional"
    used_mock_llm: bool = False
    auto_submit_disabled_notice: str = (
        "Human review required. Automatic job application submission is strictly disabled."
    )


class ClaimVerification(BaseModel):
    """Audit entry checking one generated claim against candidate/research evidence."""

    claim: str
    status: Literal["verified", "partially_supported", "unsupported"]
    supporting_evidence: str = ""
    source_reference: str = ""
    note: str = ""


class ValidationResult(BaseModel):
    """Fact-checking and citation audit produced by the Validator Agent."""

    is_valid: bool
    confidence_score: float = Field(ge=0.0, le=100.0)
    verified_claims: list[ClaimVerification] = Field(default_factory=list)
    unsupported_claims: list[ClaimVerification] = Field(default_factory=list)
    citation_issues: list[str] = Field(default_factory=list)
    pii_leak_warnings: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    summary: str = Field(..., min_length=10)


class JobPostingRecord(BaseModel):
    """Persisted job record stored in SQLite."""

    id: int | None = None
    company_name: str
    job_title: str
    job_url: str | None = None
    location: str | None = None
    job_description: str = ""
    research_report: ResearchReport | None = None
    created_at: datetime = Field(default_factory=_utc_now)


class ApplicationRecord(BaseModel):
    """Persisted job application package and tracking status."""

    id: int | None = None
    run_id: str
    candidate_id: int
    job_id: int
    company_name: str = ""
    job_title: str = ""
    candidate_name: str = ""
    status: ApplicationStatus = "Drafted"
    compatibility_score: float = Field(default=0.0, ge=0.0, le=100.0)
    validation_passed: bool = False
    match_result: MatchResult
    generated_documents: GeneratedDocuments
    validation_result: ValidationResult
    notes: str = ""
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)
