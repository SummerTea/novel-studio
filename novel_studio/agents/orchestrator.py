"""Chapter Orchestrator for coordinating generation workflow."""

import json
import logging
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from novel_studio.agents.base import AgentResult
from novel_studio.agents.chapter import AuditorAgent, WriterAgent
from novel_studio.core.config import get_settings
from novel_studio.core.project import init_state_directory
from novel_studio.utils.naming import format_chapter_filename, get_chapter_title

logger = logging.getLogger(__name__)


class ErrorType(str, Enum):
    """Error types for chapter generation."""

    TIMEOUT = "timeout"
    NETWORK_ERROR = "network_error"
    GENERATION_FAILED = "generation_failed"
    AUDIT_FAILED = "audit_failed"
    UNKNOWN = "unknown"


class ChapterOrchestrator:
    """Orchestrates chapter generation workflow."""

    def __init__(self):
        self.writer = WriterAgent()
        self.auditor = AuditorAgent()

    def get_start_chapter(self, project_path: Path) -> int:
        """Determine start chapter from progress.

        Args:
            project_path: Path to project directory.

        Returns:
            Next chapter number to generate (1 if no progress).
        """
        progress_path = project_path / "progress.json"
        if not progress_path.exists():
            return 1

        try:
            progress = json.loads(progress_path.read_text(encoding="utf-8"))
            last_chapter = progress.get("chapter_progress", {}).get("last_chapter", 0)
            return last_chapter + 1
        except (json.JSONDecodeError, KeyError):
            return 1

    def get_total_chapters(self, project_path: Path) -> int:
        """Get total chapters from progress.

        Args:
            project_path: Path to project directory.

        Returns:
            Total chapter count (defaults to 50).
        """
        progress_path = project_path / "progress.json"
        if not progress_path.exists():
            return 50

        try:
            progress = json.loads(progress_path.read_text(encoding="utf-8"))
            return progress.get("chapter_progress", {}).get("total", 50)
        except (json.JSONDecodeError, KeyError):
            return 50

    def generate_single_chapter(
        self,
        project_path: Path,
        chapter_num: int,
        target_words: int,
        user_guidance: str = "",
        writer_model: str | None = None,
        auditor_model: str | None = None,
    ) -> AgentResult:
        """Generate a single chapter with retry logic and draft file handling.

        Flow:
        1. Call writer.write() to generate draft file
        2. Call auditor.check_word_count() (programmatic)
        3. Call auditor.check_quality() reads from draft file (LLM)
        4. If audit passes:
           - Write final chapter file
           - Delete draft file
           - Call auditor.update_summary()
           - Call auditor.update_character_state()
           - Save snapshot
           - Return success
        5. If audit fails:
           - Delete draft file
           - Retry up to max_retry times
        6. Return failed if all retries exhausted

        Args:
            project_path: Path to project directory.
            chapter_num: Chapter number to generate.
            target_words: Target word count for chapter.
            user_guidance: Optional user guidance for generation.
            writer_model: Model for writing (writer agent).
            auditor_model: Model for auditing (auditor agent). Defaults to writer_model.

        Returns:
            AgentResult with success or failure status.
        """
        settings = get_settings()
        max_retry = settings.generation.max_retry

        effective_auditor_model = auditor_model or writer_model

        errors: list[str] = []
        last_content = ""

        for attempt in range(max_retry):
            try:
                logger.info(
                    f"Generating chapter {chapter_num}, attempt {attempt + 1}/{max_retry}"
                )

                writer_result = self.writer.write(
                    project_path=project_path,
                    chapter_num=chapter_num,
                    target_words=target_words,
                    user_guidance=user_guidance,
                    model=writer_model,
                )

                if writer_result.status != "success":
                    errors.append(f"Write failed: {writer_result.errors}")
                    self.writer.delete_draft(project_path, chapter_num)
                    continue

                last_content = writer_result.content
                actual_words = len(last_content)

                word_count_result = self.auditor.check_word_count(
                    target_words=target_words,
                    actual_words=actual_words,
                    tolerance=settings.audit.word_count_tolerance,
                )

                if not word_count_result.passed:
                    error_msg = (
                        f"Word count failed: target={target_words}, "
                        f"actual={actual_words}, range=[{word_count_result.min_words}, "
                        f"{word_count_result.max_words}]"
                    )
                    logger.warning(error_msg)
                    errors.append(error_msg)
                    self.writer.delete_draft(project_path, chapter_num)
                    continue

                quality_result = self.auditor.check_quality(
                    project_path=project_path,
                    chapter_num=chapter_num,
                    model=effective_auditor_model,
                )

                if not quality_result.passed:
                    error_msg = f"Quality check failed: {quality_result.core_issues}"
                    logger.warning(error_msg)
                    errors.append(error_msg)
                    self.writer.delete_draft(project_path, chapter_num)
                    continue

                self.write_chapter_file(project_path, chapter_num, last_content)

                self.writer.delete_draft(project_path, chapter_num)

                self.auditor.update_summary(
                    project_path=project_path,
                    chapter_num=chapter_num,
                    chapter_content=last_content,
                    model=effective_auditor_model,
                )

                self.auditor.update_character_state(
                    project_path=project_path,
                    chapter_num=chapter_num,
                    chapter_content=last_content,
                    model=effective_auditor_model,
                )

                self.update_progress(
                    project_path, chapter_num, self.get_total_chapters(project_path)
                )

                self.save_snapshot(project_path, chapter_num)

                logger.info(f"Chapter {chapter_num} generated successfully")

                return AgentResult(
                    status="success",
                    content=last_content,
                    phase="chapter_generation",
                    metadata={
                        "chapter_num": chapter_num,
                        "target_words": target_words,
                        "actual_words": actual_words,
                        "attempts": attempt + 1,
                        "writer_model": writer_model,
                        "auditor_model": effective_auditor_model,
                    },
                )

            except Exception as e:
                error_msg = f"Attempt {attempt + 1} failed: {e}"
                logger.error(error_msg)
                errors.append(error_msg)
                self.writer.delete_draft(project_path, chapter_num)

        self.record_error(
            project_path=project_path,
            chapter_num=chapter_num,
            error_type="generation_failed",
            message=f"All {max_retry} attempts failed. Last errors: {'; '.join(errors[-3:])}",
        )

        return AgentResult(
            status="failed",
            content=last_content,
            errors=errors,
            phase="chapter_generation",
            metadata={
                "chapter_num": chapter_num,
                "attempts": max_retry,
            },
        )

    def write_chapter_file(
        self, project_path: Path, chapter_num: int, content: str
    ) -> Path:
        """Write chapter content to file.

        Args:
            project_path: Path to project directory.
            chapter_num: Chapter number.
            content: Chapter content to write.

        Returns:
            Path to the written file.
        """
        chapters_dir = project_path / "chapters"
        chapters_dir.mkdir(parents=True, exist_ok=True)

        directory_path = project_path / "directory.txt"
        directory_content = (
            directory_path.read_text(encoding="utf-8")
            if directory_path.exists()
            else ""
        )
        title = get_chapter_title(directory_content, chapter_num)
        chapter_path = chapters_dir / format_chapter_filename(chapter_num, title)
        chapter_path.write_text(content, encoding="utf-8")
        logger.info(f"Wrote chapter {chapter_num} to {chapter_path}")

        return chapter_path

    def update_progress(
        self, project_path: Path, chapter_num: int, total_chapters: int
    ) -> None:
        """Update progress.json after chapter generation.

        Args:
            project_path: Path to project directory.
            chapter_num: Completed chapter number.
            total_chapters: Total number of chapters.
        """
        progress_path = project_path / "progress.json"

        if progress_path.exists():
            try:
                progress = json.loads(progress_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                progress = {}
        else:
            progress = {}

        progress.setdefault("chapter_progress", {})
        progress["chapter_progress"]["completed"] = chapter_num
        progress["chapter_progress"]["last_chapter"] = chapter_num
        progress["chapter_progress"]["total"] = total_chapters

        progress_path.write_text(
            json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        logger.info(f"Updated progress: chapter {chapter_num}/{total_chapters}")

    def get_last_successful_snapshot(self, project_path: Path) -> int:
        """Get the chapter number of the last successful snapshot.

        Args:
            project_path: Path to project directory.

        Returns:
            Chapter number of last successful snapshot, 0 if none found.
        """
        progress_path = project_path / "progress.json"
        if progress_path.exists():
            try:
                progress = json.loads(progress_path.read_text(encoding="utf-8"))
                return progress.get("chapter_progress", {}).get(
                    "last_successful_snapshot", 0
                )
            except (json.JSONDecodeError, KeyError):
                pass

        state_dir = project_path / "state"
        if state_dir.exists():
            snapshots = list(state_dir.glob("global_summary_*.txt"))
            if snapshots:
                max_snapshot = max(int(s.stem.split("_")[-1]) for s in snapshots)
                return max_snapshot

        return 0

    def get_unresolved_errors(self, project_path: Path) -> list[dict]:
        """Get list of unresolved errors from progress.

        Args:
            project_path: Path to project directory.

        Returns:
            List of unresolved error records.
        """
        progress_path = project_path / "progress.json"
        if not progress_path.exists():
            return []

        try:
            progress = json.loads(progress_path.read_text(encoding="utf-8"))
            return [
                e for e in progress.get("errors", []) if not e.get("resolved", False)
            ]
        except (json.JSONDecodeError, KeyError):
            return []

    def clear_errors(self, project_path: Path) -> int:
        """Mark all errors as resolved.

        Args:
            project_path: Path to project directory.

        Returns:
            Number of errors cleared.
        """
        progress_path = project_path / "progress.json"
        if not progress_path.exists():
            return 0

        try:
            progress = json.loads(progress_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return 0

        errors = progress.get("errors", [])
        cleared = 0
        for err in errors:
            if not err.get("resolved", False):
                err["resolved"] = True
                cleared += 1

        progress["errors"] = errors
        progress_path.write_text(
            json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        logger.info(f"Cleared {cleared} unresolved errors")
        return cleared

    def record_error(
        self,
        project_path: Path,
        chapter_num: int,
        error_type: str | ErrorType,
        message: str,
        attempt: int = 1,
    ) -> None:
        """Record error to progress.json.

        Args:
            project_path: Path to project directory.
            chapter_num: Chapter number where error occurred.
            error_type: Type of error (use ErrorType enum or string).
            message: Error message.
            attempt: Attempt number when error occurred.
        """
        if isinstance(error_type, ErrorType):
            error_type = error_type.value

        progress_path = project_path / "progress.json"

        if progress_path.exists():
            try:
                progress = json.loads(progress_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                progress = {}
        else:
            progress = {}

        progress.setdefault("errors", [])

        error_record = {
            "chapter": chapter_num,
            "type": error_type,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "resolved": False,
            "attempt": attempt,
        }
        progress["errors"].append(error_record)

        progress_path.write_text(
            json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        logger.warning(
            f"Recorded error for chapter {chapter_num}: {error_type} - {message}"
        )

    def save_snapshot(self, project_path: Path, chapter_num: int) -> None:
        """Save state snapshot after chapter generation.

        Saves global_summary.txt and character_state (json/txt) to state/ directory
        with chapter number suffix. Also updates last_successful_snapshot in progress.

        Args:
            project_path: Path to project directory.
            chapter_num: Chapter number for snapshot naming.
        """
        init_state_directory(project_path)
        state_dir = project_path / "state"

        global_summary_path = project_path / "global_summary.txt"
        if global_summary_path.exists():
            snapshot_summary = state_dir / f"global_summary_{chapter_num:04d}.txt"
            snapshot_summary.write_text(
                global_summary_path.read_text(encoding="utf-8"), encoding="utf-8"
            )
            logger.debug(f"Saved global_summary snapshot: {snapshot_summary}")

        character_state_json = project_path / "character_state.json"
        character_state_txt = project_path / "character_state.txt"

        if character_state_json.exists():
            snapshot_character = state_dir / f"character_state_{chapter_num:04d}.json"
            snapshot_character.write_text(
                character_state_json.read_text(encoding="utf-8"), encoding="utf-8"
            )
            logger.debug(f"Saved character_state snapshot: {snapshot_character}")
        elif character_state_txt.exists():
            snapshot_character = state_dir / f"character_state_{chapter_num:04d}.txt"
            snapshot_character.write_text(
                character_state_txt.read_text(encoding="utf-8"), encoding="utf-8"
            )
            logger.debug(
                f"Saved character_state snapshot (legacy): {snapshot_character}"
            )

        progress_path = project_path / "progress.json"
        if progress_path.exists():
            try:
                progress = json.loads(progress_path.read_text(encoding="utf-8"))
                progress.setdefault("chapter_progress", {})
                progress["chapter_progress"]["last_successful_snapshot"] = chapter_num
                progress_path.write_text(
                    json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            except json.JSONDecodeError:
                pass

    def restore_snapshot(self, project_path: Path, chapter_num: int) -> bool:
        """Restore state snapshot for a specific chapter.

        Restores global_summary.txt and character_state (json/txt) from state/ directory.
        Handles partial snapshots (only one file exists).

        Args:
            project_path: Path to project directory.
            chapter_num: Chapter number of snapshot to restore.

        Returns:
            True if any snapshot was restored, False if none found.
        """
        state_dir = project_path / "state"

        summary_snapshot = state_dir / f"global_summary_{chapter_num:04d}.txt"
        character_snapshot_json = state_dir / f"character_state_{chapter_num:04d}.json"
        character_snapshot_txt = state_dir / f"character_state_{chapter_num:04d}.txt"

        summary_exists = summary_snapshot.exists()
        character_exists = (
            character_snapshot_json.exists() or character_snapshot_txt.exists()
        )

        if not summary_exists and not character_exists:
            logger.info(f"No snapshot found for chapter {chapter_num}")
            return False

        restored_any = False

        if summary_exists:
            global_summary_path = project_path / "global_summary.txt"
            global_summary_path.write_text(
                summary_snapshot.read_text(encoding="utf-8"), encoding="utf-8"
            )
            logger.info(f"Restored global_summary from chapter {chapter_num}")
            restored_any = True

        if character_snapshot_json.exists():
            character_state_path = project_path / "character_state.json"
            character_state_path.write_text(
                character_snapshot_json.read_text(encoding="utf-8"), encoding="utf-8"
            )
            logger.info(f"Restored character_state from chapter {chapter_num}")
            restored_any = True
        elif character_snapshot_txt.exists():
            character_state_path = project_path / "character_state.txt"
            character_state_path.write_text(
                character_snapshot_txt.read_text(encoding="utf-8"), encoding="utf-8"
            )
            logger.info(f"Restored character_state (legacy) from chapter {chapter_num}")
            restored_any = True

        if summary_exists != character_exists:
            logger.warning(
                f"Partial snapshot for chapter {chapter_num}: summary={summary_exists}, character={character_exists}"
            )

        return restored_any
