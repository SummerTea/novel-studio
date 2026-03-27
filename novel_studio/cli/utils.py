import os
import subprocess
import tempfile
from pathlib import Path

from rich.console import Console
from rich.progress import (
    Progress,
    SpinnerColumn,
    TextColumn,
    BarColumn,
    TimeRemainingColumn,
)

console = Console()


def get_editor() -> str:
    """Get the editor to use for interactive editing."""
    return os.environ.get("EDITOR") or os.environ.get("VISUAL") or "vim"


def open_editor(content: str, suffix: str = ".md") -> str:
    """Open content in editor and return edited content."""
    editor = get_editor()
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=suffix, delete=False, encoding="utf-8"
    ) as f:
        f.write(content)
        temp_path = f.name

    try:
        subprocess.run([editor, temp_path], check=True)
        with open(temp_path, "r", encoding="utf-8") as f:
            return f.read()
    finally:
        os.unlink(temp_path)


def create_progress_bar(verbose: bool = False):
    """Create a progress bar for CLI output."""
    if verbose:
        return Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeRemainingColumn(),
            console=console,
        )
    return Progress(
        TextColumn("[progress.description]{task.description}"),
        console=console,
    )


def print_success(message: str) -> None:
    """Print a success message."""
    console.print(f"[green]✓[/green] {message}")


def print_error(message: str) -> None:
    """Print an error message."""
    console.print(f"[red]✗[/red] {message}")


def print_info(message: str) -> None:
    """Print an info message."""
    console.print(f"[blue]ℹ[/blue] {message}")


def validate_output_file(
    file_path: Path, required_sections: list[str] | None = None
) -> tuple[bool, str]:
    """Validate output file exists and has required content.

    Args:
        file_path: Path to the output file.
        required_sections: Optional list of required section keywords.

    Returns:
        Tuple of (is_valid, error_message).
        If valid, error_message is empty string.
    """
    if not file_path.exists():
        return False, f"文件不存在: {file_path}"

    try:
        content = file_path.read_text(encoding="utf-8").strip()
    except Exception as e:
        return False, f"读取文件失败: {e}"

    if not content:
        return False, f"文件为空: {file_path}"

    if required_sections:
        missing = []
        for section in required_sections:
            if section not in content:
                missing.append(section)
        if missing:
            return False, f"内容缺少必要章节: {', '.join(missing)}"

    return True, ""
