import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from novel_studio.agents.base import AgentResult
from novel_studio.agents.orchestrator import ChapterOrchestrator


def test_orchestrator_initializes_agents():
    orchestrator = ChapterOrchestrator()
    assert orchestrator.writer is not None
    assert orchestrator.auditor is not None


def test_orchestrator_get_start_chapter_from_progress(tmp_path: Path):
    progress_path = tmp_path / "progress.json"
    progress_path.write_text(
        json.dumps(
            {
                "chapter_progress": {
                    "total": 50,
                    "completed": 10,
                    "last_chapter": 10,
                }
            }
        ),
        encoding="utf-8",
    )

    orchestrator = ChapterOrchestrator()
    start = orchestrator.get_start_chapter(tmp_path)
    assert start == 11


def test_orchestrator_get_start_chapter_no_progress(tmp_path: Path):
    orchestrator = ChapterOrchestrator()
    start = orchestrator.get_start_chapter(tmp_path)
    assert start == 1


def test_orchestrator_get_total_chapters(tmp_path: Path):
    progress_path = tmp_path / "progress.json"
    progress_path.write_text(
        json.dumps(
            {
                "chapter_progress": {
                    "total": 50,
                }
            }
        ),
        encoding="utf-8",
    )

    orchestrator = ChapterOrchestrator()
    total = orchestrator.get_total_chapters(tmp_path)
    assert total == 50


def test_orchestrator_get_total_chapters_default(tmp_path: Path):
    orchestrator = ChapterOrchestrator()
    total = orchestrator.get_total_chapters(tmp_path)
    assert total == 50


def test_write_chapter_file(tmp_path: Path):
    chapters_dir = tmp_path / "chapters"
    chapters_dir.mkdir()

    directory_path = tmp_path / "directory.txt"
    directory_path.write_text("## 第5章 - 测试章节\n", encoding="utf-8")

    orchestrator = ChapterOrchestrator()
    result_path = orchestrator.write_chapter_file(tmp_path, 5, "这是第5章的内容")

    assert result_path.exists()
    assert result_path.name == "0005_测试章节.txt"
    assert "这是第5章的内容" in result_path.read_text(encoding="utf-8")


def test_update_progress(tmp_path: Path):
    progress_path = tmp_path / "progress.json"
    progress_path.write_text(
        json.dumps(
            {
                "chapter_progress": {
                    "total": 50,
                    "completed": 5,
                    "last_chapter": 5,
                }
            }
        ),
        encoding="utf-8",
    )

    orchestrator = ChapterOrchestrator()
    orchestrator.update_progress(tmp_path, 6, 50)

    progress = json.loads(progress_path.read_text(encoding="utf-8"))
    assert progress["chapter_progress"]["completed"] == 6
    assert progress["chapter_progress"]["last_chapter"] == 6


def test_record_error(tmp_path: Path):
    progress_path = tmp_path / "progress.json"
    progress_path.write_text(
        json.dumps(
            {
                "chapter_progress": {
                    "total": 50,
                    "completed": 5,
                },
                "errors": [],
            }
        ),
        encoding="utf-8",
    )

    orchestrator = ChapterOrchestrator()
    orchestrator.record_error(tmp_path, 6, "generation_failed", "LLM timeout")

    progress = json.loads(progress_path.read_text(encoding="utf-8"))
    assert len(progress["errors"]) == 1
    assert progress["errors"][0]["chapter"] == 6
    assert progress["errors"][0]["type"] == "generation_failed"
    assert progress["errors"][0]["message"] == "LLM timeout"
    assert progress["errors"][0]["resolved"] is False


def test_generate_single_chapter_success(tmp_path: Path):
    progress_path = tmp_path / "progress.json"
    progress_path.write_text(
        json.dumps(
            {
                "chapter_progress": {"total": 50, "completed": 0},
                "errors": [],
            }
        ),
        encoding="utf-8",
    )
    chapters_dir = tmp_path / "chapters"
    chapters_dir.mkdir()

    orchestrator = ChapterOrchestrator()

    with (
        patch.object(orchestrator.writer, "write") as mock_write,
        patch.object(orchestrator.auditor, "check_word_count") as mock_word_count,
        patch.object(orchestrator.auditor, "check_quality") as mock_quality,
        patch.object(orchestrator.auditor, "update_summary") as mock_summary,
        patch.object(orchestrator.auditor, "update_character_state") as mock_char_state,
    ):
        mock_write.return_value = AgentResult(
            status="success",
            content="测试章节内容" * 500,
            metadata={"chapter_num": 1, "actual_words": 2500},
        )
        mock_word_count.return_value = MagicMock(passed=True)
        mock_quality.return_value = MagicMock(passed=True)

        result = orchestrator.generate_single_chapter(tmp_path, 1, 3000)

        assert result.status == "success"
        mock_write.assert_called_once()
        mock_word_count.assert_called_once()
        mock_quality.assert_called_once()
        mock_summary.assert_called_once()
        mock_char_state.assert_called_once()


def test_generate_single_chapter_retry_on_word_count_fail(tmp_path: Path):
    progress_path = tmp_path / "progress.json"
    progress_path.write_text(
        json.dumps(
            {
                "chapter_progress": {"total": 50, "completed": 0},
                "errors": [],
            }
        ),
        encoding="utf-8",
    )
    chapters_dir = tmp_path / "chapters"
    chapters_dir.mkdir()

    orchestrator = ChapterOrchestrator()

    with (
        patch.object(orchestrator.writer, "write") as mock_write,
        patch.object(orchestrator.auditor, "check_word_count") as mock_word_count,
    ):
        mock_write.return_value = AgentResult(
            status="success",
            content="短内容",
            metadata={"chapter_num": 1, "actual_words": 100},
        )
        mock_word_count.return_value = MagicMock(passed=False)

        result = orchestrator.generate_single_chapter(tmp_path, 1, 3000)

        assert result.status == "failed"
        assert mock_write.call_count == 3
        assert (
            "word_count" in result.errors[0].lower()
            or "retry" in result.errors[0].lower()
        )


def test_generate_single_chapter_retry_on_quality_fail(tmp_path: Path):
    progress_path = tmp_path / "progress.json"
    progress_path.write_text(
        json.dumps(
            {
                "chapter_progress": {"total": 50, "completed": 0},
                "errors": [],
            }
        ),
        encoding="utf-8",
    )
    chapters_dir = tmp_path / "chapters"
    chapters_dir.mkdir()

    orchestrator = ChapterOrchestrator()

    with (
        patch.object(orchestrator.writer, "write") as mock_write,
        patch.object(orchestrator.auditor, "check_word_count") as mock_word_count,
        patch.object(orchestrator.auditor, "check_quality") as mock_quality,
    ):
        mock_write.return_value = AgentResult(
            status="success",
            content="测试章节内容" * 500,
            metadata={"chapter_num": 1, "actual_words": 2500},
        )
        mock_word_count.return_value = MagicMock(passed=True)
        mock_quality.return_value = MagicMock(passed=False, core_issues=["plot_hole"])

        result = orchestrator.generate_single_chapter(tmp_path, 1, 3000)

        assert result.status == "failed"
        assert mock_write.call_count == 3


def test_save_snapshot(tmp_path: Path):
    state_dir = tmp_path / "state"
    state_dir.mkdir()

    global_summary = tmp_path / "global_summary.txt"
    global_summary.write_text("摘要内容", encoding="utf-8")

    character_state = tmp_path / "character_state.txt"
    character_state.write_text("角色状态", encoding="utf-8")

    orchestrator = ChapterOrchestrator()
    orchestrator.save_snapshot(tmp_path, 5)

    snapshot_summary = state_dir / "global_summary_0005.txt"
    snapshot_character = state_dir / "character_state_0005.txt"

    assert snapshot_summary.exists()
    assert snapshot_character.exists()
    assert snapshot_summary.read_text(encoding="utf-8") == "摘要内容"
    assert snapshot_character.read_text(encoding="utf-8") == "角色状态"


def test_save_snapshot_creates_state_dir(tmp_path: Path):
    global_summary = tmp_path / "global_summary.txt"
    global_summary.write_text("摘要", encoding="utf-8")

    character_state = tmp_path / "character_state.txt"
    character_state.write_text("状态", encoding="utf-8")

    orchestrator = ChapterOrchestrator()
    orchestrator.save_snapshot(tmp_path, 1)

    assert (tmp_path / "state").exists()
    assert (tmp_path / "state" / "global_summary_0001.txt").exists()


def test_restore_snapshot(tmp_path: Path):
    state_dir = tmp_path / "state"
    state_dir.mkdir()

    snapshot_summary = state_dir / "global_summary_0005.txt"
    snapshot_summary.write_text("第5章摘要", encoding="utf-8")

    snapshot_character = state_dir / "character_state_0005.txt"
    snapshot_character.write_text("第5章角色状态", encoding="utf-8")

    global_summary = tmp_path / "global_summary.txt"
    global_summary.write_text("旧摘要", encoding="utf-8")

    character_state = tmp_path / "character_state.txt"
    character_state.write_text("旧状态", encoding="utf-8")

    orchestrator = ChapterOrchestrator()
    result = orchestrator.restore_snapshot(tmp_path, 5)

    assert result is True
    assert global_summary.read_text(encoding="utf-8") == "第5章摘要"
    assert character_state.read_text(encoding="utf-8") == "第5章角色状态"


def test_restore_snapshot_not_found(tmp_path: Path):
    orchestrator = ChapterOrchestrator()
    result = orchestrator.restore_snapshot(tmp_path, 10)

    assert result is False


def test_restore_snapshot_partial(tmp_path: Path):
    state_dir = tmp_path / "state"
    state_dir.mkdir()

    snapshot_summary = state_dir / "global_summary_0003.txt"
    snapshot_summary.write_text("第3章摘要", encoding="utf-8")

    global_summary = tmp_path / "global_summary.txt"
    global_summary.write_text("旧摘要", encoding="utf-8")

    character_state = tmp_path / "character_state.txt"
    character_state.write_text("旧状态", encoding="utf-8")

    orchestrator = ChapterOrchestrator()
    result = orchestrator.restore_snapshot(tmp_path, 3)

    assert result is True
    assert global_summary.read_text(encoding="utf-8") == "第3章摘要"
    assert character_state.read_text(encoding="utf-8") == "旧状态"


def test_generate_single_chapter_with_dual_models(tmp_path: Path):
    progress_path = tmp_path / "progress.json"
    progress_path.write_text(
        json.dumps(
            {
                "chapter_progress": {"total": 50, "completed": 0},
                "errors": [],
            }
        ),
        encoding="utf-8",
    )
    chapters_dir = tmp_path / "chapters"
    chapters_dir.mkdir()

    orchestrator = ChapterOrchestrator()

    with (
        patch.object(orchestrator.writer, "write") as mock_write,
        patch.object(orchestrator.auditor, "check_word_count") as mock_word_count,
        patch.object(orchestrator.auditor, "check_quality") as mock_quality,
        patch.object(orchestrator.auditor, "update_summary") as mock_summary,
        patch.object(orchestrator.auditor, "update_character_state"),
        patch.object(orchestrator, "save_snapshot") as mock_save_snapshot,
    ):
        mock_write.return_value = AgentResult(
            status="success",
            content="测试章节内容" * 500,
            metadata={"chapter_num": 1, "actual_words": 2500},
        )
        mock_word_count.return_value = MagicMock(passed=True)
        mock_quality.return_value = MagicMock(passed=True)

        result = orchestrator.generate_single_chapter(
            tmp_path, 1, 3000, writer_model="qwen", auditor_model="glm"
        )

        assert result.status == "success"

        mock_write.assert_called_once()
        call_kwargs = mock_write.call_args.kwargs
        assert call_kwargs.get("model") == "qwen"

        mock_quality.assert_called_once()
        quality_kwargs = mock_quality.call_args.kwargs
        assert quality_kwargs.get("model") == "glm"

        mock_summary.assert_called_once()
        summary_kwargs = mock_summary.call_args.kwargs
        assert summary_kwargs.get("model") == "glm"

        mock_save_snapshot.assert_called_once_with(tmp_path, 1)

        assert result.metadata.get("writer_model") == "qwen"
        assert result.metadata.get("auditor_model") == "glm"
