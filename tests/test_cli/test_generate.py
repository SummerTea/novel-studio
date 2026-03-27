import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from novel_studio.cli.commands.generate import generate
from novel_studio.agents.base import AgentResult


def test_generate_requires_blueprint(tmp_path: Path):
    """Generate requires blueprint completed."""
    runner = CliRunner()
    result = runner.invoke(generate, ["--project", str(tmp_path)])

    assert result.exit_code != 0
    assert "目录" in result.output


def test_generate_with_valid_project(tmp_path: Path):
    """Generate works when blueprint is completed."""
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 5, "completed": 0, "last_chapter": 0},
        "word_count": 3000,
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress), encoding="utf-8")

    (tmp_path / "architecture.txt").write_text("架构内容", encoding="utf-8")
    (tmp_path / "directory.txt").write_text("第1章 开篇\n第2章 发展", encoding="utf-8")

    chapters_dir = tmp_path / "chapters"
    chapters_dir.mkdir(exist_ok=True)

    with patch(
        "novel_studio.cli.commands.generate.ChapterOrchestrator"
    ) as MockOrchestrator:
        mock_orchestrator = MagicMock()
        MockOrchestrator.return_value = mock_orchestrator

        mock_orchestrator.get_start_chapter.return_value = 1
        mock_orchestrator.get_total_chapters.return_value = 2
        mock_orchestrator.get_unresolved_errors.return_value = []

        mock_orchestrator.generate_single_chapter.return_value = AgentResult(
            status="success",
            content="测试章节内容",
            phase="chapter_generation",
            metadata={"chapter_num": 1, "actual_words": 100, "attempts": 1},
        )

        mock_auditor = MagicMock()
        mock_auditor.batch_finalize.return_value = {"report": "风格漂移风险: 无"}
        mock_orchestrator.auditor = mock_auditor

        runner = CliRunner()
        result = runner.invoke(
            generate,
            ["--project", str(tmp_path), "--start", "1", "--end", "1"],
        )

        assert result.exit_code == 0, f"Output: {result.output}"
        assert "章节生成完成" in result.output
        mock_orchestrator.generate_single_chapter.assert_called_once()


def test_generate_stops_on_error(tmp_path: Path):
    """Generate stops on first chapter failure."""
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 5, "completed": 0, "last_chapter": 0},
        "word_count": 3000,
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress), encoding="utf-8")

    (tmp_path / "architecture.txt").write_text("架构内容", encoding="utf-8")
    (tmp_path / "directory.txt").write_text("第1章 开篇\n第2章 发展", encoding="utf-8")

    with patch(
        "novel_studio.cli.commands.generate.ChapterOrchestrator"
    ) as MockOrchestrator:
        mock_orchestrator = MagicMock()
        MockOrchestrator.return_value = mock_orchestrator

        mock_orchestrator.get_start_chapter.return_value = 1
        mock_orchestrator.get_total_chapters.return_value = 2
        mock_orchestrator.get_unresolved_errors.return_value = []

        mock_orchestrator.generate_single_chapter.return_value = AgentResult(
            status="failed",
            content="",
            errors=["Word count too low", "Quality check failed"],
            phase="chapter_generation",
            metadata={"chapter_num": 1, "attempts": 3},
        )

        runner = CliRunner()
        result = runner.invoke(
            generate,
            ["--project", str(tmp_path), "--start", "1", "--end", "2"],
        )

        assert result.exit_code != 0
        assert "失败" in result.output


def test_generate_checks_unresolved_errors(tmp_path: Path):
    """Generate checks for unresolved errors before starting."""
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 5, "completed": 0, "last_chapter": 0},
        "errors": [
            {
                "chapter": 3,
                "type": "generation_failed",
                "message": "API error",
                "resolved": False,
            }
        ],
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress), encoding="utf-8")

    runner = CliRunner()
    result = runner.invoke(generate, ["--project", str(tmp_path)])

    assert result.exit_code != 0
    assert "未解决的错误" in result.output


def test_generate_auto_detects_start_chapter(tmp_path: Path):
    """Generate auto-detects start chapter from progress."""
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 10, "completed": 5, "last_chapter": 5},
        "word_count": 3000,
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress), encoding="utf-8")

    (tmp_path / "architecture.txt").write_text("架构内容", encoding="utf-8")
    (tmp_path / "directory.txt").write_text("第1章 开篇", encoding="utf-8")

    with patch(
        "novel_studio.cli.commands.generate.ChapterOrchestrator"
    ) as MockOrchestrator:
        mock_orchestrator = MagicMock()
        MockOrchestrator.return_value = mock_orchestrator

        mock_orchestrator.get_start_chapter.return_value = 6
        mock_orchestrator.get_total_chapters.return_value = 10
        mock_orchestrator.get_unresolved_errors.return_value = []

        mock_orchestrator.generate_single_chapter.return_value = AgentResult(
            status="success",
            content="测试章节内容",
            phase="chapter_generation",
            metadata={"chapter_num": 6, "actual_words": 100, "attempts": 1},
        )

        runner = CliRunner()
        result = runner.invoke(generate, ["--project", str(tmp_path)])

        assert "6-10" in result.output or "开始生成章节 6" in result.output


def test_generate_invalid_range(tmp_path: Path):
    """Generate fails with invalid chapter range."""
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 5, "completed": 0, "last_chapter": 0},
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress), encoding="utf-8")

    runner = CliRunner()
    result = runner.invoke(
        generate,
        ["--project", str(tmp_path), "--start", "10", "--end", "20"],
    )

    assert result.exit_code != 0
    assert "无效" in result.output or "Invalid" in result.output


def test_generate_with_writer_model_only(tmp_path: Path):
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 2, "completed": 0, "last_chapter": 0},
        "word_count": 3000,
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress), encoding="utf-8")
    (tmp_path / "architecture.txt").write_text("架构", encoding="utf-8")
    (tmp_path / "directory.txt").write_text("第1章", encoding="utf-8")

    with patch(
        "novel_studio.cli.commands.generate.ChapterOrchestrator"
    ) as MockOrchestrator:
        mock_orchestrator = MagicMock()
        MockOrchestrator.return_value = mock_orchestrator
        mock_orchestrator.get_start_chapter.return_value = 1
        mock_orchestrator.get_total_chapters.return_value = 1
        mock_orchestrator.get_unresolved_errors.return_value = []
        mock_orchestrator.generate_single_chapter.return_value = AgentResult(
            status="success",
            content="内容",
            phase="chapter_generation",
            metadata={"chapter_num": 1, "actual_words": 100},
        )
        mock_orchestrator.auditor.batch_finalize.return_value = {"report": ""}

        runner = CliRunner()
        result = runner.invoke(
            generate,
            ["--project", str(tmp_path), "-w", "qwen", "-s", "1", "-e", "1"],
        )

        assert result.exit_code == 0
        call_kwargs = mock_orchestrator.generate_single_chapter.call_args.kwargs
        assert call_kwargs["writer_model"] == "qwen"
        assert call_kwargs["auditor_model"] == "qwen"


def test_generate_with_dual_models(tmp_path: Path):
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 2, "completed": 0, "last_chapter": 0},
        "word_count": 3000,
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress), encoding="utf-8")
    (tmp_path / "architecture.txt").write_text("架构", encoding="utf-8")
    (tmp_path / "directory.txt").write_text("第1章", encoding="utf-8")

    with patch(
        "novel_studio.cli.commands.generate.ChapterOrchestrator"
    ) as MockOrchestrator:
        mock_orchestrator = MagicMock()
        MockOrchestrator.return_value = mock_orchestrator
        mock_orchestrator.get_start_chapter.return_value = 1
        mock_orchestrator.get_total_chapters.return_value = 1
        mock_orchestrator.get_unresolved_errors.return_value = []
        mock_orchestrator.generate_single_chapter.return_value = AgentResult(
            status="success",
            content="内容",
            phase="chapter_generation",
            metadata={"chapter_num": 1, "actual_words": 100},
        )
        mock_orchestrator.auditor.batch_finalize.return_value = {"report": ""}

        runner = CliRunner()
        result = runner.invoke(
            generate,
            [
                "--project",
                str(tmp_path),
                "-w",
                "qwen",
                "-a",
                "glm",
                "-s",
                "1",
                "-e",
                "1",
            ],
        )

        assert result.exit_code == 0
        call_kwargs = mock_orchestrator.generate_single_chapter.call_args.kwargs
        assert call_kwargs["writer_model"] == "qwen"
        assert call_kwargs["auditor_model"] == "glm"


def test_generate_restores_snapshot(tmp_path: Path):
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 10, "completed": 0, "last_chapter": 0},
        "word_count": 3000,
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress), encoding="utf-8")
    (tmp_path / "architecture.txt").write_text("架构", encoding="utf-8")
    (tmp_path / "directory.txt").write_text("第1章", encoding="utf-8")

    state_dir = tmp_path / "state"
    state_dir.mkdir()
    (state_dir / "global_summary_0009.txt").write_text("第9章摘要", encoding="utf-8")
    (state_dir / "character_state_0009.txt").write_text("第9章角色", encoding="utf-8")

    (tmp_path / "global_summary.txt").write_text("旧摘要", encoding="utf-8")
    (tmp_path / "character_state.txt").write_text("旧角色", encoding="utf-8")

    with patch(
        "novel_studio.cli.commands.generate.ChapterOrchestrator"
    ) as MockOrchestrator:
        mock_orchestrator = MagicMock()
        MockOrchestrator.return_value = mock_orchestrator
        mock_orchestrator.get_start_chapter.return_value = 10
        mock_orchestrator.get_total_chapters.return_value = 10
        mock_orchestrator.get_unresolved_errors.return_value = []
        mock_orchestrator.generate_single_chapter.return_value = AgentResult(
            status="success",
            content="内容",
            phase="chapter_generation",
            metadata={"chapter_num": 10, "actual_words": 100},
        )
        mock_orchestrator.auditor.batch_finalize.return_value = {"report": ""}
        mock_orchestrator.restore_snapshot.return_value = True

        runner = CliRunner()
        result = runner.invoke(
            generate,
            ["--project", str(tmp_path), "-s", "10", "-e", "10"],
        )

        assert result.exit_code == 0
        mock_orchestrator.restore_snapshot.assert_called_once_with(tmp_path, 9)
        assert "快照" in result.output or "恢复" in result.output


def test_generate_no_restore_flag(tmp_path: Path):
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 10, "completed": 0, "last_chapter": 0},
        "word_count": 3000,
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress), encoding="utf-8")
    (tmp_path / "architecture.txt").write_text("架构", encoding="utf-8")
    (tmp_path / "directory.txt").write_text("第1章", encoding="utf-8")

    state_dir = tmp_path / "state"
    state_dir.mkdir()
    (state_dir / "global_summary_0009.txt").write_text("第9章摘要", encoding="utf-8")

    with patch(
        "novel_studio.cli.commands.generate.ChapterOrchestrator"
    ) as MockOrchestrator:
        mock_orchestrator = MagicMock()
        MockOrchestrator.return_value = mock_orchestrator
        mock_orchestrator.get_start_chapter.return_value = 10
        mock_orchestrator.get_total_chapters.return_value = 10
        mock_orchestrator.get_unresolved_errors.return_value = []
        mock_orchestrator.generate_single_chapter.return_value = AgentResult(
            status="success",
            content="内容",
            phase="chapter_generation",
            metadata={"chapter_num": 10, "actual_words": 100},
        )
        mock_orchestrator.auditor.batch_finalize.return_value = {"report": ""}

        runner = CliRunner()
        result = runner.invoke(
            generate,
            ["--project", str(tmp_path), "-s", "10", "-e", "10", "--no-restore"],
        )

        assert result.exit_code == 0
        mock_orchestrator.restore_snapshot.assert_not_called()


def test_generate_no_restore_for_first_chapter(tmp_path: Path):
    progress = {
        "phase_status": {"architecture": "COMPLETED", "blueprint": "COMPLETED"},
        "chapter_progress": {"total": 10, "completed": 0, "last_chapter": 0},
        "word_count": 3000,
    }
    (tmp_path / "progress.json").write_text(json.dumps(progress), encoding="utf-8")
    (tmp_path / "architecture.txt").write_text("架构", encoding="utf-8")
    (tmp_path / "directory.txt").write_text("第1章", encoding="utf-8")

    with patch(
        "novel_studio.cli.commands.generate.ChapterOrchestrator"
    ) as MockOrchestrator:
        mock_orchestrator = MagicMock()
        MockOrchestrator.return_value = mock_orchestrator
        mock_orchestrator.get_start_chapter.return_value = 1
        mock_orchestrator.get_total_chapters.return_value = 10
        mock_orchestrator.get_unresolved_errors.return_value = []
        mock_orchestrator.generate_single_chapter.return_value = AgentResult(
            status="success",
            content="内容",
            phase="chapter_generation",
            metadata={"chapter_num": 1, "actual_words": 100},
        )
        mock_orchestrator.auditor.batch_finalize.return_value = {"report": ""}

        runner = CliRunner()
        result = runner.invoke(
            generate,
            ["--project", str(tmp_path), "-s", "1", "-e", "1"],
        )

        assert result.exit_code == 0
        mock_orchestrator.restore_snapshot.assert_not_called()
