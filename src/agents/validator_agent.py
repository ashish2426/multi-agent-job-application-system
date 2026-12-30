"""Validator Agent: audits generated drafts against candidate evidence and citations."""

from __future__ import annotations

import re

from src.agents.skill_catalog import COMMON_TECH_SKILLS, skill_matches_corpus
from src.config.settings import Settings
from src.models.schemas import (
    CandidateProfile,
    ClaimVerification,
    GeneratedDocuments,
    MatchResult,
    ResearchReport,
    ValidationResult,
)
from src.utils.privacy import detect_sensitive_pii


class ValidatorAgent:
    """Verifies factual claims, source citations, and privacy compliance."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run(
        self,
        candidate: CandidateProfile,
        research_report: ResearchReport,
        match_result: MatchResult,
        generated_documents: GeneratedDocuments,
    ) -> tuple[ValidationResult, list[str]]:
        """Validate generated drafts against resume evidence and research citations."""
        warnings: list[str] = []
        combined_draft = "\n".join(
            [
                generated_documents.cover_letter,
                generated_documents.recruiter_outreach_email,
                generated_documents.linkedin_connection_note,
            ]
        )

        verified_claims: list[ClaimVerification] = []
        unsupported_claims: list[ClaimVerification] = []

        # 1. Verify every technical skill mentioned in generated drafts against candidate evidence.
        candidate_corpus = candidate.resume_text
        for skill in COMMON_TECH_SKILLS:
            if re.search(rf"(?<![a-z0-9]){re.escape(skill.lower())}(?![a-z0-9])", combined_draft.lower()):
                supported, excerpt = skill_matches_corpus(skill, candidate_corpus, candidate.skills)
                if supported:
                    verified_claims.append(
                        ClaimVerification(
                            claim=f"Candidate has experience with {skill}",
                            status="verified",
                            supporting_evidence=excerpt or f"Present in candidate profile/resume ({skill}).",
                            source_reference="Candidate Resume / Skills",
                        )
                    )
                else:
                    unsupported_claims.append(
                        ClaimVerification(
                            claim=f"Draft claims familiarity with {skill}, which is not in candidate resume",
                            status="unsupported",
                            supporting_evidence="",
                            source_reference="Candidate Resume / Skills",
                            note=f"Remove '{skill}' from draft or add verified evidence to resume.",
                        )
                    )

        # 2. Verify years of experience claims.
        exp_mentions = [float(m) for m in re.findall(r"(\d+(?:\.\d+)?)\+?\s*years?", combined_draft.lower())]
        for claimed_years in exp_mentions:
            if claimed_years <= candidate.years_experience + 0.5:
                verified_claims.append(
                    ClaimVerification(
                        claim=f"Candidate has {claimed_years:g} years of experience",
                        status="verified",
                        supporting_evidence=f"Candidate profile records {candidate.years_experience:g} years.",
                        source_reference="Candidate Profile",
                    )
                )
            else:
                unsupported_claims.append(
                    ClaimVerification(
                        claim=f"Draft claims {claimed_years:g} years of experience, exceeding profile ({candidate.years_experience:g})",
                        status="unsupported",
                        supporting_evidence=f"Profile states {candidate.years_experience:g} years.",
                        source_reference="Candidate Profile",
                        note="Align years of experience strictly with candidate profile.",
                    )
                )

        # 3. Verify company/role grounding against ResearchReport & citations.
        if research_report.company_name.lower() in combined_draft.lower():
            citation_ref = (
                research_report.citations[0].url if research_report.citations else "No URL"
            )
            verified_claims.append(
                ClaimVerification(
                    claim=f"Targets {research_report.job_title} at {research_report.company_name}",
                    status="verified",
                    supporting_evidence=research_report.role_summary[:160],
                    source_reference=citation_ref,
                )
            )

        # 4. Audit citations.
        citation_issues: list[str] = []
        if not research_report.citations:
            citation_issues.append("Research report has zero source citations.")
        else:
            for idx, citation in enumerate(research_report.citations, start=1):
                if not (
                    citation.url.startswith("http://")
                    or citation.url.startswith("https://")
                    or citation.url.startswith("user://")
                ):
                    citation_issues.append(f"Citation #{idx} has an unrecognized URL scheme: {citation.url}")
                if citation.source_type == "mock":
                    warnings.append(
                        f"Citation '{citation.title}' is a mock placeholder (configure TAVILY_API_KEY or SERPER_API_KEY for live web citations)."
                    )

        # 5. Check for sensitive PII leakage in generated artifacts.
        pii_leak_warnings = detect_sensitive_pii(combined_draft)

        # 6. Compute validation decision and confidence score.
        total_claims = len(verified_claims) + len(unsupported_claims)
        base_confidence = (
            (len(verified_claims) / total_claims) * 100.0 if total_claims > 0 else 80.0
        )
        penalty = len(unsupported_claims) * 15.0 + len(citation_issues) * 10.0 + len(pii_leak_warnings) * 20.0
        confidence_score = round(max(0.0, min(100.0, base_confidence - penalty)), 1)

        is_valid = (
            len(unsupported_claims) == 0
            and len(citation_issues) == 0
            and len(pii_leak_warnings) == 0
            and len(verified_claims) > 0
        )

        recommendations: list[str] = []
        if unsupported_claims:
            recommendations.append("Revise drafts to remove or qualify unsupported skill/experience claims.")
        if citation_issues:
            recommendations.append("Attach valid job posting URLs or run with a configured search API.")
        if pii_leak_warnings:
            recommendations.append("Remove sensitive personal identifiers (phone, address, SSN) from generated drafts.")
        if not recommendations:
            recommendations.append(
                f"All {len(verified_claims)} audited claims are grounded in candidate evidence and research sources."
            )

        summary = (
            f"Validation {'PASSED' if is_valid else 'NEEDS REVIEW'}: "
            f"{len(verified_claims)} verified claim(s), {len(unsupported_claims)} unsupported claim(s), "
            f"{len(citation_issues)} citation issue(s), confidence {confidence_score:.1f}%."
        )

        result = ValidationResult(
            is_valid=is_valid,
            confidence_score=confidence_score,
            verified_claims=verified_claims,
            unsupported_claims=unsupported_claims,
            citation_issues=citation_issues,
            pii_leak_warnings=pii_leak_warnings,
            recommendations=recommendations,
            summary=summary,
        )
        return result, warnings
