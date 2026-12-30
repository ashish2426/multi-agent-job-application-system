"""Privacy and PII protection helpers for candidate resume data."""

from __future__ import annotations

import re
from pydantic import BaseModel, Field

_SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\w)"
)
_ADDRESS_PATTERN = re.compile(
    r"\b\d{1,5}\s+[A-Za-z0-9.\- ]{2,35}\s+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way)\b\.?",
    re.IGNORECASE,
)


class PIIRedactionResult(BaseModel):
    """Result of scanning and redacting PII from candidate text."""

    sanitized_text: str
    redacted_types: list[str] = Field(default_factory=list)


def redact_pii(text: str) -> PIIRedactionResult:
    """Redact common personal identifiers (SSN, email, phone, street address)."""
    if not text:
        return PIIRedactionResult(sanitized_text="", redacted_types=[])

    sanitized = text
    redacted_types: list[str] = []

    if _SSN_PATTERN.search(sanitized):
        sanitized = _SSN_PATTERN.sub("[REDACTED_SSN]", sanitized)
        redacted_types.append("SSN")

    if _EMAIL_PATTERN.search(sanitized):
        sanitized = _EMAIL_PATTERN.sub("[REDACTED_EMAIL]", sanitized)
        redacted_types.append("EMAIL")

    if _PHONE_PATTERN.search(sanitized):
        sanitized = _PHONE_PATTERN.sub("[REDACTED_PHONE]", sanitized)
        redacted_types.append("PHONE")

    if _ADDRESS_PATTERN.search(sanitized):
        sanitized = _ADDRESS_PATTERN.sub("[REDACTED_ADDRESS]", sanitized)
        redacted_types.append("ADDRESS")

    return PIIRedactionResult(sanitized_text=sanitized, redacted_types=redacted_types)


def detect_sensitive_pii(text: str) -> list[str]:
    """Check whether generated text accidentally exposes raw sensitive PII."""
    warnings: list[str] = []
    if _SSN_PATTERN.search(text):
        warnings.append("Detected potential SSN pattern in generated output.")
    if _PHONE_PATTERN.search(text):
        warnings.append("Detected raw phone number in generated output.")
    if _ADDRESS_PATTERN.search(text):
        warnings.append("Detected street address in generated output.")
    return warnings


def mask_email(email: str | None) -> str:
    """Mask an email address for safe UI/log display."""
    if not email or "@" not in email:
        return "Not provided"
    local, domain = email.split("@", 1)
    if len(local) <= 1:
        masked_local = "*"
    else:
        masked_local = f"{local[0]}{'*' * min(len(local) - 1, 4)}"
    return f"{masked_local}@{domain}"
