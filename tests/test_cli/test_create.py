from pathlib import Path
import json
from click.testing import CliRunner

from novel_studio.cli.commands.create import create


def test_create_command(tmp_path: Path):
    runner = CliRunner()
    project_path = tmp_path / "test-novel"

    result = runner.invoke(create, ["test-novel", "--path", str(tmp_path)])

    assert result.exit_code == 0
    assert project_path.exists()
    assert (project_path / "chapters").exists()

    progress = json.loads((project_path / "progress.json").read_text())
    assert progress["current_phase"] == "new"
    assert "topic" not in progress


def test_create_command_invalid_name(tmp_path: Path):
    runner = CliRunner()

    result = runner.invoke(create, ["", "--path", str(tmp_path)])

    assert result.exit_code == 1


def test_create_command_already_exists(tmp_path: Path):
    runner = CliRunner()
    (tmp_path / "existing-novel").mkdir()

    result = runner.invoke(create, ["existing-novel", "--path", str(tmp_path)])

    assert result.exit_code == 1
