"""LangGraph multi-agent workflow orchestration with error handling and revision loop."""

from __future__ import annotations

import logging
import uuid
from typing import Literal

from langgraph.graph import END, START, StateGraph

from src.agents.matcher_agent import MatcherAgent
from src.agents.research_agent import ResearchAgent
from src.agents.validator_agent import ValidatorAgent
from src.agents.writer_agent import WriterAgent
from src.config.settings import Settings, get_settings
from src.models.schemas import CandidateProfile, JobTargetInput
from src.models.state import AgentState
from src.utils.privacy import redact_pii

logger = logging.getLogger(__name__)


def build_application_workflow(
    settings: Settings | None = None,
    research_agent: ResearchAgent | None = None,
    matcher_agent: MatcherAgent | None = None,
    writer_agent: WriterAgent | None = None,
    validator_agent: ValidatorAgent | None = None,
):
    """Build and compile the LangGraph StateGraph connecting all four agents."""
    cfg = settings or get_settings()
    researcher = research_agent or ResearchAgent(cfg)
    matcher = matcher_agent or MatcherAgent(cfg)
    writer = writer_agent or WriterAgent(cfg)
    validator = validator_agent or ValidatorAgent(cfg)

    def prepare_privacy_node(state: AgentState) -> dict:
        try:
            candidate = state["candidate"]
            if cfg.mask_pii_for_llm:
                redaction = redact_pii(candidate.resume_text)
                sanitized_text = redaction.sanitized_text
                redacted_types = redaction.redacted_types
            else:
                sanitized_text = candidate.resume_text
                redacted_types = []
            return {
                "sanitized_resume_text": sanitized_text,
                "pii_redacted_types": redacted_types,
                "current_step": "prepare_privacy",
                "completed_steps": ["prepare_privacy"],
                "status": "Running",
            }
        except Exception as exc:
            logger.exception("Privacy preparation failed")
            return {
                "current_step": "prepare_privacy",
                "errors": [f"Privacy preparation failed: {exc}"],
                "status": "Failed",
            }

    def research_node(state: AgentState) -> dict:
        try:
            report, warnings = researcher.run(state["job_target"])
            return {
                "research_report": report,
                "warnings": warnings,
                "current_step": "research_agent",
                "completed_steps": ["research_agent"],
            }
        except Exception as exc:
            logger.exception("Research Agent failed")
            return {
                "current_step": "research_agent",
                "errors": [f"Research Agent error: {exc}"],
                "status": "Failed",
            }

    def matcher_node(state: AgentState) -> dict:
        try:
            match_result, warnings = matcher.run(
                candidate=state["candidate"],
                research_report=state["research_report"],
                sanitized_resume_text=state.get("sanitized_resume_text"),
            )
            return {
                "match_result": match_result,
                "warnings": warnings,
                "current_step": "matcher_agent",
                "completed_steps": ["matcher_agent"],
            }
        except Exception as exc:
            logger.exception("Matcher Agent failed")
            return {
                "current_step": "matcher_agent",
                "errors": [f"Matcher Agent error: {exc}"],
                "status": "Failed",
            }

    def writer_node(state: AgentState) -> dict:
        try:
            prior_validation = state.get("validation_result")
            revision_count = state.get("revision_count", 0)
            if prior_validation is not None:
                revision_count += 1

            docs, warnings = writer.run(
                candidate=state["candidate"],
                research_report=state["research_report"],
                match_result=state["match_result"],
                sanitized_resume_text=state.get("sanitized_resume_text"),
                tone=state.get("tone", "professional"),
                prior_validation=prior_validation,
            )
            return {
                "generated_documents": docs,
                "revision_count": revision_count,
                "warnings": warnings,
                "current_step": "writer_agent",
                "completed_steps": ["writer_agent"],
            }
        except Exception as exc:
            logger.exception("Writer Agent failed")
            return {
                "current_step": "writer_agent",
                "errors": [f"Writer Agent error: {exc}"],
                "status": "Failed",
            }

    def validator_node(state: AgentState) -> dict:
        try:
            validation, warnings = validator.run(
                candidate=state["candidate"],
                research_report=state["research_report"],
                match_result=state["match_result"],
                generated_documents=state["generated_documents"],
            )
            final_status = "Validated" if validation.is_valid else "Needs Review"
            return {
                "validation_result": validation,
                "warnings": warnings,
                "current_step": "validator_agent",
                "completed_steps": ["validator_agent"],
                "status": final_status,
            }
        except Exception as exc:
            logger.exception("Validator Agent failed")
            return {
                "current_step": "validator_agent",
                "errors": [f"Validator Agent error: {exc}"],
                "status": "Failed",
            }

    def route_if_healthy(next_node: str):
        def _router(state: AgentState) -> Literal["__end__"] | str:
            if state.get("errors"):
                return END
            return next_node

        return _router

    def route_after_validation(state: AgentState) -> Literal["writer_agent", "__end__"]:
        if state.get("errors"):
            return END
        validation = state.get("validation_result")
        revision_count = state.get("revision_count", 0)
        max_revisions = state.get("max_revisions", 1)
        if validation and not validation.is_valid and validation.unsupported_claims:
            if revision_count < max_revisions:
                return "writer_agent"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("prepare_privacy", prepare_privacy_node)
    graph.add_node("research_agent", research_node)
    graph.add_node("matcher_agent", matcher_node)
    graph.add_node("writer_agent", writer_node)
    graph.add_node("validator_agent", validator_node)

    graph.add_edge(START, "prepare_privacy")
    graph.add_conditional_edges(
        "prepare_privacy",
        route_if_healthy("research_agent"),
        {"research_agent": "research_agent", END: END},
    )
    graph.add_conditional_edges(
        "research_agent",
        route_if_healthy("matcher_agent"),
        {"matcher_agent": "matcher_agent", END: END},
    )
    graph.add_conditional_edges(
        "matcher_agent",
        route_if_healthy("writer_agent"),
        {"writer_agent": "writer_agent", END: END},
    )
    graph.add_conditional_edges(
        "writer_agent",
        route_if_healthy("validator_agent"),
        {"validator_agent": "validator_agent", END: END},
    )
    graph.add_conditional_edges(
        "validator_agent",
        route_after_validation,
        {"writer_agent": "writer_agent", END: END},
    )

    return graph.compile()


def run_application_workflow(
    candidate: CandidateProfile,
    job_target: JobTargetInput,
    settings: Settings | None = None,
    tone: str = "professional",
    max_revisions: int = 1,
) -> AgentState:
    """Execute the full multi-agent workflow and return final AgentState."""
    cfg = settings or get_settings()
    compiled_graph = build_application_workflow(settings=cfg)

    initial_state: AgentState = {
        "run_id": uuid.uuid4().hex[:12],
        "candidate": candidate,
        "job_target": job_target,
        "tone": tone,
        "revision_count": 0,
        "max_revisions": max_revisions,
        "completed_steps": [],
        "errors": [],
        "warnings": [],
        "status": "Initialized",
    }
    return compiled_graph.invoke(initial_state)
