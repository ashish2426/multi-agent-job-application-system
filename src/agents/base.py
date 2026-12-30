"""Shared LLM invocation helpers built on LangChain and OpenAI."""

from __future__ import annotations

import logging
from typing import TypeVar

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from src.config.settings import Settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def create_chat_model(settings: Settings) -> ChatOpenAI:
    """Create a configured ChatOpenAI instance."""
    api_key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else None
    return ChatOpenAI(
        model=settings.openai_model,
        temperature=settings.openai_temperature,
        api_key=api_key,
        timeout=settings.request_timeout_seconds,
        max_retries=2,
    )


def invoke_structured_llm(
    settings: Settings,
    system_prompt: str,
    user_prompt: str,
    schema_cls: type[T],
) -> tuple[T | None, str | None]:
    """Invoke OpenAI with structured Pydantic output, returning (result, warning)."""
    if settings.is_llm_mock_mode:
        return None, None

    try:
        llm = create_chat_model(settings)
        structured_llm = llm.with_structured_output(schema_cls)
        result = structured_llm.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )
        if isinstance(result, schema_cls):
            return result, None
        return schema_cls.model_validate(result), None
    except Exception as exc:
        logger.warning("Structured LLM call failed for %s: %s", schema_cls.__name__, exc)
        return None, f"Live LLM call failed ({exc}); used deterministic fallback."
