import click
from rich.console import Console
from rich.table import Table

from novel_studio import __version__
from novel_studio.cli.commands.architecture import architecture
from novel_studio.cli.commands.blueprint import blueprint
from novel_studio.cli.commands.check import check
from novel_studio.cli.commands.create import create
from novel_studio.cli.commands.generate import generate
from novel_studio.cli.commands.init import init
from novel_studio.cli.commands.status import status
from novel_studio.core.config import get_settings


@click.group()
@click.version_option(version=__version__, prog_name="novel-studio")
def main() -> None:
    """AI 小说批量生成工具。"""
    pass


@main.command()
def models() -> None:
    """列出可用的模型。"""
    settings = get_settings()
    console = Console()

    table = Table(title="可用模型")
    table.add_column("名称", style="cyan")
    table.add_column("模型", style="green")
    table.add_column("默认", style="yellow")

    for name, config in settings.models.items():
        is_default = "✓" if name == settings.default_model else ""
        table.add_row(name, config.name, is_default)

    console.print(table)


main.add_command(init)
main.add_command(create)
main.add_command(generate)
main.add_command(status)
main.add_command(architecture)
main.add_command(blueprint)
main.add_command(check)


if __name__ == "__main__":
    main()
