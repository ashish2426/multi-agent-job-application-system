"""Service connecting the Streamlit UI, LangGraph workflow, and SQLite repository."""

from __future__ import annotations

from dataclasses import dataclass

from src.config.settings import Settings, get_settings
from src.database.repository import JobApplicationRepository
from src.graph.workflow import run_application_workflow
from src.models.schemas import (
    ApplicationRecord,
    CandidateProfile,
    JobPostingRecord,
    JobTargetInput,
)
from src.models.state import AgentState


@dataclass
class PipelineExecutionOutput:
    """Combined workflow state and persisted database records."""

    state: AgentState
    candidate: CandidateProfile
    job_posting: JobPostingRecord | None
    application: ApplicationRecord | None


class ApplicationPipelineService:
    """Coordinates multi-agent runs and persists results to SQLite."""

    def __init__(
        self,
        settings: Settings | None = None,
        repository: JobApplicationRepository | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.repository = repository or JobApplicationRepository(
            self.settings.resolved_database_path
        )

    def execute_and_persist(
        self,
        candidate: CandidateProfile,
        job_target: JobTargetInput,
        tone: str = "professional",
        max_revisions: int = 1,
    ) -> PipelineExecutionOutput:
        """Save candidate if new, run LangGraph workflow, and persist job & application."""
        persisted_candidate = (
            candidate
            if candidate.id is not None and self.repository.get_candidate(candidate.id) is not None
            else self.repository.save_candidate(candidate)
        )

        final_state = run_application_workflow(
            candidate=persisted_candidate,
            job_target=job_target,
            settings=self.settings,
            tone=tone,
            max_revisions=max_revisions,
        )

        if final_state.get("errors") or "research_report" not in final_state:
            return PipelineExecutionOutput(
                state=final_state,
                candidate=persisted_candidate,
                job_posting=None,
                application=None,
            )

        saved_job = self.repository.save_job_posting(
            JobPostingRecord(
                company_name=job_target.company_name,
                job_title=job_target.job_title,
                job_url=job_target.job_url,
                location=job_target.location,
                job_description=job_target.job_description,
                research_report=final_state["research_report"],
            )
        )

        assert persisted_candidate.id is not None
        assert saved_job.id is not None

        validation = final_state["validation_result"]
        app_status = "Validated" if validation.is_valid else "Needs Review"

        saved_application = self.repository.save_application(
            ApplicationRecord(
                run_id=final_state["run_id"],
                candidate_id=persisted_candidate.id,
                job_id=saved_job.id,
                status=app_status,
                compatibility_score=final_state["match_result"].compatibility_score,
                validation_passed=validation.is_valid,
                match_result=final_state["match_result"],
                generated_documents=final_state["generated_documents"],
                validation_result=validation,
                notes=f"Generated in {'Mock' if self.settings.is_llm_mock_mode else 'Live'} mode.",
            )
        )

        return PipelineExecutionOutput(
            state=final_state,
            candidate=persisted_candidate,
            job_posting=saved_job,
            application=saved_application,
        )
