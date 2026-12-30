"""Tests for LangGraph multi-agent workflow orchestration and error handling."""

from __future__ import annotations

from src.agents.writer_agent import WriterAgent
from src.graph.workflow import build_application_workflow
from src.models.schemas import GeneratedDocuments


def test_langgraph_workflow_runs_all_agents(mock_settings, sample_candidate, sample_job_target) -> None:
    app = build_application_workflow(settings=mock_settings)
    final_state = app.invoke(
        {
            "run_id": "run-test-001",
            "candidate": sample_candidate,
            "job_target": sample_job_target,
            "tone": "professional",
            "revision_count": 0,
            "max_revisions": 1,
            "completed_steps": [],
            "errors": [],
            "warnings": [],
        }
    )

    assert final_state["errors"] == []
    assert final_state["completed_steps"] == [
        "prepare_privacy",
        "research_agent",
        "matcher_agent",
        "writer_agent",
        "validator_agent",
    ]
    assert final_state["status"] == "Validated"
    assert final_state["research_report"].company_name == "Acme AI Labs"
    assert final_state["match_result"].compatibility_score >= 70.0
    assert final_state["validation_result"].is_valid is True


def test_langgraph_workflow_revision_loop_fixes_unsupported_claim(
    mock_settings, sample_candidate, sample_job_target
) -> None:
    class FlakyFirstDraftWriter(WriterAgent):
        def __init__(self, settings) -> None:
            super().__init__(settings)
            self.calls = 0

        def run(self, candidate, research_report, match_result, **kwargs):
            self.calls += 1
            if self.calls == 1:
                return (
                    GeneratedDocuments(
                        cover_letter=(
                            "Dear Acme AI Labs, I have 12 years of Rust experience for this Senior AI Engineer role."
                        ),
                        recruiter_outreach_email="Hi, I bring 12 years of Rust experience to Acme AI Labs.",
                        linkedin_connection_note="Hi, Rust engineer interested in Acme AI Labs.",
                    ),
                    [],
                )
            return super().run(candidate, research_report, match_result, **kwargs)

    writer = FlakyFirstDraftWriter(mock_settings)
    app = build_application_workflow(settings=mock_settings, writer_agent=writer)
    final_state = app.invoke(
        {
            "run_id": "run-test-rev",
            "candidate": sample_candidate,
            "job_target": sample_job_target,
            "tone": "professional",
            "revision_count": 0,
            "max_revisions": 1,
            "completed_steps": [],
            "errors": [],
            "warnings": [],
        }
    )

    assert writer.calls == 2
    assert final_state["revision_count"] == 1
    assert final_state["status"] == "Validated"
    assert final_state["validation_result"].is_valid is True


def test_langgraph_workflow_handles_agent_failure_gracefully(
    mock_settings, sample_candidate, sample_job_target
) -> None:
    class BrokenResearchAgent:
        def run(self, job_target):
            raise RuntimeError("Simulated upstream outage")

    app = build_application_workflow(
        settings=mock_settings,
        research_agent=BrokenResearchAgent(),  # type: ignore[arg-type]
    )
    final_state = app.invoke(
        {
            "run_id": "run-test-err",
            "candidate": sample_candidate,
            "job_target": sample_job_target,
            "completed_steps": [],
            "errors": [],
            "warnings": [],
        }
    )

    assert final_state["status"] == "Failed"
    assert any("Simulated upstream outage" in err for err in final_state["errors"])
    assert "matcher_agent" not in final_state["completed_steps"]
