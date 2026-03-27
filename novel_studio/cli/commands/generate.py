import json
import re
from pathlib import Path

import click

from novel_studio.agents.orchestrator import ChapterOrchestrator, ErrorType
from novel_studio.cli.utils import (
    print_success,
    print_error,
    print_info,
    create_progress_bar,
)
from novel_studio.core.project import get_project_status, ProjectStatus
from novel_studio.utils.naming import (
    format_chapter_filename,
    get_chapter_title,
    find_chapter_file,
)


@click.command()
@click.option(
    "--project", "-p", type=click.Path(exists=True), default=".", help="项目路径"
)
@click.option("--start", "-s", default=None, type=int, help="起始章节号")
@click.option("--end", "-e", default=None, type=int, help="结束章节号")
@click.option("--verbose", "-v", is_flag=True, help="详细输出")
@click.option("--guidance", default=None, help="补充说明/额外要求")
@click.option(
    "--writer-model", "-w", default=None, help="写作模型 (默认使用配置默认模型)"
)
@click.option(
    "--auditor-model", "-a", default=None, help="审核模型 (默认与写作模型相同)"
)
@click.option(
    "--model",
    "-m",
    default=None,
    help="使用的模型 (已弃用，请使用 -w/--writer-model)",
    hidden=True,
)
@click.option(
    "--continue",
    "-c",
    "continue_mode",
    is_flag=True,
    default=True,
    help="从上次中断处继续",
)
@click.option(
    "--no-restore",
    is_flag=True,
    help="跳过快照自动恢复",
)
@click.option(
    "--clear-errors",
    is_flag=True,
    help="清除未解决的错误后继续生成",
)
@click.option(
    "--ignore-errors",
    is_flag=True,
    help="忽略错误继续生成",
)
def generate(
    project: str,
    start: int | None,
    end: int | None,
    verbose: bool,
    guidance: str | None,
    writer_model: str | None,
    auditor_model: str | None,
    model: str | None,
    continue_mode: bool,
    no_restore: bool,
    clear_errors: bool,
    ignore_errors: bool,
) -> None:
    """生成小说章节。"""
    project_path = Path(project).resolve()

    status = get_project_status(project_path)
    if status not in (ProjectStatus.BLUEPRINT_COMPLETED, ProjectStatus.GENERATING):
        print_error("请先完成目录生成: novel-studio blueprint")
        raise SystemExit(1)

    effective_writer = writer_model or model
    effective_auditor = auditor_model or effective_writer
    print_info(
        f"写作模型: {effective_writer or '默认'}, 审核模型: {effective_auditor or '默认'}"
    )

    orchestrator = ChapterOrchestrator()

    progress_path = project_path / "progress.json"

    unresolved_errors = orchestrator.get_unresolved_errors(project_path)

    if unresolved_errors:
        if ignore_errors:
            for err in unresolved_errors:
                err["resolved"] = True
            if progress_path.exists():
                try:
                    progress = json.loads(progress_path.read_text(encoding="utf-8"))
                    progress["errors"] = unresolved_errors + [
                        e for e in progress.get("errors", []) if e.get("resolved", True)
                    ]
                    progress_path.write_text(
                        json.dumps(progress, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                except json.JSONDecodeError:
                    pass
            print_info(f"已忽略 {len(unresolved_errors)} 个错误")
        elif clear_errors:
            cleared = orchestrator.clear_errors(project_path)
            print_info(f"已清除 {cleared} 个错误")
        else:
            print_error("存在未解决的错误，请先处理:")
            for err in unresolved_errors:
                print_error(
                    f"  第 {err['chapter']} 章 ({err['type']}): {err['message']}"
                )
            print_info(
                "使用 --clear-errors 清除错误，或 --ignore-errors 忽略错误继续生成"
            )
            raise SystemExit(1)

    if start is None:
        start = orchestrator.get_start_chapter(project_path)

    total_chapters = orchestrator.get_total_chapters(project_path)
    end_chapter = end or total_chapters

    if start < 1 or end_chapter > total_chapters:
        print_error(f"章节范围无效: {start}-{end_chapter}, 总章节: {total_chapters}")
        raise SystemExit(1)

    target_words = 3000
    if progress_path.exists():
        try:
            progress = json.loads(progress_path.read_text(encoding="utf-8"))
            target_words = progress.get("word_count", 3000)
        except json.JSONDecodeError:
            pass

    print_info(f"开始生成章节 {start}-{end_chapter}")

    if start > 1 and not no_restore:
        snapshot_chapter = start - 1
        restored = orchestrator.restore_snapshot(project_path, snapshot_chapter)
        if restored:
            print_info(f"已恢复第 {snapshot_chapter} 章状态快照")
        else:
            print_info(f"未找到第 {snapshot_chapter} 章快照，使用当前状态")

    if guidance:
        try:
            progress = json.loads(progress_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, FileNotFoundError):
            progress = {}
        progress["guidance"] = guidance
        progress_path.write_text(
            json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    with create_progress_bar(verbose) as progress_bar:
        task = progress_bar.add_task("生成章节", total=end_chapter - start + 1)

        for chapter_num in range(start, end_chapter + 1):
            progress_bar.update(
                task, description=f"生成章节 {chapter_num}/{end_chapter}"
            )

            try:
                result = orchestrator.generate_single_chapter(
                    project_path=project_path,
                    chapter_num=chapter_num,
                    target_words=target_words,
                    user_guidance=guidance or "",
                    writer_model=effective_writer,
                    auditor_model=effective_auditor,
                )
            except TimeoutError:
                orchestrator.record_error(
                    project_path, chapter_num, ErrorType.TIMEOUT, "生成超时"
                )
                print_error(f"第 {chapter_num} 章生成超时")
                raise SystemExit(1)
            except ConnectionError as e:
                orchestrator.record_error(
                    project_path, chapter_num, ErrorType.NETWORK_ERROR, str(e)
                )
                print_error(f"第 {chapter_num} 章网络错误: {e}")
                raise SystemExit(1)
            except Exception as e:
                orchestrator.record_error(
                    project_path, chapter_num, ErrorType.UNKNOWN, str(e)
                )
                print_error(f"第 {chapter_num} 章生成失败: {e}")
                raise SystemExit(1)

            if result.status != "success":
                error_type = ErrorType.GENERATION_FAILED
                orchestrator.record_error(
                    project_path,
                    chapter_num,
                    error_type,
                    "; ".join(result.errors),
                    attempt=result.metadata.get("attempts", 1),
                )
                print_error(f"第 {chapter_num} 章生成失败: {'; '.join(result.errors)}")
                raise SystemExit(1)

            if verbose:
                actual_words = result.metadata.get("actual_words", 0)
                attempts = result.metadata.get("attempts", 1)
                directory_path = project_path / "directory.txt"
                directory_content = (
                    directory_path.read_text(encoding="utf-8")
                    if directory_path.exists()
                    else ""
                )
                title = get_chapter_title(directory_content, chapter_num)
                chapter_file = (
                    project_path
                    / "chapters"
                    / format_chapter_filename(chapter_num, title)
                )
                print_info(
                    f"  第 {chapter_num} 章完成: {actual_words} 字, {attempts} 次尝试"
                )
                print_info(f"  输出文件: {chapter_file}")

            progress_bar.advance(task)

            if chapter_num % 5 == 0:
                finalize_result = orchestrator.auditor.batch_finalize(
                    project_path, chapter_num, effective_auditor
                )
                report = finalize_result.get("report", "")
                style_risk_match = re.search(
                    r"风格漂移风险[：:]\s*(无|轻微|明显)", report
                )
                if style_risk_match:
                    style_risk = style_risk_match.group(1)
                    if style_risk in ["轻微", "明显"]:
                        print_info(f"  风格漂移风险: {style_risk}")

    progress_data = {}
    if progress_path.exists():
        try:
            progress_data = json.loads(progress_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass

    progress_data.setdefault("phase_status", {})
    progress_data["phase_status"]["chapter_generation"] = "COMPLETED"
    progress_data.setdefault("chapter_progress", {})
    progress_data["chapter_progress"]["completed"] = end_chapter
    progress_data["chapter_progress"]["last_chapter"] = end_chapter
    progress_path.write_text(
        json.dumps(progress_data, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print_success(f"章节生成完成: 第 {start}-{end_chapter} 章")
    chapters_dir = project_path / "chapters"
    print_info(f"输出目录: {chapters_dir}")
    for i in range(start, end_chapter + 1):
        found_file = find_chapter_file(chapters_dir, i)
        if found_file is not None:
            word_count = len(found_file.read_text(encoding="utf-8"))
            print_info(f"  - {found_file.name}: {word_count} 字")
