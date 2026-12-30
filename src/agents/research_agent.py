"""Research Agent: gathers company info, role requirements, and source citations."""

from __future__ import annotations

import re
from pydantic import BaseModel, Field

from src.agents.base import invoke_structured_llm
from src.agents.skill_catalog import extract_skills_from_text
from src.config.settings import Settings
from src.models.schemas import JobTargetInput, ResearchReport, SourceCitation
from src.utils.search_client import SearchBundle, SearchClient


class _LLMResearchSynthesis(BaseModel):
    company_summary: str
    role_summary: str
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    application_details: str = ""
    salary_or_benefits: str | None = None


class ResearchAgent:
    """Researches job postings, company context, required skills, and application details."""

    def __init__(self, settings: Settings, search_client: SearchClient | None = None) -> None:
        self.settings = settings
        self.search_client = search_client or SearchClient(settings)

    def run(self, job_target: JobTargetInput) -> tuple[ResearchReport, list[str]]:
        """Execute job and company research and return (ResearchReport, warnings)."""
        bundle: SearchBundle = self.search_client.search_job_and_company(
            company_name=job_target.company_name,
            job_title=job_target.job_title,
            job_url=job_target.job_url,
            query_override=job_target.research_query_override,
        )
        warnings = list(bundle.warnings)

        citations = list(bundle.citations)
        if job_target.job_description.strip():
            citations.insert(
                0,
                SourceCitation(
                    title=f"User-Provided Job Description: {job_target.company_name} - {job_target.job_title}",
                    url=job_target.job_url or "user://job-description",
                    snippet=" ".join(job_target.job_description.strip().split())[:280],
                    source_type="user_input",
                ),
            )

        combined_context = "\n\n".join(
            [
                f"Job Description:\n{job_target.job_description.strip()}" if job_target.job_description.strip() else "",
                "Web Research Snippets:\n" + "\n".join(bundle.raw_snippets) if bundle.raw_snippets else "",
            ]
        ).strip()

        llm_result: _LLMResearchSynthesis | None = None
        if not self.settings.is_llm_mock_mode:
            system_prompt = (
                "You are a Senior Technical Job Research Analyst. "
                "Extract accurate, grounded facts about the company, role, required skills, "
                "preferred skills, responsibilities, and application details solely from the provided context. "
                "Do not invent salary numbers or unverified claims."
            )
            user_prompt = (
                f"Company: {job_target.company_name}\n"
                f"Job Title: {job_target.job_title}\n"
                f"Location: {job_target.location or 'Not specified'}\n"
                f"Job URL: {job_target.job_url or 'Not provided'}\n\n"
                f"{combined_context}"
            )
            llm_result, llm_warning = invoke_structured_llm(
                self.settings, system_prompt, user_prompt, _LLMResearchSynthesis
            )
            if llm_warning:
                warnings.append(llm_warning)

        if llm_result is not None:
            report = ResearchReport(
                company_name=job_target.company_name,
                job_title=job_target.job_title,
                job_url=job_target.job_url,
                company_summary=llm_result.company_summary,
                role_summary=llm_result.role_summary,
                required_skills=llm_result.required_skills,
                preferred_skills=llm_result.preferred_skills,
                responsibilities=llm_result.responsibilities,
                application_details=llm_result.application_details
                or self._default_application_details(job_target),
                salary_or_benefits=llm_result.salary_or_benefits,
                citations=citations,
                used_mock_data=bundle.used_mock_data,
                search_provider=bundle.provider,
            )
            return report, warnings

        report = self._deterministic_synthesis(job_target, bundle, citations)
        return report, warnings

    def _deterministic_synthesis(
        self,
        job_target: JobTargetInput,
        bundle: SearchBundle,
        citations: list[SourceCitation],
    ) -> ResearchReport:
        jd_text = job_target.job_description.strip()
        full_text = f"{jd_text}\n" + "\n".join(bundle.raw_snippets)

        required_skills, preferred_skills = self._extract_required_and_preferred_skills(
            jd_text, full_text
        )
        responsibilities = self._extract_responsibilities(jd_text, job_target.job_title)
        salary_info = self._extract_salary(jd_text)

        company_snippets = [c.snippet for c in bundle.citations if c.snippet]
        company_summary = (
            f"{job_target.company_name} is hiring for {job_target.job_title}. "
            + (company_snippets[-1] if company_snippets else "Company values engineering quality and delivery.")
        )
        role_summary = (
            f"The {job_target.job_title} role at {job_target.company_name} focuses on "
            + (
                ", ".join(required_skills[:5])
                if required_skills
                else "core software engineering and product execution"
            )
            + "."
        )

        return ResearchReport(
            company_name=job_target.company_name,
            job_title=job_target.job_title,
            job_url=job_target.job_url,
            company_summary=company_summary,
            role_summary=role_summary,
            required_skills=required_skills,
            preferred_skills=preferred_skills,
            responsibilities=responsibilities,
            application_details=self._default_application_details(job_target),
            salary_or_benefits=salary_info,
            citations=citations,
            used_mock_data=bundle.used_mock_data,
            search_provider=bundle.provider,
        )

    @staticmethod
    def _extract_required_and_preferred_skills(
        jd_text: str, full_text: str
    ) -> tuple[list[str], list[str]]:
        if not jd_text:
            extracted = extract_skills_from_text(full_text)
            if not extracted:
                extracted = ["Python", "SQL", "REST APIs", "Git", "System Design"]
            return extracted[:6], extracted[6:10]

        lowered = jd_text.lower()
        split_markers = ("preferred", "nice to have", "bonus", "plus")
        split_idx = len(jd_text)
        for marker in split_markers:
            idx = lowered.find(marker)
            if idx != -1 and idx < split_idx:
                split_idx = idx

        req_section = jd_text[:split_idx]
        pref_section = jd_text[split_idx:]

        required = extract_skills_from_text(req_section)
        preferred = [s for s in extract_skills_from_text(pref_section) if s not in required]

        if not required:
            required = extract_skills_from_text(full_text)[:6] or ["Python", "SQL", "REST APIs"]
        return required, preferred

    @staticmethod
    def _extract_responsibilities(jd_text: str, job_title: str) -> list[str]:
        if jd_text:
            bullets = [
                line.lstrip("-*• ").strip()
                for line in jd_text.splitlines()
                if line.strip().startswith(("-", "*", "•")) and len(line.strip()) > 15
            ]
            if bullets:
                return bullets[:6]
        return [
            f"Design, build, and maintain production capabilities as a {job_title}.",
            "Collaborate across engineering and product teams to deliver reliable features.",
            "Write automated tests, conduct code reviews, and maintain technical documentation.",
        ]

    @staticmethod
    def _extract_salary(jd_text: str) -> str | None:
        match = re.search(
            r"\$\s?\d{2,3}[,\d{3}]*(?:\s?[-–to]+\s?\$?\s?\d{2,3}[,\d{3}]*)?",
            jd_text,
            re.IGNORECASE,
        )
        return match.group(0) if match else None

    @staticmethod
    def _default_application_details(job_target: JobTargetInput) -> str:
        target = job_target.job_url or f"{job_target.company_name} careers portal"
        loc = f" Location: {job_target.location}." if job_target.location else ""
        return (
            f"Apply manually via {target}.{loc} "
            "Prepare a tailored cover letter and verified resume highlights; automatic submission is disabled."
        )
