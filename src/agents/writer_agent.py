"""Writer Agent: generates personalized, evidence-grounded cover letters and outreach."""

from __future__ import annotations

from pydantic import BaseModel, Field

from src.agents.base import invoke_structured_llm
from src.config.settings import Settings
from src.models.schemas import (
    CandidateProfile,
    GeneratedDocuments,
    MatchResult,
    ResearchReport,
    ValidationResult,
)


class _LLMDocumentsOutput(BaseModel):
    cover_letter: str
    recruiter_outreach_email: str
    linkedin_connection_note: str
    key_talking_points: list[str] = Field(default_factory=list)


class WriterAgent:
    """Drafts tailored cover letters and recruiter outreach messages grounded in evidence."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run(
        self,
        candidate: CandidateProfile,
        research_report: ResearchReport,
        match_result: MatchResult,
        sanitized_resume_text: str | None = None,
        tone: str = "professional",
        prior_validation: ValidationResult | None = None,
    ) -> tuple[GeneratedDocuments, list[str]]:
        """Generate or revise personalized job application documents."""
        warnings: list[str] = []
        resume_context = sanitized_resume_text or candidate.resume_text

        revision_instructions = ""
        if prior_validation and prior_validation.unsupported_claims:
            flagged = "; ".join(c.claim for c in prior_validation.unsupported_claims)
            revision_instructions = (
                f"\nIMPORTANT REVISION FEEDBACK: Remove or soften these unsupported claims "
                f"found by the Validator Agent: {flagged}"
            )

        if not self.settings.is_llm_mock_mode:
            system_prompt = (
                "You are an Executive Career Writer. Draft a personalized cover letter, "
                "a concise recruiter outreach email, and a short LinkedIn connection note (<= 300 chars). "
                "STRICT GROUNDING RULE: Only reference skills, experience, and achievements that appear "
                "in the candidate's resume or matched skills. Never fabricate metrics, employers, degrees, "
                "or missing skills. Never include raw SSN, phone numbers, or street addresses."
            )
            user_prompt = (
                f"Tone: {tone}\n"
                f"Candidate Name: {candidate.full_name}\n"
                f"Candidate Headline: {candidate.headline or 'Software Engineer'}\n"
                f"Years Experience: {candidate.years_experience}\n"
                f"Matched Skills: {match_result.matching_skills}\n"
                f"Missing Skills (DO NOT claim these): {match_result.missing_skills}\n"
                f"Target Company: {research_report.company_name}\n"
                f"Target Role: {research_report.job_title}\n"
                f"Company Summary: {research_report.company_summary}\n"
                f"Role Summary: {research_report.role_summary}\n"
                f"Sanitized Resume:\n{resume_context[:3000]}\n"
                f"{revision_instructions}"
            )
            llm_out, llm_warning = invoke_structured_llm(
                self.settings, system_prompt, user_prompt, _LLMDocumentsOutput
            )
            if llm_warning:
                warnings.append(llm_warning)
            if llm_out is not None:
                return (
                    GeneratedDocuments(
                        cover_letter=llm_out.cover_letter.strip(),
                        recruiter_outreach_email=llm_out.recruiter_outreach_email.strip(),
                        linkedin_connection_note=llm_out.linkedin_connection_note.strip()[:580],
                        key_talking_points=llm_out.key_talking_points,
                        tone=tone,
                        used_mock_llm=False,
                    ),
                    warnings,
                )

        docs = self._deterministic_drafts(
            candidate=candidate,
            research_report=research_report,
            match_result=match_result,
            tone=tone,
        )
        return docs, warnings

    @staticmethod
    def _deterministic_drafts(
        candidate: CandidateProfile,
        research_report: ResearchReport,
        match_result: MatchResult,
        tone: str,
    ) -> GeneratedDocuments:
        matched_skills = match_result.matching_skills or candidate.skills[:5] or ["software engineering"]
        skills_phrase = ", ".join(matched_skills[:5])
        exp_phrase = (
            f"{candidate.years_experience:.1f}+ years of hands-on experience"
            if candidate.years_experience > 0
            else "proven hands-on experience"
        )
        evidence_lines = [
            d.evidence_excerpt
            for d in match_result.skill_details
            if d.matched and d.evidence_excerpt and not d.evidence_excerpt.startswith("Listed explicitly")
        ]
        evidence_sentence = (
            f"Specifically, my background includes: {evidence_lines[0]}"
            if evidence_lines
            else f"My experience spans {skills_phrase}, enabling rapid contribution from day one."
        )

        greeting_style = "Dear Hiring Team" if tone != "enthusiastic" else "Hello Hiring Team"
        cover_letter = (
            f"{greeting_style} at {research_report.company_name},\n\n"
            f"I am writing to express my strong interest in the {research_report.job_title} position at "
            f"{research_report.company_name}. With {exp_phrase} and practical expertise in {skills_phrase}, "
            f"I am excited by the opportunity to contribute to your team.\n\n"
            f"{research_report.company_summary} {evidence_sentence}\n\n"
            f"In alignment with your core requirements, I bring verified strength in {skills_phrase}. "
            f"I value clean architecture, automated testing, and measurable product outcomes, and I would "
            f"welcome the chance to discuss how my background aligns with the {research_report.job_title} role.\n\n"
            f"Thank you for your time and consideration.\n\n"
            f"Sincerely,\n{candidate.full_name}"
        )

        recruiter_outreach_email = (
            f"Subject: Interest in {research_report.job_title} at {research_report.company_name}\n\n"
            f"Hi Hiring Team,\n\n"
            f"I recently reviewed the {research_report.job_title} opening at {research_report.company_name} "
            f"and wanted to connect. With {exp_phrase} working with {skills_phrase}, I believe my background "
            f"aligns well with the role's priorities.\n\n"
            f"I would appreciate a brief conversation if you are currently reviewing candidates.\n\n"
            f"Best regards,\n{candidate.full_name}"
        )

        linkedin_note = (
            f"Hi! I'm {candidate.full_name} ({exp_phrase} in {', '.join(matched_skills[:3])}). "
            f"Very interested in the {research_report.job_title} role at {research_report.company_name} "
            f"and would love to connect."
        )[:300]

        talking_points = [
            f"Highlight verified proficiency in {', '.join(matched_skills[:4])}.",
            f"Reference alignment with {research_report.company_name}'s {research_report.job_title} focus.",
            *(
                [f"Proactively address learning plan for: {', '.join(match_result.missing_skills[:3])}."]
                if match_result.missing_skills
                else ["Emphasize readiness across all listed required skills."]
            ),
        ]

        return GeneratedDocuments(
            cover_letter=cover_letter,
            recruiter_outreach_email=recruiter_outreach_email,
            linkedin_connection_note=linkedin_note,
            key_talking_points=talking_points,
            tone=tone,
            used_mock_llm=True,
        )
