"""Outline Agent for architecture and blueprint generation."""

import json
import logging
from pathlib import Path
from typing import Any

from deepagents.backends import FilesystemBackend
from deepagents.graph import FilesystemMiddleware, create_agent
from langchain_core.messages import BaseMessage

from novel_studio.agents.base import AgentResult, BaseAgent
from novel_studio.agents.exceptions import (
    ArchitectureGenerationError,
    BlueprintGenerationError,
)
from novel_studio.core.config import create_llm
from novel_studio.utils.prompts import fill_prompt, load_prompt

logger = logging.getLogger(__name__)


def _create_content_agent(
    workdir: Path, role_description: str, model: str | None = None
) -> Any:
    """Create a content generation agent with file tools.

    Args:
        workdir: Working directory for file output.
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


def _check_output_file(project_path: Path, filename: str) -> tuple[bool, str]:
    """Check if output file exists and has content.

    Args:
        project_path: Project directory path.
        filename: Expected output filename.

    Returns:
        Tuple of (exists, content_or_error_message).
    """
    file_path = project_path / filename
    if not file_path.exists():
        return False, f"输出文件 {filename} 不存在"

    content = file_path.read_text(encoding="utf-8").strip()
    if not content:
        return False, f"输出文件 {filename} 为空"

    logger.info(f"Output file {filename} verified: {len(content)} chars")
    return True, content


def _validate_architecture_output(project_path: Path) -> tuple[bool, str]:
    """Validate architecture output file.

    Returns:
        Tuple of (is_valid, content_or_error).
    """
    exists, result = _check_output_file(project_path, "architecture.txt")
    if not exists:
        return False, result

    required_sections = ["核心种子", "角色动力学", "世界构建"]
    for section in required_sections:
        if section not in result:
            return False, f"架构内容缺少必要章节: {section}"

    return True, result


def _validate_blueprint_output(project_path: Path) -> tuple[bool, str]:
    """Validate blueprint output file.

    Returns:
        Tuple of (is_valid, content_or_error).
    """
    exists, result = _check_output_file(project_path, "directory.txt")
    if not exists:
        return False, result

    if "第1章" not in result:
        return False, "目录内容缺少章节信息"

    return True, result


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


def _check_blueprint_prerequisites(project_path: Path) -> tuple[bool, str]:
    """Check prerequisites for blueprint generation.

    Args:
        project_path: Path to the project directory.

    Returns:
        Tuple of (is_valid, error_message).
    """
    progress_path = project_path / "progress.json"
    if not progress_path.exists():
        return False, "项目进度文件不存在"

    try:
        progress = json.loads(progress_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False, "进度文件格式错误"

    phase_status = progress.get("phase_status", {})
    if phase_status.get("architecture") != "COMPLETED":
        return False, "架构阶段尚未完成"

    architecture_path = project_path / "architecture.txt"
    if not architecture_path.exists():
        return False, "架构文件不存在"

    return True, ""


def _init_project_structure(project_path: Path) -> None:
    """Initialize project directory structure."""
    logger.info(f"Initializing project structure at: {project_path}")
    try:
        chapters_dir = project_path / "chapters"
        chapters_dir.mkdir(parents=True, exist_ok=True)
        logger.debug(f"Created chapters directory: {chapters_dir}")
    except OSError as e:
        logger.error(f"Failed to create project structure: {e}")
        raise ArchitectureGenerationError(
            f"Cannot create project structure at {project_path}: {e}"
        ) from e


def _write_progress(project_path: Path, phase: str, status: str) -> None:
    """Write progress to progress.json."""
    logger.debug(f"Writing progress: {phase} -> {status}")
    progress_path = project_path / "progress.json"
    try:
        if progress_path.exists():
            progress = json.loads(progress_path.read_text(encoding="utf-8"))
        else:
            progress = {
                "current_phase": phase,
                "phase_status": {
                    "architecture": "NOT_STARTED",
                    "blueprint": "NOT_STARTED",
                    "chapter_generation": "NOT_STARTED",
                },
            }
        progress["current_phase"] = phase
        progress["phase_status"][phase] = status
        progress_path.write_text(
            json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except (IOError, json.JSONDecodeError) as e:
        logger.error(f"Failed to write progress: {e}")
        raise ArchitectureGenerationError(
            f"Cannot write progress to {progress_path}: {e}"
        ) from e


def _calculate_act_boundaries(num_chapters: int) -> dict[str, int]:
    """Calculate act boundaries based on three-act structure."""
    first_act_end = num_chapters // 4
    second_act_start = first_act_end + 1
    second_act_end = num_chapters * 3 // 4
    third_act_start = second_act_end + 1
    return {
        "first_act_end": first_act_end,
        "second_act_start": second_act_start,
        "second_act_end": second_act_end,
        "third_act_start": third_act_start,
    }


def _write_architecture(project_path: Path, content: str) -> None:
    """Write architecture content to architecture.txt."""
    architecture_path = project_path / "architecture.txt"
    try:
        architecture_path.write_text(content, encoding="utf-8")
        logger.debug(f"Architecture written to: {architecture_path}")
    except IOError as e:
        logger.error(f"Failed to write architecture: {e}")
        raise ArchitectureGenerationError(
            f"Cannot write architecture to {architecture_path}: {e}"
        ) from e


def _write_character_state(project_path: Path, content: str) -> None:
    """Write character state to character_state.txt."""
    character_state_path = project_path / "character_state.txt"
    try:
        character_state_path.write_text(content, encoding="utf-8")
        logger.debug(f"Character state written to: {character_state_path}")
    except IOError as e:
        logger.error(f"Failed to write character state: {e}")
        raise ArchitectureGenerationError(
            f"Cannot write character state to {character_state_path}: {e}"
        ) from e


def _write_metadata(
    project_path: Path,
    topic: str,
    genre: str,
    num_chapters: int,
    word_count: int,
    current_phase: str,
) -> None:
    """Write project metadata to metadata.txt."""
    metadata_path = project_path / "metadata.txt"
    metadata_content = f"""# 项目元数据

## 基本信息
- 主题: {topic}
- 类型: {genre}
- 章节数: {num_chapters}
- 每章字数: {word_count}
- 当前阶段: {current_phase}
"""
    try:
        metadata_path.write_text(metadata_content, encoding="utf-8")
        logger.debug(f"Metadata written to: {metadata_path}")
    except IOError as e:
        logger.error(f"Failed to write metadata: {e}")
        raise ArchitectureGenerationError(
            f"Cannot write metadata to {metadata_path}: {e}"
        ) from e


def _write_blueprint(project_path: Path, content: str) -> None:
    """Write blueprint content to directory.txt."""
    blueprint_path = project_path / "directory.txt"
    try:
        blueprint_path.write_text(content, encoding="utf-8")
        logger.debug(f"Blueprint written to: {blueprint_path}")
    except IOError as e:
        logger.error(f"Failed to write blueprint: {e}")
        raise BlueprintGenerationError(
            f"Cannot write blueprint to {blueprint_path}: {e}"
        ) from e


def _extract_character_state(architecture_content: str, workdir: Path) -> str:
    """Extract character state from architecture content using LLM.

    Args:
        architecture_content: The architecture content to extract from.
        workdir: Working directory for file output.
    """
    logger.info("Extracting character state from architecture")
    template = load_prompt("character_extraction")
    prompt = fill_prompt(template, {"architecture_content": architecture_content})
    logger.debug(f"Character extraction prompt: {len(prompt)} chars")

    agent = _create_content_agent(
        workdir, "你是一个专业的角色分析师，擅长从故事架构中提取角色状态信息。"
    )
    try:
        result = agent.invoke({"messages": [("user", prompt)]})
        logger.debug("Character extraction agent completed")
    except Exception as e:
        logger.error(f"Character extraction failed: {e}")
        raise ArchitectureGenerationError(
            f"Failed to extract character state: {e}"
        ) from e

    content = _extract_content(result)
    logger.info(f"Character state extracted: {len(content)} chars")
    return content


class OutlineAgent(BaseAgent):
    def execute(self, topic: str, genre: str, num_chapters: int) -> AgentResult:
        raise NotImplementedError("OutlineAgent.execute not implemented")

    def confirm_architecture(
        self,
        project_path: Path,
        architecture_content: str,
        num_chapters: int,
        word_count: int,
        genre: str,
        approved: bool,
        modifications: str = "",
    ) -> AgentResult:
        """Confirm architecture and write project files.

        Args:
            project_path: Path to the project directory.
            architecture_content: The architecture content to confirm.
            num_chapters: Total number of planned chapters.
            word_count: Target word count per chapter.
            genre: The genre category.
            approved: Whether the user approved the architecture.
            modifications: Optional modification requests if not approved.

        Returns:
            AgentResult with success or needs_input status.
        """
        logger.info(f"Confirming architecture for project: {project_path}")

        if not approved:
            logger.info("Architecture not approved, returning for modifications")
            return AgentResult(
                status="needs_input",
                content=architecture_content,
                phase="architecture",
                waiting_for="user_input",
                metadata={"modifications": modifications},
            )

        _write_architecture(project_path, architecture_content)

        character_state = _extract_character_state(architecture_content, project_path)
        _write_character_state(project_path, character_state)

        topic = self._extract_topic(architecture_content)
        _write_metadata(
            project_path, topic, genre, num_chapters, word_count, "architecture"
        )

        _write_progress(project_path, "architecture", "COMPLETED")
        logger.info("Architecture confirmed and files written")

        return AgentResult(
            status="success",
            content=architecture_content,
            phase="architecture",
            metadata={
                "topic": topic,
                "genre": genre,
                "num_chapters": num_chapters,
                "word_count": word_count,
            },
        )

    def _extract_topic(self, architecture_content: str) -> str:
        """Extract topic from architecture content."""
        lines = architecture_content.split("\n")
        for line in lines:
            line = line.strip()
            if line.startswith("# ") and "核心" in line:
                return line[2:].strip()
        return "未命名小说"

    def generate_architecture(
        self,
        project_path: Path,
        topic: str,
        genre: str,
        num_chapters: int,
        word_count: int,
        user_guidance: str = "",
        model: str | None = None,
    ) -> AgentResult:
        """Generate novel architecture including world-building and characters.

        Args:
            project_path: Path to the project directory.
            topic: The core theme or premise of the novel.
            genre: The genre category (e.g., "玄幻", "都市", "科幻").
            num_chapters: Total number of planned chapters.
            word_count: Target word count per chapter.
            user_guidance: Optional additional guidance from user.
            model: Optional model name to use.

        Returns:
            AgentResult with architecture content and needs_input status.

        Raises:
            ArchitectureGenerationError: If architecture generation fails.
        """
        logger.info(
            f"Generating architecture for project: {project_path}, topic: {topic}"
        )

        _init_project_structure(project_path)
        _write_progress(project_path, "architecture", "IN_PROGRESS")

        template = load_prompt("architecture")
        act_bounds = _calculate_act_boundaries(num_chapters)
        prompt = fill_prompt(
            template,
            {
                "topic": topic,
                "genre": genre,
                "num_chapters": num_chapters,
                "word_count": word_count,
                "user_guidance": user_guidance or "无",
                **act_bounds,
            },
        )
        logger.debug(f"Generated prompt with {len(prompt)} chars")

        agent = _create_content_agent(
            project_path,
            "你是一个专业的小说架构师，擅长创建完整的故事世界观、角色和情节设计。你必须使用 write_file 工具写入文件。",
            model=model,
        )
        try:
            agent.invoke({"messages": [("user", prompt)]})
            logger.debug("Agent invocation completed")
        except Exception as e:
            logger.error(f"Agent invocation failed: {e}")
            raise ArchitectureGenerationError(
                f"Failed to generate architecture: {e}"
            ) from e

        is_valid, content = _validate_architecture_output(project_path)
        if not is_valid:
            logger.error(f"Architecture validation failed: {content}")
            raise ArchitectureGenerationError(
                f"Architecture output validation failed: {content}"
            )

        logger.info(f"Architecture generated: {len(content)} chars")

        return AgentResult(
            status="needs_input",
            content=content,
            phase="architecture",
            waiting_for="user_review",
            metadata={
                "topic": topic,
                "genre": genre,
                "num_chapters": num_chapters,
                "word_count": word_count,
            },
        )

    def generate_blueprint(
        self, project_path: Path, model: str | None = None, user_guidance: str = ""
    ) -> AgentResult:
        """Generate chapter blueprint based on architecture.

        Args:
            project_path: Path to the project directory.
            model: Optional model name to use.
            user_guidance: Optional additional guidance from user.

        Returns:
            AgentResult with blueprint content and needs_input status.

        Raises:
            BlueprintGenerationError: If blueprint generation fails.
        """
        logger.info(f"Generating blueprint for project: {project_path}")

        is_valid, error_msg = _check_blueprint_prerequisites(project_path)
        if not is_valid:
            logger.error(f"Blueprint prerequisites not met: {error_msg}")
            return AgentResult(
                status="failed",
                content="",
                phase="blueprint",
                errors=[error_msg],
            )

        _write_progress(project_path, "blueprint", "IN_PROGRESS")

        architecture_path = project_path / "architecture.txt"
        architecture_content = architecture_path.read_text(encoding="utf-8")

        progress_path = project_path / "progress.json"
        progress = json.loads(progress_path.read_text(encoding="utf-8"))
        num_chapters = progress.get("chapter_progress", {}).get("total", 50)

        template = load_prompt("blueprint")
        prompt = fill_prompt(
            template,
            {
                "architecture_content": architecture_content,
                "num_chapters": num_chapters,
                "word_count": 3000,
                "user_guidance": user_guidance or "无",
            },
        )
        logger.debug(f"Generated blueprint prompt with {len(prompt)} chars")

        agent = _create_content_agent(
            project_path,
            "你是一个专业的小说目录设计师，擅长根据架构创建详细的章节目录。你必须使用 write_file 工具写入文件。",
            model=model,
        )
        try:
            agent.invoke({"messages": [("user", prompt)]})
            logger.debug("Blueprint agent invocation completed")
        except Exception as e:
            logger.error(f"Blueprint agent invocation failed: {e}")
            raise BlueprintGenerationError(f"Failed to generate blueprint: {e}") from e

        is_valid, content = _validate_blueprint_output(project_path)
        if not is_valid:
            logger.error(f"Blueprint validation failed: {content}")
            raise BlueprintGenerationError(
                f"Blueprint output validation failed: {content}"
            )

        logger.info(f"Blueprint generated: {len(content)} chars")

        return AgentResult(
            status="needs_input",
            content=content,
            phase="blueprint",
            waiting_for="user_review",
            metadata={"num_chapters": num_chapters},
        )

    def confirm_blueprint(
        self,
        project_path: Path,
        blueprint_content: str,
        approved: bool,
        modifications: str = "",
    ) -> AgentResult:
        """Confirm blueprint and write directory file.

        Args:
            project_path: Path to the project directory.
            blueprint_content: The blueprint content to confirm.
            approved: Whether the user approved the blueprint.
            modifications: Optional modification requests if not approved.

        Returns:
            AgentResult with success or needs_input status.
        """
        logger.info(f"Confirming blueprint for project: {project_path}")

        if not approved:
            logger.info("Blueprint not approved, returning for modifications")
            return AgentResult(
                status="needs_input",
                content=blueprint_content,
                phase="blueprint",
                waiting_for="user_input",
                metadata={"modifications": modifications},
            )

        _write_blueprint(project_path, blueprint_content)

        progress_path = project_path / "progress.json"
        progress = json.loads(progress_path.read_text(encoding="utf-8"))
        topic = progress.get("topic", "未命名小说")
        genre = progress.get("genre", "玄幻")
        num_chapters = progress.get("chapter_progress", {}).get("total", 50)
        word_count = progress.get("word_count", 3000)

        metadata_path = project_path / "metadata.txt"
        if metadata_path.exists():
            metadata_content = metadata_path.read_text(encoding="utf-8")
            metadata_content = metadata_content.replace(
                "当前阶段: architecture", "当前阶段: blueprint"
            )
            metadata_path.write_text(metadata_content, encoding="utf-8")

        _write_progress(project_path, "blueprint", "COMPLETED")
        logger.info("Blueprint confirmed and files written")

        return AgentResult(
            status="success",
            content=blueprint_content,
            phase="blueprint",
            metadata={
                "topic": topic,
                "genre": genre,
                "num_chapters": num_chapters,
                "word_count": word_count,
            },
        )
