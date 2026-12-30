"""PDF and plain-text resume extraction utilities."""

from __future__ import annotations

import io
from dataclasses import dataclass

from pypdf import PdfReader

from src.agents.skill_catalog import extract_skills_from_text


@dataclass(frozen=True)
class ParsedResume:
    """Extracted resume text and detected skills."""

    text: str
    page_count: int
    detected_skills: list[str]


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> ParsedResume:
    """Extract readable text and technical skills from uploaded PDF bytes."""
    if not pdf_bytes:
        raise ValueError("Uploaded PDF file is empty.")

    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages_text: list[str] = []
    for page in reader.pages:
        extracted = page.extract_text() or ""
        cleaned = "\n".join(line.strip() for line in extracted.splitlines() if line.strip())
        if cleaned:
            pages_text.append(cleaned)

    full_text = "\n\n".join(pages_text).strip()
    if len(full_text) < 20:
        raise ValueError(
            "Could not extract sufficient readable text from the PDF. "
            "Ensure the PDF contains selectable text (not a scanned-only image)."
        )

    return ParsedResume(
        text=full_text,
        page_count=len(reader.pages),
        detected_skills=extract_skills_from_text(full_text),
    )


def extract_text_from_upload(filename: str, raw_bytes: bytes) -> ParsedResume:
    """Dispatch extraction based on uploaded file extension (.pdf or .txt/.md)."""
    lower_name = filename.lower()
    if lower_name.endswith(".pdf"):
        return extract_text_from_pdf_bytes(raw_bytes)
    if lower_name.endswith((".txt", ".md")):
        decoded = raw_bytes.decode("utf-8", errors="replace").strip()
        if len(decoded) < 20:
            raise ValueError("Uploaded text resume must contain at least 20 characters.")
        return ParsedResume(
            text=decoded,
            page_count=1,
            detected_skills=extract_skills_from_text(decoded),
        )
    raise ValueError("Unsupported file format. Please upload a .pdf, .txt, or .md resume.")
