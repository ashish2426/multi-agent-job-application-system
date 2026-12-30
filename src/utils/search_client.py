"""Configured web search and job URL retrieval client with citation tracking."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from src.config.settings import Settings
from src.models.schemas import SourceCitation

logger = logging.getLogger(__name__)


class SearchBundle(BaseModel):
    """Aggregated web search results and source citations."""

    provider: str
    queries: list[str] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(default_factory=list)
    raw_snippets: list[str] = Field(default_factory=list)
    used_mock_data: bool = False
    warnings: list[str] = Field(default_factory=list)


class SearchClient:
    """Fetches company and role intelligence using Tavily, Serper, URL fetch, or mock fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def search_job_and_company(
        self,
        company_name: str,
        job_title: str,
        job_url: str | None = None,
        query_override: str | None = None,
    ) -> SearchBundle:
        """Run targeted research queries and return structured source citations."""
        provider = self.settings.active_search_provider
        queries = (
            [query_override]
            if query_override
            else [
                f"{company_name} {job_title} job requirements skills responsibilities",
                f"{company_name} company overview engineering culture products",
            ]
        )

        citations: list[SourceCitation] = []
        raw_snippets: list[str] = []
        warnings: list[str] = []

        if job_url and not self.settings.use_mock_mode:
            page_citation, page_text, page_warning = self._fetch_job_url(job_url, company_name, job_title)
            if page_citation is not None:
                citations.append(page_citation)
            if page_text:
                raw_snippets.append(page_text)
            if page_warning:
                warnings.append(page_warning)

        if provider == "tavily":
            try:
                tavily_citations, tavily_snippets = self._search_tavily(queries)
                citations.extend(tavily_citations)
                raw_snippets.extend(tavily_snippets)
                if citations:
                    return SearchBundle(
                        provider="tavily",
                        queries=queries,
                        citations=self._dedupe_citations(citations),
                        raw_snippets=raw_snippets,
                        used_mock_data=False,
                        warnings=warnings,
                    )
            except Exception as exc:
                logger.warning("Tavily search failed, falling back to mock search: %s", exc)
                warnings.append(f"Tavily search error ({exc}); used fallback research.")

        elif provider == "serper":
            try:
                serper_citations, serper_snippets = self._search_serper(queries)
                citations.extend(serper_citations)
                raw_snippets.extend(serper_snippets)
                if citations:
                    return SearchBundle(
                        provider="serper",
                        queries=queries,
                        citations=self._dedupe_citations(citations),
                        raw_snippets=raw_snippets,
                        used_mock_data=False,
                        warnings=warnings,
                    )
            except Exception as exc:
                logger.warning("Serper search failed, falling back to mock search: %s", exc)
                warnings.append(f"Serper search error ({exc}); used fallback research.")

        mock_citations, mock_snippets = self._mock_search(company_name, job_title, job_url)
        citations.extend(mock_citations)
        raw_snippets.extend(mock_snippets)
        return SearchBundle(
            provider="mock" if not citations or provider == "mock" else provider,
            queries=queries,
            citations=self._dedupe_citations(citations),
            raw_snippets=raw_snippets,
            used_mock_data=True,
            warnings=warnings,
        )

    def _fetch_job_url(
        self, url: str, company_name: str, job_title: str
    ) -> tuple[SourceCitation | None, str, str | None]:
        """Attempt to fetch a public job posting URL and extract readable text."""
        if not (url.startswith("http://") or url.startswith("https://")):
            return None, "", "Skipped job URL fetch because scheme is not http/https."
        try:
            headers = {"User-Agent": "MultiAgentJobAssistant/1.0 (+research)"}
            with httpx.Client(
                timeout=self.settings.request_timeout_seconds, follow_redirects=True
            ) as client:
                response = client.get(url, headers=headers)
                response.raise_for_status()
            content_type = response.headers.get("content-type", "").lower()
            if content_type and "html" not in content_type and "text" not in content_type:
                return None, "", f"Unsupported job URL content type: {content_type}."
            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            title = (soup.title.string or "").strip() if soup.title and soup.title.string else f"{company_name} - {job_title}"
            text = " ".join(soup.get_text(separator=" ").split())
            excerpt = text[:3000]
            citation = SourceCitation(
                title=title[:140],
                url=str(response.url),
                snippet=excerpt[:320],
                source_type="job_posting",
            )
            return citation, excerpt, None
        except Exception as exc:
            return None, "", f"Could not fetch job URL ({exc}); continuing with provided/search context."

    def _search_tavily(self, queries: list[str]) -> tuple[list[SourceCitation], list[str]]:
        from tavily import TavilyClient

        api_key = self.settings.tavily_api_key.get_secret_value()  # type: ignore[union-attr]
        client = TavilyClient(api_key=api_key)
        citations: list[SourceCitation] = []
        snippets: list[str] = []

        for idx, query in enumerate(queries):
            result: dict[str, Any] = client.search(
                query=query,
                search_depth="basic",
                max_results=4,
            )
            for item in result.get("results", []):
                url = item.get("url", "")
                title = item.get("title") or url or "Web Source"
                content = " ".join((item.get("content") or "").split())
                if not url:
                    continue
                citations.append(
                    SourceCitation(
                        title=title[:140],
                        url=url,
                        snippet=content[:320],
                        source_type="job_posting" if idx == 0 else "company_site",
                    )
                )
                if content:
                    snippets.append(f"[{title}] ({url}): {content}")
        return citations, snippets

    def _search_serper(self, queries: list[str]) -> tuple[list[SourceCitation], list[str]]:
        api_key = self.settings.serper_api_key.get_secret_value()  # type: ignore[union-attr]
        headers = {"X-API-KEY": api_key, "Content-Type": "application/json"}
        citations: list[SourceCitation] = []
        snippets: list[str] = []

        with httpx.Client(timeout=self.settings.request_timeout_seconds) as client:
            for idx, query in enumerate(queries):
                resp = client.post(
                    "https://google.serper.dev/search",
                    headers=headers,
                    json={"q": query, "num": 4},
                )
                resp.raise_for_status()
                data = resp.json()
                for item in data.get("organic", []):
                    url = item.get("link", "")
                    title = item.get("title") or url or "Search Result"
                    snippet = " ".join((item.get("snippet") or "").split())
                    if not url:
                        continue
                    citations.append(
                        SourceCitation(
                            title=title[:140],
                            url=url,
                            snippet=snippet[:320],
                            source_type="job_posting" if idx == 0 else "company_site",
                        )
                    )
                    if snippet:
                        snippets.append(f"[{title}] ({url}): {snippet}")
        return citations, snippets

    @staticmethod
    def _mock_search(
        company_name: str, job_title: str, job_url: str | None
    ) -> tuple[list[SourceCitation], list[str]]:
        slug = "-".join(company_name.lower().split())
        role_citation = SourceCitation(
            title=f"{company_name} — {job_title} Role Brief (Mock Reference)",
            url=job_url or f"https://example.com/careers/{slug}/role",
            snippet=(
                f"Mock research profile for {job_title} at {company_name}: emphasizes "
                "production software delivery, cross-functional collaboration, and measurable impact."
            ),
            source_type="mock",
        )
        company_citation = SourceCitation(
            title=f"{company_name} Company & Engineering Overview (Mock Reference)",
            url=f"https://example.com/companies/{slug}",
            snippet=(
                f"{company_name} builds scalable software products and values clear engineering "
                "ownership, automated testing, and reliable architecture."
            ),
            source_type="mock",
        )
        snippets = [
            f"{role_citation.title}: {role_citation.snippet}",
            f"{company_citation.title}: {company_citation.snippet}",
        ]
        return [role_citation, company_citation], snippets

    @staticmethod
    def _dedupe_citations(citations: list[SourceCitation]) -> list[SourceCitation]:
        seen: set[str] = set()
        unique: list[SourceCitation] = []
        for c in citations:
            key = c.url.strip().lower()
            if key in seen:
                continue
            seen.add(key)
            unique.append(c)
        return unique
