"""Unit tests for all four AI agents in deterministic mock mode."""

from __future__ import annotations

from src.agents.matcher_agent import MatcherAgent
from src.agents.research_agent import ResearchAgent
from src.agents.validator_agent import ValidatorAgent
from src.agents.writer_agent import WriterAgent
from src.models.schemas import GeneratedDocuments


def test_research_agent_extracts_skills_and_citations(mock_settings, sample_job_target) -> None:
    agent = ResearchAgent(mock_settings)
    report, warnings = agent.run(sample_job_target)

    assert report.company_name == "Acme AI Labs"
    assert report.job_title == "Senior AI Engineer"
    assert "Python" in report.required_skills
    assert "LangGraph" in report.required_skills
    assert len(report.citations) >= 2
    assert any(c.source_type == "user_input" for c in report.citations)


def test_matcher_agent_produces_explainable_score(mock_settings, sample_candidate, sample_job_target) -> None:
    research_report, _ = ResearchAgent(mock_settings).run(sample_job_target)
    match_result, _ = MatcherAgent(mock_settings).run(sample_candidate, research_report)

    assert 0.0 <= match_result.compatibility_score <= 100.0
    assert match_result.compatibility_score >= 70.0
    assert "Python" in match_result.matching_skills
    assert "LangGraph" in match_result.matching_skills
    assert "Overall" in match_result.score_breakdown.formula_explanation
    assert len(match_result.skill_details) >= 1


def test_writer_and_validator_agents_grounding(mock_settings, sample_candidate, sample_job_target) -> None:
    research_report, _ = ResearchAgent(mock_settings).run(sample_job_target)
    match_result, _ = MatcherAgent(mock_settings).run(sample_candidate, research_report)
    docs, _ = WriterAgent(mock_settings).run(sample_candidate, research_report, match_result)

    assert "Acme AI Labs" in docs.cover_letter
    assert "Alex Rivera" in docs.cover_letter
    assert "automatic job application submission is strictly disabled" in docs.auto_submit_disabled_notice.lower()

    validation, _ = ValidatorAgent(mock_settings).run(
        sample_candidate, research_report, match_result, docs
    )
    assert validation.is_valid is True
    assert validation.unsupported_claims == []
    assert validation.confidence_score >= 80.0


def test_validator_flags_unsupported_skill_and_experience(
    mock_settings, sample_candidate, sample_job_target
) -> None:
    research_report, _ = ResearchAgent(mock_settings).run(sample_job_target)
    match_result, _ = MatcherAgent(mock_settings).run(sample_candidate, research_report)

    hallucinated_docs = GeneratedDocuments(
        cover_letter=(
            "Dear Acme AI Labs team, I have 15 years of production Rust and Kubernetes expertise "
            "and look forward to joining as Senior AI Engineer. Sincerely, Alex Rivera."
        ),
        recruiter_outreach_email="Hi, I bring 15 years of Rust experience for Acme AI Labs.",
        linkedin_connection_note="Hi, I am a Rust expert interested in Acme AI Labs.",
    )
    validation, _ = ValidatorAgent(mock_settings).run(
        sample_candidate, research_report, match_result, hallucinated_docs
    )
    assert validation.is_valid is False
    assert len(validation.unsupported_claims) >= 2
