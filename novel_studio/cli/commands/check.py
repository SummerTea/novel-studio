"""Check command for consistency validation."""

import json
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from novel_studio.agents.consistency import ConsistencyChecker
from novel_studio.cli.utils import print_success, print_error, print_info
from novel_studio.core.project import get_project_status, ProjectStatus

console = Console()


@click.command()
@click.option(
    "--project", "-p", type=click.Path(exists=True), default=".", help="项目路径"
)
@click.option("--start", "-s", default=None, type=int, help="起始章节号")
@click.option("--end", "-e", default=None, type=int, help="结束章节号")
@click.option("--model", "-m", default=None, help="使用的模型")
def check(
    project: str,
    start: int | None,
    end: int | None,
    model: str | None,
) -> None:
    """检查小说内容一致性。"""
    project_path = Path(project).resolve()

    status = get_project_status(project_path)
    if status == ProjectStatus.NEW:
        print_error("项目不存在或未初始化")
        raise SystemExit(1)

    checker = ConsistencyChecker()

    progress_path = project_path / "progress.json"
    total_chapters = 50
    completed_chapters = 0

    if progress_path.exists():
        try:
            progress = json.loads(progress_path.read_text(encoding="utf-8"))
            chapter_progress = progress.get("chapter_progress", {})
            total_chapters = chapter_progress.get("total", 50)
            completed_chapters = chapter_progress.get("completed", 0)
        except json.JSONDecodeError:
            pass

    if start is None:
        start = 1
    if end is None:
        end = completed_chapters if completed_chapters > 0 else total_chapters

    if start < 1 or end > total_chapters:
        print_error(f"章节范围无效: {start}-{end}, 总章节: {total_chapters}")
        raise SystemExit(1)

    print_info(f"开始一致性检查: 第 {start}-{end} 章")

    report = checker.check(project_path, start, end, model)

    report_path = checker.save_report(project_path, report)
    print_info(f"报告已保存: {report_path}")

    table = Table(title="一致性检查结果")
    table.add_column("严重程度", style="cyan")
    table.add_column("数量", style="green")

    table.add_row("严重问题", str(len(report.critical_issues)))
    table.add_row("一般问题", str(len(report.normal_issues)))
    table.add_row("潜在风险", str(len(report.potential_risks)))

    console.print(table)

    if report.critical_issues:
        console.print("\n[bold red]严重问题:[/bold red]")
        for issue in report.critical_issues:
            console.print(
                f"  第{issue.chapter}章 ({issue.issue_type}): {issue.description}"
            )
            console.print(f"    [dim]建议: {issue.suggestion}[/dim]")

    if report.normal_issues:
        console.print("\n[bold yellow]一般问题:[/bold yellow]")
        for issue in report.normal_issues[:5]:
            console.print(
                f"  第{issue.chapter}章 ({issue.issue_type}): {issue.description}"
            )
        if len(report.normal_issues) > 5:
            console.print(f"  ... 还有 {len(report.normal_issues) - 5} 个问题")

    if report.potential_risks:
        console.print("\n[bold blue]潜在风险:[/bold blue]")
        for issue in report.potential_risks[:3]:
            console.print(f"  第{issue.chapter}章: {issue.description}")
        if len(report.potential_risks) > 3:
            console.print(f"  ... 还有 {len(report.potential_risks) - 3} 个风险")

    if report.has_critical_issues:
        print_error(
            f"发现 {len(report.critical_issues)} 个严重问题，建议修复后继续生成"
        )
        raise SystemExit(1)
    else:
        print_success("一致性检查通过")
