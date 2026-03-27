import json
from pathlib import Path

import click

from novel_studio.cli.utils import print_error, print_success, print_info
from novel_studio.core.config import get_project_config
from novel_studio.core.project import init_project_structure
from novel_studio.utils.validation import validate_project_name


@click.command()
@click.argument("name")
@click.option("--path", "-p", type=click.Path(), default=None, help="项目路径")
def create(name: str, path: str | None) -> None:
    """创建新的小说项目目录。

    只创建目录结构，项目参数在 architecture 命令中设置。
    """
    is_valid, error = validate_project_name(name)
    if not is_valid:
        print_error(error)
        raise SystemExit(1)

    config = get_project_config()
    base_path = Path(path) if path else config.base_path.expanduser()
    project_path = base_path / name

    if project_path.exists():
        print_error(f"项目已存在: {project_path}")
        raise SystemExit(1)

    try:
        init_project_structure(project_path)

        progress = {
            "current_phase": "new",
            "phase_status": {
                "architecture": "NOT_STARTED",
                "blueprint": "NOT_STARTED",
                "chapter_generation": "NOT_STARTED",
            },
        }
        progress_file = project_path / "progress.json"
        progress_file.write_text(
            json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # 验证输出
        chapters_dir = project_path / "chapters"
        if not chapters_dir.exists():
            print_error("目录创建失败: chapters 目录不存在")
            raise SystemExit(1)

        if not progress_file.exists():
            print_error("文件创建失败: progress.json 不存在")
            raise SystemExit(1)

        print_success(f"项目创建成功: {project_path}")
        print_info(f"输出文件: {progress_file}")
        print_info(f"章节目录: {chapters_dir}")
        print()
        print(f"下一步: novel-studio architecture -p {project_path}")

    except Exception as e:
        print_error(f"创建项目失败: {e}")
        raise SystemExit(1)
