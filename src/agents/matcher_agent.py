"""Matcher Agent: compares candidate resume with job requirements with explainable scoring."""

from __future__ import annotations

import re
from pydantic import BaseModel, Field

from src.agents.base import invoke_structured_llm
from src.agents.skill_catalog import extract_skills_from_text, skill_matches_corpus
from src.config.settings import Settings
from src.models.schemas import (
    CandidateProfile,
    MatchResult,
    ResearchReport,
    ScoreBreakdown,
    SkillMatchDetail,
)

_STOPWORDS = {
    "about", "across", "after", "along", "also", "and", "are", "been", "build", "building",
    "company", "experience", "for", "from", "have", "into", "more", "role", "skills",
    "team", "teams", "that", "their", "them", "they", "this", "using", "will", "with",
    "work", "working", "years", "your",
}


class _LLMMatchNarrative(BaseModel):
    strengths: list[str] = Field(default_factory=list)
    gaps_and_recommendations: list[str] = Field(default_factory=list)
    summary: str


class MatcherAgent:
    """Evaluates candidate-job compatibility with transparent, evidence-backed scoring."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run(
        self,
        candidate: CandidateProfile,
        research_report: ResearchReport,
        sanitized_resume_text: str | None = None,
    ) -> tuple[MatchResult, list[str]]:
        """Compare candidate profile against researched job requirements."""
        warnings: list[str] = []
        corpus = sanitized_resume_text or candidate.resume_text
        candidate_skills = list(
            dict.fromkeys(candidate.skills + extract_skills_from_text(corpus))
        )

        required_skills = research_report.required_skills or extract_skills_from_text(
            research_report.role_summary
        )
        preferred_skills = research_report.preferred_skills

        skill_details: list[SkillMatchDetail] = []
        matching_skills: list[str] = []
        missing_skills: list[str] = []
        preferred_matching_skills: list[str] = []

        for skill in required_skills:
            matched, excerpt = skill_matches_corpus(skill, corpus, candidate_skills)
            skill_details.append(
                SkillMatchDetail(
                    skill=skill,
                    category="required",
                    matched=matched,
                    evidence_excerpt=excerpt,
                    weight=1.0,
                )
            )
            if matched:
                matching_skills.append(skill)
            else:
                missing_skills.append(skill)

        for skill in preferred_skills:
            matched, excerpt = skill_matches_corpus(skill, corpus, candidate_skills)
            skill_details.append(
                SkillMatchDetail(
                    skill=skill,
                    category="preferred",
                    matched=matched,
                    evidence_excerpt=excerpt,
                    weight=0.5,
                )
            )
            if matched:
                preferred_matching_skills.append(skill)

        req_score = (
            (len(matching_skills) / len(required_skills)) * 100.0 if required_skills else 75.0
        )
        pref_score = (
            (len(preferred_matching_skills) / len(preferred_skills)) * 100.0
            if preferred_skills
            else 70.0
        )
        inferred_years = (
            candidate.years_experience
            if candidate.years_experience > 0
            else self._infer_years_from_resume(corpus)
        )
        exp_score = self._score_experience(inferred_years, research_report)
        keyword_score = self._score_domain_overlap(corpus, research_report)

        overall_score = round(
            0.55 * req_score + 0.15 * pref_score + 0.15 * exp_score + 0.15 * keyword_score,
            1,
        )
        readiness = self._classify_readiness(overall_score)

        formula_explanation = (
            f"Overall ({overall_score}%) = "
            f"0.55 * Required Skills ({req_score:.1f}%) + "
            f"0.15 * Preferred Skills ({pref_score:.1f}%) + "
            f"0.15 * Experience Alignment ({exp_score:.1f}%) + "
            f"0.15 * Domain Overlap ({keyword_score:.1f}%)"
        )
        breakdown = ScoreBreakdown(
            required_skills_score=round(req_score, 1),
            preferred_skills_score=round(pref_score, 1),
            experience_alignment_score=round(exp_score, 1),
            domain_keyword_score=round(keyword_score, 1),
            formula_explanation=formula_explanation,
        )

        strengths, gaps, summary = self._deterministic_narrative(
            candidate, research_report, overall_score, matching_skills, missing_skills, preferred_matching_skills
        )

        if not self.settings.is_llm_mock_mode:
            system_prompt = (
                "You are a Senior Career Matcher Analyst. Summarize the candidate-role fit concisely "
                "using ONLY the provided matched skills, missing skills, and score breakdown. "
                "Do not alter the scores or invent unverified experience."
            )
            user_prompt = (
                f"Role: {research_report.job_title} at {research_report.company_name}\n"
                f"Compatibility Score: {overall_score}% ({readiness})\n"
                f"Matching Required Skills: {matching_skills}\n"
                f"Missing Required Skills: {missing_skills}\n"
                f"Matching Preferred Skills: {preferred_matching_skills}\n"
                f"Candidate Years Experience: {candidate.years_experience}\n"
                f"Breakdown: {formula_explanation}\n"
            )
            narrative, llm_warning = invoke_structured_llm(
                self.settings, system_prompt, user_prompt, _LLMMatchNarrative
            )
            if llm_warning:
                warnings.append(llm_warning)
            if narrative is not None and narrative.summary.strip():
                strengths = narrative.strengths or strengths
                gaps = narrative.gaps_and_recommendations or gaps
                summary = narrative.summary

        result = MatchResult(
            compatibility_score=overall_score,
            readiness_level=readiness,
            matching_skills=matching_skills,
            missing_skills=missing_skills,
            preferred_matching_skills=preferred_matching_skills,
            skill_details=skill_details,
            score_breakdown=breakdown,
            strengths=strengths,
            gaps_and_recommendations=gaps,
            summary=summary,
        )
        return result, warnings

    @staticmethod
    def _infer_years_from_resume(corpus: str) -> float:
        matches = [float(m) for m in re.findall(r"(\d+(?:\.\d+)?)\+?\s*years?", corpus.lower())]
        return max(matches) if matches else 0.0

    @staticmethod
    def _score_experience(years_exp: float, report: ResearchReport) -> float:
        text = f"{report.job_title} {report.role_summary} {' '.join(report.responsibilities)}".lower()
        year_matches = [int(m) for m in re.findall(r"(\d+)\+?\s*years?", text)]
        if year_matches:
            target_years = max(year_matches)
        elif any(k in text for k in ("principal", "staff", "lead")):
            target_years = 7
        elif "senior" in text or "sr." in text:
            target_years = 5
        elif any(k in text for k in ("junior", "entry", "associate")):
            target_years = 1
        else:
            target_years = 3

        if years_exp >= target_years:
            return 100.0
        if target_years <= 0:
            return 80.0
        ratio = years_exp / target_years
        return round(max(25.0, min(100.0, ratio * 100.0)), 1)

    @staticmethod
    def _score_domain_overlap(corpus: str, report: ResearchReport) -> float:
        target_text = " ".join(
            [report.role_summary, report.company_summary, *report.responsibilities]
        ).lower()
        target_tokens = {
            tok
            for tok in re.findall(r"[a-z]{4,}", target_text)
            if tok not in _STOPWORDS
        }
        if not target_tokens:
            return 70.0
        corpus_tokens = set(re.findall(r"[a-z]{4,}", corpus.lower()))
        overlap = len(target_tokens & corpus_tokens) / len(target_tokens)
        return round(min(100.0, max(20.0, overlap * 160.0)), 1)

    @staticmethod
    def _classify_readiness(score: float) -> str:
        if score >= 80.0:
            return "Strong Match"
        if score >= 65.0:
            return "Good Match"
        if score >= 45.0:
            return "Moderate Match"
        return "Low Match"

    @staticmethod
    def _deterministic_narrative(
        candidate: CandidateProfile,
        report: ResearchReport,
        overall_score: float,
        matching: list[str],
        missing: list[str],
        preferred_matching: list[str],
    ) -> tuple[list[str], list[str], str]:
        strengths: list[str] = []
        if matching:
            strengths.append(f"Demonstrated alignment in required skills: {', '.join(matching)}.")
        if preferred_matching:
            strengths.append(f"Meets preferred qualifications: {', '.join(preferred_matching)}.")
        if candidate.years_experience > 0:
            strengths.append(f"Brings {candidate.years_experience:.1f} years of relevant experience.")

        gaps: list[str] = []
        if missing:
            gaps.append(
                f"Address missing required skills explicitly or gain project evidence for: {', '.join(missing)}."
            )
        else:
            gaps.append("All identified required skills are supported; emphasize measurable project impact.")

        summary = (
            f"Candidate achieves a {overall_score:.1f}% compatibility score for {report.job_title} "
            f"at {report.company_name}, matching {len(matching)} of {len(matching) + len(missing)} "
            f"identified required skills."
        )
        return strengths, gaps, summary
