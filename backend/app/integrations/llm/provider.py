"""Typed understanding boundary; models cannot return authoritative identities."""

from contextvars import ContextVar
from typing import Protocol

from app.schemas.agent import IntentExtractionResult

reference_context: ContextVar[dict[str, str] | None] = ContextVar(
    "interpretation_reference", default=None
)


class LanguageError(Exception):
    def __init__(self, code: str = "language_provider_unavailable") -> None:
        self.code = code
        super().__init__(code)


class LLMProvider(Protocol):
    async def interpret(self, text: str, active_intent: str | None) -> IntentExtractionResult: ...
    async def close(self) -> None: ...
