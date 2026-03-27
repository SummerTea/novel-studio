import json
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

console = Console()


@click.command()
@click.option(
    "--project", "-p", type=click.Path(exists=True), default=".", help="项目路径"
)
def status(project: str) -> None:
    """显示项目状态。"""
    project_path = Path(project).resolve()

    progress_path = project_path / "progress.json"
    architecture_path = project_path / "architecture.txt"
    blueprint_path = project_path / "directory.txt"
    chapters_dir = project_path / "chapters"

    table = Table(title=f"项目状态: {project_path.name}")
    table.add_column("阶段", style="cyan")
    table.add_column("状态", style="green")
    table.add_column("输出文件", style="yellow")

    if progress_path.exists():
        progress = json.loads(progress_path.read_text(encoding="utf-8"))
        phase_status = progress.get("phase_status", {})
        chapter_progress = progress.get("chapter_progress", {})

        arch_status = phase_status.get("architecture", "NOT_STARTED")
        blueprint_status = phase_status.get("blueprint", "NOT_STARTED")
        completed = chapter_progress.get("completed", 0)
        total = chapter_progress.get("total", 0)

        arch_file = str(architecture_path) if architecture_path.exists() else "-"
        blueprint_file = str(blueprint_path) if blueprint_path.exists() else "-"

        table.add_row(
            "架构",
            "✅ 完成"
            if arch_status == "COMPLETED"
            else "⏳ 进行中"
            if arch_status == "IN_PROGRESS"
            else "❌ 未开始",
            arch_file,
        )
        table.add_row(
            "目录",
            "✅ 完成"
            if blueprint_status == "COMPLETED"
            else "⏳ 进行中"
            if blueprint_status == "IN_PROGRESS"
            else "❌ 未开始",
            blueprint_file,
        )

        chapters_count = (
            len(
                [
                    f
                    for f in chapters_dir.glob("*_*.txt")
                    if not f.name.endswith("_draft.txt")
                ]
            )
            if chapters_dir.exists()
            else 0
        )
        table.add_row(
            "章节", f"{completed}/{total}", f"{chapters_dir} ({chapters_count} 文件)"
        )
    else:
        table.add_row("架构", "❌ 未开始", "-")
        table.add_row("目录", "❌ 未开始", "-")
        table.add_row("章节", "0/0", "-")

    console.print(table)

    # 显示项目信息
    if progress_path.exists():
        progress = json.loads(progress_path.read_text(encoding="utf-8"))
        topic = progress.get("topic", "-")
        genre = progress.get("genre", "-")
        word_count = progress.get("word_count", "-")

        console.print()
        console.print(f"[cyan]主题:[/cyan] {topic}")
        console.print(f"[cyan]类型:[/cyan] {genre}")
        console.print(f"[cyan]每章字数:[/cyan] {word_count}")
