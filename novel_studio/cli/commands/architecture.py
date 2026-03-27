import json
from pathlib import Path

import click

from novel_studio.agents.outline import OutlineAgent
from novel_studio.cli.utils import (
    print_error,
    print_success,
    print_info,
    open_editor,
    validate_output_file,
)
from novel_studio.core.config import get_project_config


def _prompt_if_missing(value: str | None, prompt_text: str, default: str) -> str:
    if value is not None:
        return value
    return click.prompt(prompt_text, default=default)


def _prompt_int_if_missing(value: int | None, prompt_text: str, default: int) -> int:
    if value is not None:
        return value
    return click.prompt(prompt_text, default=default, type=int)


@click.command()
@click.option(
    "--project", "-p", type=click.Path(exists=True), default=".", help="项目路径"
)
@click.option("--topic", "-t", default=None, help="故事主题")
@click.option("--genre", "-g", default=None, help="小说类型")
@click.option("--chapters", "-c", default=None, type=int, help="章节数量")
@click.option("--words", "-w", default=None, type=int, help="每章字数")
@click.option("--guidance", default=None, help="补充说明/额外要求")
@click.option("--interactive", "-i", is_flag=True, help="交互式向导模式")
@click.option("--force", "-f", is_flag=True, help="强制重新生成 (需架构已存在)")
@click.option("--model", "-m", default=None, help="使用的模型 (来自 config.yaml)")
def architecture(
    project: str,
    topic: str | None,
    genre: str | None,
    chapters: int | None,
    words: int | None,
    guidance: str | None,
    interactive: bool,
    force: bool,
    model: str | None,
) -> None:
    """生成或更新小说架构。

    设置项目参数并生成架构内容。

    使用 --interactive 进入交互式向导模式，逐步输入参数。

    使用 --force 强制重新生成已有架构，配合 --guidance 添加额外要求。
    """
    project_path = Path(project).resolve()

    progress_path = project_path / "progress.json"
    if not progress_path.exists():
        print_error("项目未初始化，请先运行 novel-studio create")
        raise SystemExit(1)

    progress = json.loads(progress_path.read_text(encoding="utf-8"))
    architecture_path = project_path / "architecture.txt"

    if force and not architecture_path.exists():
        print_error("--force 需要架构文件已存在")
        print_info("请先运行 architecture 命令生成架构")
        raise SystemExit(1)

    if architecture_path.exists() and not force and not interactive:
        print_success(f"架构已存在: {architecture_path}")
        print_info("使用 --force 强制重新生成")
        return

    config = get_project_config()

    if interactive:
        print_info("进入交互式向导模式\n")

        topic = _prompt_if_missing(
            topic, "故事主题", progress.get("topic", project_path.name)
        )
        genre = _prompt_if_missing(
            genre, "小说类型", progress.get("genre", config.default_genre)
        )
        num_chapters = _prompt_int_if_missing(
            chapters,
            "章节数量",
            progress.get("chapter_progress", {}).get("total", config.default_chapters),
        )
        word_count = _prompt_int_if_missing(
            words, "每章字数", progress.get("word_count", config.default_word_count)
        )
        guidance = _prompt_if_missing(
            guidance, "补充说明 (可选)", progress.get("guidance", "")
        )

        print()
    else:
        topic = topic or progress.get("topic") or project_path.name
        genre = genre or progress.get("genre", config.default_genre)
        num_chapters = chapters or progress.get("chapter_progress", {}).get(
            "total", config.default_chapters
        )
        word_count = words or progress.get("word_count", config.default_word_count)
        guidance = guidance or progress.get("guidance")

    progress["topic"] = topic
    progress["genre"] = genre
    progress["chapter_progress"] = {"total": num_chapters}
    progress["word_count"] = word_count
    if guidance:
        progress["guidance"] = guidance
    progress_path.write_text(
        json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    agent = OutlineAgent()

    if architecture_path.exists() and interactive and not force:
        content = architecture_path.read_text(encoding="utf-8")
        edited = open_editor(content)
        architecture_path.write_text(edited, encoding="utf-8")
        print_success("架构已更新")
        return

    try:
        if force and guidance:
            print_info(f"强制重新生成架构 (补充说明: {guidance})")
        else:
            print_info(f"开始生成架构: {topic}")

        result = agent.generate_architecture(
            project_path=project_path,
            topic=topic,
            genre=genre,
            num_chapters=num_chapters,
            word_count=word_count,
            model=model,
            user_guidance=guidance,
        )

        if result.status == "failed":
            print_error(f"架构生成失败: {', '.join(result.errors)}")
            raise SystemExit(1)

        if interactive:
            print()
            if click.confirm("是否打开编辑器审阅并修改架构?", default=True):
                edited = open_editor(result.content)
                architecture_path.write_text(edited, encoding="utf-8")
            else:
                architecture_path.write_text(result.content, encoding="utf-8")
        else:
            architecture_path.write_text(result.content, encoding="utf-8")

        progress["phase_status"]["architecture"] = "COMPLETED"
        progress["current_phase"] = "architecture"
        progress_path.write_text(
            json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # 验证输出文件
        is_valid, error = validate_output_file(
            architecture_path, required_sections=["核心种子", "角色动力学", "世界构建"]
        )
        if not is_valid:
            print_error(f"架构文件验证失败: {error}")
            raise SystemExit(1)

        content_size = len(architecture_path.read_text(encoding="utf-8"))
        print_success(f"架构生成完成: {architecture_path} ({content_size} 字符)")
    except Exception as e:
        print_error(f"架构生成出错: {e}")
        raise SystemExit(1)
