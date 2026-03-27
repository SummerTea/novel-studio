from pathlib import Path
import json
from unittest.mock import patch, MagicMock
from click.testing import CliRunner

from novel_studio.cli.commands.architecture import architecture


def test_architecture_requires_progress(tmp_path: Path):
    """Architecture command requires initialized project."""
    runner = CliRunner()
    result = runner.invoke(architecture, ["--project", str(tmp_path)])

    assert result.exit_code != 0 or "未初始化" in result.output


def test_architecture_generates(tmp_path: Path):
    """Test architecture generation with mocked agent."""
    progress = {"phase_status": {}, "current_phase": "new"}
    (tmp_path / "progress.json").write_text(json.dumps(progress))

    runner = CliRunner()

    mock_content = """# 架构内容

## 核心种子
这是一个测试的核心种子

## 角色动力学
测试角色

## 世界构建
测试世界
"""

    with patch("novel_studio.cli.commands.architecture.OutlineAgent") as mock_agent:
        mock_result = MagicMock()
        mock_result.status = "needs_input"
        mock_result.content = mock_content
        mock_agent.return_value.generate_architecture.return_value = mock_result

        result = runner.invoke(
            architecture,
            [
                "--project",
                str(tmp_path),
                "--topic",
                "测试主题",
                "--genre",
                "都市",
                "--chapters",
                "20",
                "--words",
                "2000",
            ],
        )

    assert result.exit_code == 0, f"Output: {result.output}"

    updated = json.loads((tmp_path / "progress.json").read_text())
    assert updated["topic"] == "测试主题"
    assert updated["genre"] == "都市"
    assert updated["chapter_progress"]["total"] == 20
    assert updated["word_count"] == 2000

    architecture_path = tmp_path / "architecture.txt"
    assert architecture_path.exists()
