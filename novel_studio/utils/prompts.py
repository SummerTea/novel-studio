"""Prompt template loading and filling utilities."""

from pathlib import Path
from typing import Any

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


def load_prompt(name: str) -> str:
    """Load a prompt template by name.

    Args:
        name: Prompt name without .md extension (e.g., "architecture")

    Returns:
        Prompt template content as string.

    Raises:
        FileNotFoundError: If prompt file doesn't exist.
    """
    prompt_path = PROMPTS_DIR / f"{name}.md"
    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt '{name}' not found at {prompt_path}")
    return prompt_path.read_text(encoding="utf-8")


def fill_prompt(template: str, variables: dict[str, Any]) -> str:
    """Fill a prompt template with variables.

    Args:
        template: Prompt template with {variable} placeholders.
        variables: Dictionary of variable names and values.

    Returns:
        Filled prompt string. Missing variables are left as-is.
    """
    result = template
    for key, value in variables.items():
        result = result.replace(f"{{{key}}}", str(value))
    return result
