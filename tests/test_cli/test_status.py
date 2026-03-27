import json
from pathlib import Path

from click.testing import CliRunner

from novel_studio.cli.commands.status import status


def test_status_new_project(tmp_path: Path):
    runner = CliRunner()
    result = runner.invoke(status, ["--project", str(tmp_path)])

    assert result.exit_code == 0
    assert "未开始" in result.output


def test_status_completed_project(tmp_path: Path):
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 50, "completed": 10},
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress))

    runner = CliRunner()
    result = runner.invoke(status, ["--project", str(tmp_path)])

    assert result.exit_code == 0
    assert "完成" in result.output
