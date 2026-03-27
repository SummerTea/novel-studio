import os
from pathlib import Path

import click
import yaml

from novel_studio.cli.utils import print_error, print_info, print_success
from novel_studio.core.config import CONFIG_DIR, CONFIG_FILE


MODELS_INFO = {
    "qwen": {
        "name": "qwen3.5-plus",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "env_var": "QWEN_API_KEY",
    },
    "kimi": {
        "name": "moonshot-v1-8k",
        "base_url": "https://api.moonshot.cn/v1",
        "env_var": "KIMI_API_KEY",
    },
    "glm": {
        "name": "glm-4-plus",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "env_var": "GLM_API_KEY",
    },
    "openai": {
        "name": "gpt-4o",
        "base_url": "https://api.openai.com/v1",
        "env_var": "OPENAI_API_KEY",
    },
    "deepseek": {
        "name": "deepseek-chat",
        "base_url": "https://api.deepseek.com/v1",
        "env_var": "DEEPSEEK_API_KEY",
    },
}


@click.command()
@click.option("--non-interactive", is_flag=True, help="非交互模式，创建示例配置")
def init(non_interactive: bool) -> None:
    """初始化配置文件。

    交互式引导用户配置模型 API 密钥。
    配置文件位置: ~/.config/novel-studio/config.yaml
    """
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    if non_interactive or not click.confirm("是否进行交互式配置？", default=True):
        _create_example_config()
        return

    click.echo("\n=== Novel Studio 配置向导 ===\n")

    models_config = {}
    default_model = None

    while True:
        click.echo("可选模型提供商:")
        for i, (key, info) in enumerate(MODELS_INFO.items(), 1):
            click.echo(f"  {i}. {key} ({info['name']})")
        click.echo(f"  {len(MODELS_INFO) + 1}. 自定义模型")
        click.echo("  0. 完成配置\n")

        choice = click.prompt("请选择", type=int, default=0)

        if choice == 0:
            break
        elif 1 <= choice <= len(MODELS_INFO):
            model_key = list(MODELS_INFO.keys())[choice - 1]
            info = MODELS_INFO[model_key]

            env_value = os.environ.get(info["env_var"], "")
            if env_value:
                click.echo(f"  检测到环境变量 {info['env_var']} 已设置")
                if not click.confirm("是否使用环境变量？", default=True):
                    env_value = ""

            if not env_value:
                api_key = click.prompt(
                    f"  请输入 {model_key} 的 API Key",
                    type=str,
                    hide_input=True,
                )
            else:
                api_key = f"${{{info['env_var']}}}"

            models_config[model_key] = {
                "name": info["name"],
                "api_key": api_key,
                "base_url": info["base_url"],
                "temperature": 0.75,
                "max_tokens": 8192,
            }

            if default_model is None:
                default_model = model_key
                click.echo(f"  ✓ 已添加 {model_key} 作为默认模型\n")
            else:
                click.echo(f"  ✓ 已添加 {model_key}\n")

        elif choice == len(MODELS_INFO) + 1:
            model_key = click.prompt("  模型标识（如 my-model）", type=str)
            model_name = click.prompt("  模型名称（如 gpt-4）", type=str)
            base_url = click.prompt("  API Base URL", type=str)
            api_key = click.prompt("  API Key", type=str, hide_input=True)

            models_config[model_key] = {
                "name": model_name,
                "api_key": api_key,
                "base_url": base_url,
                "temperature": 0.75,
                "max_tokens": 8192,
            }

            if default_model is None:
                default_model = model_key
            click.echo(f"  ✓ 已添加 {model_key}\n")

    if not models_config:
        print_error("未配置任何模型")
        _create_example_config()
        return

    if len(models_config) > 1:
        click.echo("已配置的模型:")
        for key in models_config:
            click.echo(f"  - {key}")
        default_model = click.prompt(
            "\n请选择默认模型",
            type=click.Choice(list(models_config.keys())),
            default=list(models_config.keys())[0],
        )

    novels_path = click.prompt(
        "\n小说项目存储路径",
        type=str,
        default=str(Path.home() / "novels"),
    )

    config = {
        "models": models_config,
        "default_model": default_model,
        "project": {
            "base_path": novels_path,
            "default_genre": "玄幻",
            "default_chapters": 50,
            "default_word_count": 3000,
        },
        "generation": {
            "max_retry": 3,
            "json_parse_retries": 3,
            "context_window": {
                "full_chapters": 3,
                "summary_chapters": 10,
            },
        },
    }

    CONFIG_FILE.write_text(
        yaml.dump(config, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )

    print_success(f"\n配置文件已创建: {CONFIG_FILE}")
    print_info(f"默认模型: {default_model}")
    print_info(f"项目路径: {novels_path}")


def _create_example_config() -> None:
    """Create example config file."""
    example_config = """# Novel Studio 配置文件
# 配置文件位置: ~/.config/novel-studio/config.yaml

models:
  qwen:
    name: qwen3.5-plus
    api_key: ${QWEN_API_KEY}  # 使用环境变量或直接填写
    base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
    temperature: 0.75
    max_tokens: 8192

default_model: qwen

project:
  base_path: ~/novels
  default_genre: 玄幻
  default_chapters: 50
  default_word_count: 3000

generation:
  max_retry: 3
  json_parse_retries: 3
  context_window:
    full_chapters: 3
    summary_chapters: 10
"""
    CONFIG_FILE.write_text(example_config, encoding="utf-8")
    print_success(f"示例配置文件已创建: {CONFIG_FILE}")
    print_info("请编辑配置文件，添加你的 API 密钥")
