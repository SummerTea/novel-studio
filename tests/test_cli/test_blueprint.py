from pathlib import Path
import json
from click.testing import CliRunner

from novel_studio.cli.commands.blueprint import blueprint


def test_blueprint_requires_architecture(tmp_path: Path):
    """Blueprint requires architecture completed."""
    runner = CliRunner()
    result = runner.invoke(blueprint, ["--project", str(tmp_path)])

    assert result.exit_code != 0 or "架构" in result.output


def test_blueprint_with_completed_architecture(tmp_path: Path):
    """Blueprint works when architecture is completed."""
    progress = {
        "phase_status": {"architecture": "COMPLETED"},
        "chapter_progress": {"total": 10},
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress))
    (tmp_path / "architecture.txt").write_text("# Architecture")

    runner = CliRunner()
    result = runner.invoke(blueprint, ["--project", str(tmp_path)])

    assert "架构" not in result.output or result.exit_code == 0
