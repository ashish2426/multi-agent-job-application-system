"""Shared skill extraction, normalization, and evidence matching utilities."""

from __future__ import annotations

import re

COMMON_TECH_SKILLS: tuple[str, ...] = (
    "Python",
    "JavaScript",
    "TypeScript",
    "Java",
    "Go",
    "Rust",
    "C++",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "Redis",
    "LangGraph",
    "LangChain",
    "OpenAI",
    "LLMs",
    "RAG",
    "Prompt Engineering",
    "FastAPI",
    "Django",
    "Flask",
    "Streamlit",
    "React",
    "Next.js",
    "Node.js",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Terraform",
    "CI/CD",
    "Git",
    "GitHub Actions",
    "PyTorch",
    "TensorFlow",
    "Scikit-learn",
    "Pandas",
    "NumPy",
    "Pydantic",
    "pytest",
    "REST APIs",
    "GraphQL",
    "Microservices",
    "System Design",
    "Data Pipelines",
    "Airflow",
    "Spark",
    "Machine Learning",
    "NLP",
    "MLOps",
    "Linux",
    "Agile",
)

SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "llms": ("llm", "large language model", "large language models", "generative ai", "genai"),
    "rag": ("rag", "retrieval augmented generation", "retrieval-augmented generation"),
    "ci/cd": ("ci/cd", "cicd", "continuous integration", "continuous delivery"),
    "rest apis": ("rest api", "rest apis", "restful", "rest"),
    "machine learning": ("machine learning", "ml"),
    "nlp": ("nlp", "natural language processing"),
    "aws": ("aws", "amazon web services"),
    "gcp": ("gcp", "google cloud", "google cloud platform"),
    "postgresql": ("postgresql", "postgres"),
    "next.js": ("next.js", "nextjs"),
    "node.js": ("node.js", "nodejs"),
    "scikit-learn": ("scikit-learn", "sklearn"),
    "c++": ("c++", "cpp"),
}


def extract_skills_from_text(text: str) -> list[str]:
    """Extract canonical skills mentioned in a resume or job description."""
    if not text:
        return []
    found: list[str] = []
    lowered = text.lower()
    for skill in COMMON_TECH_SKILLS:
        aliases = SKILL_ALIASES.get(skill.lower(), (skill.lower(),))
        if any(_contains_term(lowered, alias) for alias in aliases):
            found.append(skill)
    return found


def skill_matches_corpus(skill: str, corpus: str, explicit_skills: list[str]) -> tuple[bool, str]:
    """Check whether a skill is supported by explicit skills or text corpus with an excerpt."""
    skill_lower = skill.strip().lower()
    explicit_lower = {s.strip().lower() for s in explicit_skills}

    aliases = SKILL_ALIASES.get(skill_lower, (skill_lower,))
    if skill_lower in explicit_lower or any(alias in explicit_lower for alias in aliases):
        excerpt = _find_excerpt(corpus, aliases) or f"Listed explicitly in candidate skills: {skill}"
        return True, excerpt

    lowered_corpus = corpus.lower()
    for alias in aliases:
        if _contains_term(lowered_corpus, alias):
            return True, _find_excerpt(corpus, (alias,)) or f"Mentioned in resume text ({skill})."

    return False, ""


def _contains_term(lowered_text: str, term: str) -> bool:
    escaped = re.escape(term)
    # Use custom boundaries so symbols like C++ and CI/CD match reliably.
    pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
    return bool(re.search(pattern, lowered_text))


def _find_excerpt(text: str, terms: tuple[str, ...]) -> str:
    if not text:
        return ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines:
        lower_line = line.lower()
        if any(_contains_term(lower_line, term) for term in terms):
            return line[:180]
    return ""
