"""Chapter Agent for automated chapter generation loop."""

import json
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from deepagents.backends import FilesystemBackend
from deepagents.graph import FilesystemMiddleware, create_agent
from langchain_core.messages import BaseMessage
from pydantic import BaseModel, Field

from novel_studio.agents.base import AgentResult, BaseAgent
from novel_studio.core.config import create_llm, get_settings
from novel_studio.models.character import CharacterState
from novel_studio.utils.naming import (
    find_chapter_file,
    format_draft_filename,
    get_chapter_title,
)

logger = logging.getLogger(__name__)


class CharacterStateParseError(Exception):
    """Raised when character state JSON parsing fails."""

    pass


def clean_json_output(raw: str) -> str:
    """Clean LLM output for JSON parsing."""
    cleaned = raw.strip()

    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines)

    return cleaned.strip()


def extract_json_object(s: str) -> str:
    """Extract first JSON object from string."""
    start = s.find("{")
    if start == -1:
        return s

    depth = 0
    for i, c in enumerate(s[start:], start):
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return s[start : i + 1]

    return s


def try_fix_json(content: str, error: str) -> dict | None:
    """Try to fix common JSON issues."""
    fixes = [
        lambda s: re.sub(r",\s*([}\]])", r"\1", s),
        lambda s: s.replace("'", '"'),
        lambda s: extract_json_object(s),
    ]

    for fix_fn in fixes:
        try:
            fixed = fix_fn(content)
            return json.loads(fixed)
        except (json.JSONDecodeError, TypeError):
            continue

    return None


def parse_character_json(raw: str) -> dict[str, dict]:
    """Parse LLM output to character state dict."""
    cleaned = clean_json_output(raw)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as e:
        fixed = try_fix_json(cleaned, str(e))
        if fixed:
            data = fixed
        else:
            raise CharacterStateParseError(f"JSON解析失败: {e}") from e

    if not isinstance(data, dict):
        raise CharacterStateParseError("输出必须是对象")

    for name, state in data.items():
        try:
            CharacterState(**state)
        except Exception as e:
            raise CharacterStateParseError(f"角色 {name} 状态无效: {e}") from e

    return data


def _create_chapter_agent(
    workdir: Path, role_description: str, model: str | None = None
) -> Any:
    """Create a chapter generation agent with file tools.

    Args:
        workdir: Working directory for file output (chapters/).
        role_description: Role description for the agent.
        model: Optional model name to use.

    Returns:
        Configured agent instance.
    """
    llm = create_llm(model)
    backend = FilesystemBackend(root_dir=workdir, virtual_mode=True)
    return create_agent(
        model=llm,
        system_prompt=f"{role_description}\n\n你可以使用 write_file 工具将长内容分块写入文件，使用 read_file 工具读取已写入的内容。",
        middleware=[FilesystemMiddleware(backend=backend)],
    )


def _extract_agent_content(result: dict[str, Any]) -> str:
    """Extract content from agent result messages."""
    messages = result.get("messages", [])
    for msg in reversed(messages):
        if isinstance(msg, BaseMessage):
            content = getattr(msg, "content", "")
            if content:
                return content
        elif isinstance(msg, dict):
            content = msg.get("content", "")
            if content:
                return content
    return ""


@dataclass
class WordCountResult:
    passed: bool
    target_words: int
    actual_words: int
    tolerance: float
    min_words: int
    max_words: int


class AuditResult(BaseModel):
    passed: bool
    word_count: WordCountResult | None = None
    core_issues: list[str] = Field(default_factory=list)
    quality_scores: dict[str, int] = Field(default_factory=dict)
    summary: str = ""


class ChapterGenerationError(Exception):
    """Raised when chapter generation fails."""

    pass


def _extract_content(result: dict[str, Any]) -> str:
    """Extract content from agent result."""
    messages = result.get("messages", [])
    for msg in reversed(messages):
        if isinstance(msg, BaseMessage):
            content = getattr(msg, "content", "")
            if content:
                return content
        elif isinstance(msg, dict):
            content = msg.get("content", "")
            if content:
                return content
    return ""


def _parse_chapter_metadata(directory_content: str, chapter_num: int) -> str:
    """Parse metadata for specific chapter from directory.

    Args:
        directory_content: Content of directory.txt.
        chapter_num: Chapter number to find.

    Returns:
        Chapter metadata string, or empty string if not found.
    """
    pattern = rf"第{chapter_num}章[^\n]*"
    match = re.search(pattern, directory_content)
    if match:
        return match.group(0)

    pattern = rf"第{chapter_num}章"
    if pattern in directory_content:
        lines = directory_content.split("\n")
        for i, line in enumerate(lines):
            if f"第{chapter_num}章" in line:
                metadata_lines = [line]
                for j in range(i + 1, min(i + 5, len(lines))):
                    if re.search(r"第\d+章", lines[j]):
                        break
                    metadata_lines.append(lines[j])
                return "\n".join(metadata_lines)
    return ""


def _read_previous_chapters(
    chapters_dir: Path, chapter_num: int, full_chapters: int
) -> str:
    """Read previous N chapters for context.

    Args:
        chapters_dir: Directory containing chapter files.
        chapter_num: Current chapter number.
        full_chapters: Number of previous chapters to read.

    Returns:
        Combined content of previous chapters.
    """
    if not chapters_dir.exists():
        return ""

    contents = []
    start = max(1, chapter_num - full_chapters)

    for i in range(start, chapter_num):
        chapter_path = find_chapter_file(chapters_dir, i)
        if chapter_path is not None:
            content = chapter_path.read_text(encoding="utf-8")
            contents.append(f"--- 第{i}章 ---\n{content}\n")

    return "\n".join(contents)


class WriterAgent(BaseAgent):
    """Agent for generating chapter content."""

    def execute(self, start_chapter: int, total_chapters: int) -> AgentResult:
        raise NotImplementedError("WriterAgent.execute not implemented")

    def build_context(
        self,
        project_path: Path,
        chapter_num: int,
        target_words: int,
        user_guidance: str = "",
        output_filename: str = "",
    ) -> dict[str, Any]:
        """Build context for chapter generation.

        Args:
            project_path: Path to the project directory.
            chapter_num: Chapter number to generate.
            target_words: Target word count for the chapter.
            user_guidance: Optional user guidance for generation.
            output_filename: Output filename for the draft file.

        Returns:
            Dictionary with all context needed for chapter generation.
        """
        settings = get_settings()
        full_chapters = settings.generation.context_window.full_chapters

        architecture_path = project_path / "architecture.txt"
        architecture_content = ""
        if architecture_path.exists():
            architecture_content = architecture_path.read_text(encoding="utf-8")

        directory_path = project_path / "directory.txt"
        directory_content = ""
        if directory_path.exists():
            directory_content = directory_path.read_text(encoding="utf-8")

        global_summary_path = project_path / "global_summary.txt"
        global_summary = ""
        if global_summary_path.exists():
            global_summary = global_summary_path.read_text(encoding="utf-8")

        character_state_json = project_path / "character_state.json"
        character_state_txt = project_path / "character_state.txt"
        character_state = ""
        if character_state_json.exists():
            character_state = character_state_json.read_text(encoding="utf-8")
        elif character_state_txt.exists():
            character_state = character_state_txt.read_text(encoding="utf-8")

        chapter_metadata = _parse_chapter_metadata(directory_content, chapter_num)

        chapters_dir = project_path / "chapters"
        previous_chapters = _read_previous_chapters(
            chapters_dir, chapter_num, full_chapters
        )

        return {
            "architecture_content": architecture_content,
            "directory_content": directory_content,
            "chapter_metadata": chapter_metadata,
            "global_summary": global_summary,
            "character_state": character_state,
            "previous_chapters": previous_chapters,
            "chapter_num": chapter_num,
            "target_words": target_words,
            "user_guidance": user_guidance or "无",
            "output_filename": output_filename,
        }

    def write(
        self,
        project_path: Path,
        chapter_num: int,
        target_words: int,
        user_guidance: str = "",
        model: str | None = None,
    ) -> AgentResult:
        """Generate chapter content using deepagents with file tools.

        Writes to draft file: chapters/chapter_{num:04d}_draft.txt

        Args:
            project_path: Path to the project directory.
            chapter_num: Chapter number to generate.
            target_words: Target word count for the chapter.
            user_guidance: Optional user guidance for generation.
            model: Optional model name to use.

        Returns:
            AgentResult with draft file path and content.

        Raises:
            ChapterGenerationError: If draft file is not created.
        """
        from novel_studio.utils.prompts import fill_prompt, load_prompt

        logger.info(f"Generating chapter {chapter_num} for project: {project_path}")

        chapters_dir = project_path / "chapters"
        chapters_dir.mkdir(parents=True, exist_ok=True)

        directory_path = project_path / "directory.txt"
        directory_content = (
            directory_path.read_text(encoding="utf-8")
            if directory_path.exists()
            else ""
        )
        title = get_chapter_title(directory_content, chapter_num)
        draft_filename = format_draft_filename(chapter_num, title)

        context = self.build_context(
            project_path=project_path,
            chapter_num=chapter_num,
            target_words=target_words,
            user_guidance=user_guidance,
            output_filename=draft_filename,
        )

        template = load_prompt("chapter_write")
        prompt = fill_prompt(template, context)
        logger.debug(f"Generated prompt with {len(prompt)} chars")

        agent = _create_chapter_agent(
            chapters_dir,
            "你是一个专业的小说作家，擅长创作引人入胜的章节内容。你必须使用 write_file 工具写入文件。",
            model=model,
        )

        try:
            agent.invoke({"messages": [("user", prompt)]})
            logger.debug("Chapter agent invocation completed")
        except Exception as e:
            logger.error(f"Chapter generation failed: {e}")
            raise ChapterGenerationError(
                f"Failed to generate chapter {chapter_num}: {e}"
            ) from e

        draft_path = chapters_dir / draft_filename
        if not draft_path.exists():
            logger.error(f"Draft file not created by agent: {draft_path}")
            raise ChapterGenerationError(
                f"Agent failed to create draft file: {draft_filename}"
            )

        content = draft_path.read_text(encoding="utf-8")
        if not content.strip():
            logger.error(f"Draft file is empty: {draft_path}")
            raise ChapterGenerationError(f"Draft file is empty: {draft_filename}")

        logger.info(
            f"Chapter {chapter_num} draft written: {draft_path} ({len(content)} chars)"
        )

        return AgentResult(
            status="success",
            content=content,
            phase="chapter_generation",
            metadata={
                "chapter_num": chapter_num,
                "target_words": target_words,
                "actual_words": len(content),
                "draft_path": str(draft_path),
            },
        )

    def get_draft_path(self, project_path: Path, chapter_num: int) -> Path:
        """Get the draft file path for a chapter.

        Args:
            project_path: Path to the project directory.
            chapter_num: Chapter number.

        Returns:
            Path to the draft file.
        """
        directory_path = project_path / "directory.txt"
        directory_content = (
            directory_path.read_text(encoding="utf-8")
            if directory_path.exists()
            else ""
        )
        title = get_chapter_title(directory_content, chapter_num)
        return project_path / "chapters" / format_draft_filename(chapter_num, title)

    def delete_draft(self, project_path: Path, chapter_num: int) -> bool:
        """Delete draft file if exists.

        Args:
            project_path: Path to the project directory.
            chapter_num: Chapter number.

        Returns:
            True if file was deleted, False if it didn't exist.
        """
        draft_path = self.get_draft_path(project_path, chapter_num)
        if draft_path.exists():
            draft_path.unlink()
            logger.info(f"Deleted draft file: {draft_path}")
            return True
        return False


class AuditorAgent(BaseAgent):
    """Agent responsible for auditing chapter quality."""

    def execute(self, *args, **kwargs) -> AgentResult:
        raise NotImplementedError("AuditorAgent.execute not implemented")

    def check_word_count(
        self, target_words: int, actual_words: int, tolerance: float = 1.0
    ) -> WordCountResult:
        min_words = round(target_words * (1 - tolerance))
        max_words = round(target_words * (1 + tolerance))
        passed = min_words <= actual_words <= max_words
        return WordCountResult(
            passed=passed,
            target_words=target_words,
            actual_words=actual_words,
            tolerance=tolerance,
            min_words=min_words,
            max_words=max_words,
        )

    def check_quality(
        self,
        project_path: Path,
        chapter_num: int,
        chapter_content: str | None = None,
        model: str | None = None,
    ) -> AuditResult:
        """Audit chapter quality.

        Reads from draft file if chapter_content is not provided.

        Args:
            project_path: Path to the project directory.
            chapter_num: Chapter number to audit.
            chapter_content: Optional chapter content. If None, reads from draft file.
            model: Optional model name to use.

        Returns:
            AuditResult with pass/fail status and issues.
        """
        from novel_studio.utils.prompts import fill_prompt, load_prompt

        if chapter_content is None:
            directory_path = project_path / "directory.txt"
            directory_content = (
                directory_path.read_text(encoding="utf-8")
                if directory_path.exists()
                else ""
            )
            title = get_chapter_title(directory_content, chapter_num)
            draft_path = (
                project_path / "chapters" / format_draft_filename(chapter_num, title)
            )
            if draft_path.exists():
                chapter_content = draft_path.read_text(encoding="utf-8")
                logger.info(f"Read draft file for audit: {draft_path}")
            else:
                raise FileNotFoundError(f"Draft file not found: {draft_path}")

        architecture_content = ""
        architecture_path = project_path / "architecture.txt"
        if architecture_path.exists():
            architecture_content = architecture_path.read_text(encoding="utf-8")

        character_state = ""
        character_state_json = project_path / "character_state.json"
        character_state_txt = project_path / "character_state.txt"
        if character_state_json.exists():
            character_state = character_state_json.read_text(encoding="utf-8")
        elif character_state_txt.exists():
            character_state = character_state_txt.read_text(encoding="utf-8")

        directory_path = project_path / "directory.txt"
        chapter_metadata = ""
        if directory_path.exists():
            directory_content = directory_path.read_text(encoding="utf-8")
            chapter_metadata = _parse_chapter_metadata(directory_content, chapter_num)

        context = {
            "chapter_num": chapter_num,
            "chapter_content": chapter_content,
            "chapter_metadata": chapter_metadata or "无",
            "character_state": character_state or "无",
            "architecture_content": architecture_content or "无",
        }

        template = load_prompt("chapter_audit")
        prompt = fill_prompt(template, context)

        llm = create_llm(model)
        response = llm.invoke(prompt)
        raw_content = (
            response.content if hasattr(response, "content") else str(response)
        )
        if isinstance(raw_content, str):
            content = raw_content
        elif isinstance(raw_content, list):
            content = "\n".join(str(item) for item in raw_content)
        else:
            content = str(raw_content)

        passed = "稽核结果: PASS" in content

        core_issues: list[str] = []
        fail_pattern = r"- (.+?): FAIL - (.+)"
        for match in re.finditer(fail_pattern, content):
            core_issues.append(f"{match.group(1)}: {match.group(2)}")

        quality_scores: dict[str, int] = {}
        score_pattern = r"- (.+?): (\d)"
        for match in re.finditer(score_pattern, content):
            quality_scores[match.group(1)] = int(match.group(2))

        return AuditResult(
            passed=passed,
            core_issues=core_issues,
            quality_scores=quality_scores,
            summary=content,
        )

    def update_summary(
        self,
        project_path: Path,
        chapter_num: int,
        chapter_content: str,
        model: str | None = None,
    ) -> str:
        from novel_studio.utils.prompts import fill_prompt, load_prompt

        current_summary = ""
        summary_path = project_path / "global_summary.txt"
        if summary_path.exists():
            current_summary = summary_path.read_text(encoding="utf-8")

        context = {
            "current_summary": current_summary or "暂无摘要",
            "chapter_num": chapter_num,
            "chapter_content": chapter_content,
        }

        template = load_prompt("summary_update")
        prompt = fill_prompt(template, context)

        llm = create_llm(model)
        response = llm.invoke(prompt)
        raw_content = (
            response.content if hasattr(response, "content") else str(response)
        )
        if isinstance(raw_content, str):
            content = raw_content
        elif isinstance(raw_content, list):
            content = "\n".join(str(item) for item in raw_content)
        else:
            content = str(raw_content)

        summary_path.write_text(content, encoding="utf-8")
        return content

    def update_character_state(
        self,
        project_path: Path,
        chapter_num: int,
        chapter_content: str,
        model: str | None = None,
    ) -> dict[str, dict]:
        """Update character state from new chapter content.

        Args:
            project_path: Path to project directory.
            chapter_num: Current chapter number.
            chapter_content: Content of the new chapter.
            model: Model to use for LLM call.

        Returns:
            Updated character state dict.

        Raises:
            CharacterStateParseError: If JSON parsing fails after retries.
        """
        from novel_studio.utils.prompts import fill_prompt, load_prompt

        settings = get_settings()
        max_retries = settings.generation.json_parse_retries

        current_state = self._load_character_state(project_path)

        current_state_str = (
            json.dumps(current_state, ensure_ascii=False, indent=2)
            if current_state
            else "暂无角色状态"
        )
        context = {
            "current_character_state": current_state_str,
            "chapter_num": chapter_num,
            "chapter_content": chapter_content,
        }

        template = load_prompt("character_update")
        prompt = fill_prompt(template, context)

        llm = create_llm(model)

        for attempt in range(max_retries):
            try:
                response = llm.invoke(prompt)
                raw_content = (
                    response.content if hasattr(response, "content") else str(response)
                )
                if isinstance(raw_content, list):
                    raw_content = "\n".join(str(item) for item in raw_content)

                updates = parse_character_json(raw_content)

                new_state = self._merge_character_state(current_state, updates)

                self._save_character_state(project_path, new_state)

                logger.info(f"Updated character state for chapter {chapter_num}")
                return new_state

            except CharacterStateParseError as e:
                logger.warning(
                    f"JSON解析失败 (attempt {attempt + 1}/{max_retries}): {e}"
                )
                if attempt == max_retries - 1:
                    logger.error("角色状态更新失败，保留当前状态")
                    raise
                time.sleep(1)

        return current_state

    def _load_character_state(self, project_path: Path) -> dict[str, dict]:
        """Load character state from JSON file."""
        json_path = project_path / "character_state.json"
        if json_path.exists():
            try:
                return json.loads(json_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                logger.warning("character_state.json 解析失败，返回空状态")
                return {}

        txt_path = project_path / "character_state.txt"
        if txt_path.exists():
            logger.info("发现旧格式 character_state.txt，将在下次保存时迁移到 JSON")

        return {}

    def _save_character_state(self, project_path: Path, state: dict[str, dict]) -> None:
        """Save character state to JSON file."""
        json_path = project_path / "character_state.json"
        json_path.write_text(
            json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        txt_path = project_path / "character_state.txt"
        if txt_path.exists():
            txt_path.unlink()
            logger.info("已迁移 character_state.txt 到 character_state.json")

    def _merge_character_state(
        self, current: dict[str, dict], updates: dict[str, dict]
    ) -> dict[str, dict]:
        """Merge character state updates."""
        for name, state in updates.items():
            current[name] = state
        return current

    def batch_finalize(
        self, project_path: Path, chapter_num: int, model: str | None = None
    ) -> dict[str, Any]:
        """Batch finalize chapters every 5 chapters.

        Performs:
        1. Style drift check
        2. Summary compression
        3. Character state reconciliation

        Args:
            project_path: Path to project directory.
            chapter_num: Current chapter number (should be multiple of 5).
            model: Optional model name to use.

        Returns:
            Dictionary with report and status updates.
        """
        from novel_studio.utils.prompts import fill_prompt, load_prompt

        chapters_dir = project_path / "chapters"
        chapters_content = ""
        if chapters_dir.exists():
            start_chapter = max(1, chapter_num - 4)
            contents = []
            for i in range(start_chapter, chapter_num + 1):
                chapter_path = find_chapter_file(chapters_dir, i)
                if chapter_path is not None:
                    content = chapter_path.read_text(encoding="utf-8")
                    contents.append(f"--- 第{i}章 ---\n{content}\n")
            chapters_content = "\n".join(contents)

        directory_content = ""
        directory_path = project_path / "directory.txt"
        if directory_path.exists():
            directory_content = directory_path.read_text(encoding="utf-8")

        context = {
            "chapters_content": chapters_content or "无章节内容",
            "directory_content": directory_content or "无目录内容",
        }

        template = load_prompt("batch_finalize")
        prompt = fill_prompt(template, context)

        llm = create_llm(model)
        response = llm.invoke(prompt)
        raw_content = (
            response.content if hasattr(response, "content") else str(response)
        )
        if isinstance(raw_content, str):
            style_report = raw_content
        elif isinstance(raw_content, list):
            style_report = "\n".join(str(item) for item in raw_content)
        else:
            style_report = str(raw_content)

        summary_result = self._compress_summary(project_path, model)
        character_result = self._reconcile_character_state(project_path, model)

        report = f"""# 批次定稿报告

## 检查范围
- 章节：第 {max(1, chapter_num - 4)}-{chapter_num} 章
- 检查时间：{datetime.now(timezone.utc).isoformat()}

{style_report}

## 状态更新
- 摘要压缩：{summary_result.get("status", "未执行")}
- 角色状态：{character_result.get("status", "未执行")}
"""

        return {
            "report": report,
            "style_report": style_report,
            "summary_result": summary_result,
            "character_result": character_result,
        }

    def _compress_summary(
        self, project_path: Path, model: str | None = None
    ) -> dict[str, Any]:
        """Compress global summary if too long.

        Args:
            project_path: Path to project directory.
            model: Optional model name to use.

        Returns:
            Dictionary with status and details.
        """
        from novel_studio.utils.prompts import fill_prompt, load_prompt

        summary_path = project_path / "global_summary.txt"
        if not summary_path.exists():
            return {"status": "跳过（无摘要文件）"}

        current_summary = summary_path.read_text(encoding="utf-8")
        current_len = len(current_summary)

        if current_len < 1500:
            return {"status": f"无需压缩（当前 {current_len} 字）"}

        template = load_prompt("summary_compress")
        prompt = fill_prompt(template, {"current_summary": current_summary})

        llm = create_llm(model)
        response = llm.invoke(prompt)
        raw_content = (
            response.content if hasattr(response, "content") else str(response)
        )
        if isinstance(raw_content, str):
            compressed = raw_content
        elif isinstance(raw_content, list):
            compressed = "\n".join(str(item) for item in raw_content)
        else:
            compressed = str(raw_content)

        summary_path.write_text(compressed, encoding="utf-8")
        new_len = len(compressed)

        logger.info(f"Summary compressed: {current_len} -> {new_len} chars")

        return {
            "status": f"已压缩（{current_len} 字 → {new_len} 字）",
            "original_len": current_len,
            "compressed_len": new_len,
        }

    def _reconcile_character_state(
        self, project_path: Path, model: str | None = None
    ) -> dict[str, Any]:
        """Reconcile character state with current state file.

        Args:
            project_path: Path to project directory.
            model: Optional model name to use.

        Returns:
            Dictionary with status and details.
        """
        character_state_json = project_path / "character_state.json"
        character_state_txt = project_path / "character_state.txt"

        if character_state_json.exists():
            try:
                data = json.loads(character_state_json.read_text(encoding="utf-8"))
                return {
                    "status": f"已更新（{len(data)} 个角色）",
                    "character_count": len(data),
                }
            except json.JSONDecodeError:
                pass

        if character_state_txt.exists():
            content = character_state_txt.read_text(encoding="utf-8")
            return {"status": "已同步（TXT格式）", "size": len(content)}

        return {"status": "跳过（无角色状态文件）"}
