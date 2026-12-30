"""Shared LangGraph workflow state definition."""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from src.models.schemas import (
    CandidateProfile,
    GeneratedDocuments,
    JobTargetInput,
    MatchResult,
    ResearchReport,
    ValidationResult,
)


class AgentState(TypedDict, total=False):
    """Shared state passed across the LangGraph multi-agent pipeline."""

    run_id: str
    candidate: CandidateProfile
    job_target: JobTargetInput
    sanitized_resume_text: str
    pii_redacted_types: list[str]
    tone: str

    research_report: ResearchReport
    match_result: MatchResult
    generated_documents: GeneratedDocuments
    validation_result: ValidationResult

    revision_count: int
    max_revisions: int
    current_step: str
    status: str

    completed_steps: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    warnings: Annotated[list[str], operator.add]
