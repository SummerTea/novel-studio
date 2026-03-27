"""Base Agent interface and result types."""

from abc import ABC, abstractmethod
from typing import Any, Literal

from pydantic import BaseModel, Field


class AgentResult(BaseModel):
    status: Literal["success", "failed", "needs_input"]
    content: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    phase: (
        Literal["architecture", "blueprint", "chapter_generation", "finalize"] | None
    ) = None
    waiting_for: Literal["user_review", "user_input"] | None = None


class BaseAgent(ABC):
    @abstractmethod
    def execute(self, *args, **kwargs) -> AgentResult:
        pass
