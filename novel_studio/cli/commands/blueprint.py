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
from novel_studio.core.project import ProjectStatus, get_project_status


@click.command()
@click.option(
    "--project", "-p", type=click.Path(exists=True), default=".", help="项目路径"
)
@click.option("--interactive", "-i", is_flag=True, help="交互式向导模式")
@click.option("--force", "-f", is_flag=True, help="强制重新生成 (需目录已存在)")
@click.option("--guidance", default=None, help="补充说明/额外要求")
@click.option("--model", "-m", default=None, help="使用的模型 (来自 config.yaml)")
def blueprint(
    project: str,
    interactive: bool,
    force: bool,
    guidance: str | None,
    model: str | None,
) -> None:
    """生成或更新章节目录。

    使用 --interactive 进入交互式向导模式。

    使用 --force 强制重新生成已有目录，配合 --guidance 添加额外要求。
    """
    project_path = Path(project).resolve()

    status = get_project_status(project_path)

    if status == ProjectStatus.NEW or status == ProjectStatus.ARCHITECTURE_IN_PROGRESS:
        print_error("请先完成架构生成: novel-studio architecture")
        raise SystemExit(1)

    blueprint_path = project_path / "directory.txt"

    if force and not blueprint_path.exists():
        print_error("--force 需要目录文件已存在")
        print_info("请先运行 blueprint 命令生成目录")
        raise SystemExit(1)

    if blueprint_path.exists() and not force and not interactive:
        print_success(f"目录已存在: {blueprint_path}")
        print_info("使用 --force 强制重新生成")
        return

    if interactive:
        print_info("进入交互式向导模式\n")

    progress_path = project_path / "progress.json"
    progress = json.loads(progress_path.read_text(encoding="utf-8"))

    if guidance:
        progress["guidance"] = guidance
        progress_path.write_text(
            json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    agent = OutlineAgent()

    if blueprint_path.exists() and interactive and not force:
        content = blueprint_path.read_text(encoding="utf-8")
        edited = open_editor(content)
        blueprint_path.write_text(edited, encoding="utf-8")
        print_success("目录已更新")
        return

    try:
        if force and guidance:
            print_info(f"强制重新生成目录 (补充说明: {guidance})")
        else:
            print_info("开始生成章节目录")

        result = agent.generate_blueprint(
            project_path=project_path, model=model, user_guidance=guidance or ""
        )

        if result.status == "failed":
            print_error(f"目录生成失败: {', '.join(result.errors)}")
            raise SystemExit(1)

        if interactive:
            if click.confirm("是否打开编辑器审阅并修改目录?", default=True):
                edited = open_editor(result.content)
                blueprint_path.write_text(edited, encoding="utf-8")
            else:
                blueprint_path.write_text(result.content, encoding="utf-8")
        else:
            blueprint_path.write_text(result.content, encoding="utf-8")

        progress["phase_status"]["blueprint"] = "COMPLETED"
        progress["current_phase"] = "blueprint"
        progress_path.write_text(
            json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # 验证输出文件
        is_valid, error = validate_output_file(
            blueprint_path, required_sections=["第1章"]
        )
        if not is_valid:
            print_error(f"目录文件验证失败: {error}")
            raise SystemExit(1)

        content_size = len(blueprint_path.read_text(encoding="utf-8"))
        print_success(f"目录生成完成: {blueprint_path} ({content_size} 字符)")
    except Exception as e:
        print_error(f"目录生成出错: {e}")
        raise SystemExit(1)
