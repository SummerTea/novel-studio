import json
from pathlib import Path

from novel_studio.core.project import (
    get_project_status,
    init_project_structure,
    init_state_directory,
    ProjectStatus,
    scan_projects,
)


def test_get_project_status_new_project(tmp_path: Path):
    result = get_project_status(tmp_path)
    assert result == ProjectStatus.NEW


def test_get_project_status_architecture_in_progress(tmp_path: Path):
    progress = {"phase_status": {"architecture": "IN_PROGRESS"}}
    (tmp_path / "progress.json").write_text(json.dumps(progress))
    result = get_project_status(tmp_path)
    assert result == ProjectStatus.ARCHITECTURE_IN_PROGRESS


def test_get_project_status_architecture_completed(tmp_path: Path):
    progress = {"phase_status": {"architecture": "COMPLETED"}}
    (tmp_path / "progress.json").write_text(json.dumps(progress))
    result = get_project_status(tmp_path)
    assert result == ProjectStatus.ARCHITECTURE_COMPLETED


def test_get_project_status_blueprint_completed(tmp_path: Path):
    progress = {"phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"}}
    (tmp_path / "progress.json").write_text(json.dumps(progress))
    result = get_project_status(tmp_path)
    assert result == ProjectStatus.BLUEPRINT_COMPLETED


def test_get_project_status_blueprint_in_progress(tmp_path: Path):
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "IN_PROGRESS"}
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress))
    result = get_project_status(tmp_path)
    assert result == ProjectStatus.BLUEPRINT_IN_PROGRESS


def test_get_project_status_generating(tmp_path: Path):
    progress = {
        "phase_status": {
            "architecture": "COMPLETED",
            "blueprint": "COMPLETED",
            "chapter_generation": "IN_PROGRESS",
        }
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress))
    result = get_project_status(tmp_path)
    assert result == ProjectStatus.GENERATING


def test_scan_projects_empty_base_path(tmp_path: Path):
    result = scan_projects(tmp_path)
    assert result == []


def test_scan_projects_with_projects(tmp_path: Path):
    project1 = tmp_path / "project1"
    project1.mkdir()
    (project1 / "progress.json").write_text(
        json.dumps({"phase_status": {"architecture": "IN_PROGRESS"}})
    )

    project2 = tmp_path / "project2"
    project2.mkdir()

    hidden = tmp_path / ".hidden"
    hidden.mkdir()

    result = scan_projects(tmp_path)

    assert len(result) == 2
    names = [p["name"] for p in result]
    assert "project1" in names
    assert "project2" in names
    assert ".hidden" not in names

    project1_result = next(p for p in result if p["name"] == "project1")
    assert project1_result["status"] == ProjectStatus.ARCHITECTURE_IN_PROGRESS

    project2_result = next(p for p in result if p["name"] == "project2")
    assert project2_result["status"] == ProjectStatus.NEW


def test_scan_projects_nonexistent_path():
    result = scan_projects(Path("/nonexistent/path/12345"))
    assert result == []


def test_init_project_structure(tmp_path: Path):
    project_path = tmp_path / "new_project"
    init_project_structure(project_path)

    assert project_path.exists()
    assert (project_path / "chapters").exists()
    assert (project_path / "chapters").is_dir()


def test_init_project_structure_existing_path(tmp_path: Path):
    project_path = tmp_path / "existing_project"
    project_path.mkdir()
    (project_path / "chapters").mkdir()

    init_project_structure(project_path)

    assert project_path.exists()
    assert (project_path / "chapters").exists()


def test_init_state_directory(tmp_path: Path):
    init_state_directory(tmp_path)

    state_dir = tmp_path / "state"
    assert state_dir.exists()
    assert state_dir.is_dir()
