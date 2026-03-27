"""Custom exceptions for novel studio agents."""


class NovelStudioError(Exception):
    """Base exception for novel studio."""

    pass


class ArchitectureGenerationError(NovelStudioError):
    """Raised when architecture generation fails."""

    pass


class BlueprintGenerationError(NovelStudioError):
    """Raised when blueprint generation fails."""

    pass
