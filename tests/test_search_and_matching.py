"""Phase 6 tests: configured live search APIs, URL extraction, citations, and resume matching."""

from __future__ import annotations

import sys
from types import SimpleNamespace

from src.agents.matcher_agent import MatcherAgent
from src.agents.research_agent import ResearchAgent
from src.config.settings import build_settings
from src.models.schemas import CandidateProfile, JobTargetInput, ResearchReport


def test_tavily_search_produces_live_citations(monkeypatch) -> None:
    captured_queries: list[str] = []

    class FakeTavilyClient:
        def __init__(self, api_key: str) -> None:
            assert api_key == "tvly-test-key"

        def search(self, query: str, search_depth: str = "basic", max_results: int = 4):
            captured_queries.append(query)
            return {
                "results": [
                    {
                        "title": "Acme AI Senior ML Engineer Posting",
                        "url": "https://boards.example.com/acme/ml",
                        "content": "Requires Python, LangGraph, FastAPI, Docker, and Kubernetes.",
                    }
                ]
            }

    fake_module = SimpleNamespace(TavilyClient=FakeTavilyClient)
    monkeypatch.setitem(sys.modules, "tavily", fake_module)

    settings = build_settings(
        use_mock_mode=False,
        tavily_api_key="tvly-test-key",
        openai_api_key=None,
    )
    target = JobTargetInput(
        company_name="Acme AI",
        job_title="Senior ML Engineer",
    )
    report, warnings = ResearchAgent(settings).run(target)

    assert report.search_provider == "tavily"
    assert report.used_mock_data is False
    assert len(captured_queries) == 2
    assert any(c.url == "https://boards.example.com/acme/ml" for c in report.citations)
    assert "Python" in report.required_skills
    assert "LangGraph" in report.required_skills


def test_serper_search_and_url_fetch_citations(monkeypatch) -> None:
    class FakeResponse:
        def __init__(self, url: str, text: str = "", json_data=None, content_type: str = "text/html") -> None:
            self.url = url
            self.text = text
            self._json = json_data
            self.headers = {"content-type": content_type}

        def raise_for_status(self) -> None:
            return None

        def json(self):
            return self._json

    class FakeHttpxClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url: str, headers=None):
            return FakeResponse(
                url=url,
                text="<html><head><title>Acme Careers - AI Architect</title></head><body><p>Requirements: Python, PostgreSQL, RAG, and AWS.</p></body></html>",
            )

        def post(self, url: str, headers=None, json=None):
            assert headers["X-API-KEY"] == "serper-test-key"
            return FakeResponse(
                url=url,
                json_data={
                    "organic": [
                        {
                            "title": "Acme Engineering Blog",
                            "link": "https://acme.example.com/engineering",
                            "snippet": "Acme builds multi-agent workflows using LangGraph and Python.",
                        }
                    ]
                },
                content_type="application/json",
            )

    monkeypatch.setattr("src.utils.search_client.httpx.Client", FakeHttpxClient)

    settings = build_settings(
        use_mock_mode=False,
        tavily_api_key=None,
        serper_api_key="serper-test-key",
        openai_api_key=None,
    )
    target = JobTargetInput(
        company_name="Acme",
        job_title="AI Architect",
        job_url="https://acme.example.com/jobs/ai-architect",
    )
    report, _ = ResearchAgent(settings).run(target)

    assert report.search_provider == "serper"
    assert report.used_mock_data is False
    urls = {c.url for c in report.citations}
    assert "https://acme.example.com/jobs/ai-architect" in urls
    assert "https://acme.example.com/engineering" in urls
    assert "PostgreSQL" in report.required_skills
    assert "RAG" in report.required_skills


def test_matcher_alias_and_score_ordering(mock_settings) -> None:
    report = ResearchReport(
        company_name="CloudScale",
        job_title="Senior GenAI Engineer",
        company_summary="CloudScale builds LLM retrieval pipelines on AWS.",
        role_summary="Senior GenAI Engineer role requiring 5+ years Python, LLMs, PostgreSQL, CI/CD.",
        required_skills=["Python", "LLMs", "PostgreSQL", "CI/CD"],
        preferred_skills=["Kubernetes"],
        responsibilities=["Build RAG pipelines and automated CI/CD checks."],
    )

    strong_candidate = CandidateProfile(
        full_name="Strong Candidate",
        years_experience=0.0,  # Intentionally 0 to verify inference from resume text
        skills=[],
        resume_text=(
            "6 years building generative ai and large language model platforms in Python. "
            "Managed Postgres databases and continuous integration pipelines."
        ),
    )
    weak_candidate = CandidateProfile(
        full_name="Weak Candidate",
        years_experience=1.0,
        skills=["Java"],
        resume_text="1 year building desktop Java applications and XML reports.",
    )

    matcher = MatcherAgent(mock_settings)
    strong_match, _ = matcher.run(strong_candidate, report)
    weak_match, _ = matcher.run(weak_candidate, report)

    assert strong_match.compatibility_score > weak_match.compatibility_score
    assert set(strong_match.matching_skills) == {"Python", "LLMs", "PostgreSQL", "CI/CD"}
    assert strong_match.score_breakdown.experience_alignment_score == 100.0
    assert weak_match.missing_skills == ["Python", "LLMs", "PostgreSQL", "CI/CD"]
