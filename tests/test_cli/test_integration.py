"""Integration tests for CLI workflow."""

import json
from pathlib import Path

from click.testing import CliRunner

from novel_studio.cli.main import main


def test_full_workflow_create_to_status(tmp_path: Path):
    """Test complete workflow: create -> status."""
    runner = CliRunner()

    result = runner.invoke(main, ["create", "test-novel", "--path", str(tmp_path)])
    assert result.exit_code == 0

    project_path = tmp_path / "test-novel"
    assert project_path.exists()
    assert (project_path / "progress.json").exists()

    result = runner.invoke(main, ["status", "--project", str(project_path)])
    assert result.exit_code == 0
    assert "未开始" in result.output


def test_workflow_architecture_guard(tmp_path: Path):
    """Test that blueprint requires architecture completion."""
    runner = CliRunner()

    runner.invoke(main, ["create", "test-novel", "--path", str(tmp_path)])
    project_path = tmp_path / "test-novel"

    result = runner.invoke(main, ["blueprint", "--project", str(project_path)])
    assert result.exit_code != 0 or "架构" in result.output


def test_workflow_generate_guard(tmp_path: Path):
    """Test that generate requires blueprint completion."""
    runner = CliRunner()

    runner.invoke(main, ["create", "test-novel", "--path", str(tmp_path)])
    project_path = tmp_path / "test-novel"

    progress = json.loads((project_path / "progress.json").read_text())
    progress["phase_status"] = {"architecture": "COMPLETED"}
    (project_path / "progress.json").write_text(json.dumps(progress))

    result = runner.invoke(main, ["generate", "--project", str(project_path)])
    assert result.exit_code != 0 or "目录" in result.output
