import json
import logging
from enum import Enum
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class ProjectStatus(str, Enum):
    NEW = "new"
    ARCHITECTURE_IN_PROGRESS = "architecture_in_progress"
    ARCHITECTURE_COMPLETED = "architecture_completed"
    BLUEPRINT_IN_PROGRESS = "blueprint_in_progress"
    BLUEPRINT_COMPLETED = "blueprint_completed"
    GENERATING = "generating"


def get_project_status(project_path: Path) -> ProjectStatus:
    """Determine the current status of a novel project.

    Args:
        project_path: Path to the project directory.

    Returns:
        ProjectStatus enum indicating current project phase.
    """
    if not project_path.exists():
        return ProjectStatus.NEW

    progress_path = project_path / "progress.json"
    if not progress_path.exists():
        return ProjectStatus.NEW

    try:
        progress = json.loads(progress_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, IOError) as e:
        logger.warning(f"Failed to read progress.json: {e}")
        return ProjectStatus.NEW

    phase_status = progress.get("phase_status", {})

    if phase_status.get("chapter_generation") == "IN_PROGRESS":
        return ProjectStatus.GENERATING
    if phase_status.get("blueprint") == "COMPLETED":
        return ProjectStatus.BLUEPRINT_COMPLETED
    if phase_status.get("blueprint") == "IN_PROGRESS":
        return ProjectStatus.BLUEPRINT_IN_PROGRESS
    if phase_status.get("architecture") == "COMPLETED":
        return ProjectStatus.ARCHITECTURE_COMPLETED
    if phase_status.get("architecture") == "IN_PROGRESS":
        return ProjectStatus.ARCHITECTURE_IN_PROGRESS

    return ProjectStatus.NEW


def scan_projects(base_path: Path) -> list[dict[str, Any]]:
    """Scan base directory for all novel projects.

    Args:
        base_path: Root directory containing project subdirectories.

    Returns:
        List of project metadata dicts with name, path, and status.
    """
    projects: list[dict[str, Any]] = []

    if not base_path.exists():
        logger.warning(f"Base path does not exist: {base_path}")
        return projects

    for item in base_path.iterdir():
        if item.is_dir() and not item.name.startswith("."):
            status = get_project_status(item)
            projects.append(
                {
                    "name": item.name,
                    "path": item,
                    "status": status,
                }
            )

    return sorted(projects, key=lambda p: p["name"])


def init_project_structure(project_path: Path) -> None:
    """Initialize directory structure for a new novel project.

    Args:
        project_path: Path where project directory will be created.
    """
    logger.info(f"Initializing project structure at: {project_path}")
    chapters_dir = project_path / "chapters"
    chapters_dir.mkdir(parents=True, exist_ok=True)
    logger.debug(f"Created chapters directory: {chapters_dir}")


def init_state_directory(project_path: Path) -> None:
    """Initialize state directory for snapshots.

    Args:
        project_path: Path to the project directory.
    """
    state_dir = project_path / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    logger.debug(f"Created state directory: {state_dir}")
