# AGENTS.md - Novel Studio

本项目为 AI 编码代理提供开发指南。

## 项目概述

基于 LangChain + DeepAgent 构建的 AI 小说批量生成 CLI 工具。

**技术栈**: Python 3.11+, Click, Rich, Pydantic, LangChain

## Build / Lint / Test

### 环境设置

```bash
poetry install          # 安装依赖
poetry shell            # 激活虚拟环境
poetry run <command>    # 运行命令
```

### CLI 命令

```bash
poetry run novel-studio --help
poetry run novel-studio create <name>
poetry run novel-studio architecture -p <project> --interactive
poetry run novel-studio blueprint -p <project> --model qwen
poetry run novel-studio generate -p <project> --verbose
poetry run novel-studio status -p <project>
poetry run novel-studio models
```

### 测试

```bash
poetry run pytest                              # 运行所有测试
poetry run pytest -v                           # 详细输出
poetry run pytest tests/test_cli/test_create.py    # 单个文件
poetry run pytest tests/test_cli/test_create.py::test_create_command  # 单个用例
poetry run pytest --cov=novel_studio           # 覆盖率
```

### Lint & 类型检查

```bash
poetry run ruff check . --fix      # Lint 并自动修复
poetry run ruff format .           # 格式化
poetry run mypy novel_studio/      # 类型检查
```

### 提交前检查

```bash
poetry run ruff check . --fix && poetry run ruff format . && poetry run mypy novel_studio/ && poetry run pytest
```

## 项目结构

```
novel_studio/
├── cli/                    # CLI 模块
│   ├── main.py             # Click 入口，命令注册
│   ├── utils.py            # 编辑器、进度条、输出工具
│   └── commands/           # 子命令实现
│       ├── create.py       # novel-studio create
│       ├── architecture.py # novel-studio architecture
│       ├── blueprint.py    # novel-studio blueprint
│       ├── generate.py     # novel-studio generate
│       └── status.py       # novel-studio status
├── agents/                 # Agent 实现
│   ├── base.py             # BaseAgent 抽象类
│   ├── outline.py          # OutlineAgent (架构/目录生成)
│   └── chapter.py          # ChapterAgent (章节生成)
├── core/                   # 核心逻辑
│   ├── config.py           # 配置管理 (Pydantic Settings)
│   └── project.py          # 项目状态、扫描、初始化
├── utils/                  # 工具函数
│   ├── prompts.py          # Prompt 模板加载
│   ├── validation.py       # 参数验证 (Pydantic)
│   └── naming.py           # 章节文件命名工具
└── prompts/                # Prompt 模板文件

tests/
├── test_cli/               # CLI 测试
├── test_agents/            # Agent 测试
├── test_core/              # 核心模块测试
└── test_utils/             # 工具测试
```

## 代码风格

### Imports

```python
# 标准库
import json
from pathlib import Path
from typing import Any

# 第三方库
import click
from pydantic import BaseModel, Field

# 本地模块
from novel_studio.core.config import get_settings
```

- 分组顺序: 标准库 → 第三方库 → 本地模块
- 使用绝对导入
- 类型注解使用 `list[str]`, `dict[str, Any]` (Python 3.10+)

### 类型注解

```python
def generate_chapter(
    chapter_num: int,
    context: dict[str, Any],
    target_words: int = 3000,
) -> str:
    """Generate a single chapter."""
    ...

class ProjectConfig(BaseModel):
    name: str = Field(..., min_length=1)
    num_chapters: int = Field(default=50, ge=1, le=500)
```

- 所有公共函数必须有类型注解和 docstring
- 数据模型使用 Pydantic BaseModel

### 命名规范

| 类型 | 风格 | 示例 |
|------|------|------|
| 变量 | snake_case | `chapter_content` |
| 函数 | snake_case | `get_project_status()` |
| 类 | PascalCase | `OutlineAgent` |
| 常量 | UPPER_SNAKE | `MAX_RETRY_COUNT` |
| 私有方法 | _前缀 | `_validate_content()` |

### 错误处理

```python
try:
    content = path.read_text(encoding="utf-8")
except IOError as e:
    logger.error(f"Failed to read: {e}")
    raise ChapterReadError(f"Cannot read {path}: {e}") from e
```

- 禁止裸 `except:`
- 禁止静默失败
- 使用 `raise ... from e` 保留异常链
- 自定义异常继承 `NovelStudioError`

### 日志

```python
import logging
logger = logging.getLogger(__name__)

logger.info(f"Starting chapter {num}")
logger.debug(f"Generated {len(content)} chars")
logger.error(f"Failed: {e}")
```

## 配置管理

配置文件 `config.yaml`，示例见 `config.yaml.example`:

```yaml
models:
  qwen:
    name: qwen3.5-plus
    api_key: sk-your-key        # 或使用 ${QWEN_API_KEY}
    base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
    temperature: 0.75
    max_tokens: 8192

default_model: qwen

project:
  base_path: ~/novels
  default_genre: 玄幻
  default_chapters: 50
  default_word_count: 3000
```

### 使用配置

```python
from novel_studio.core.config import get_model_config, create_llm, list_models

model = get_model_config()           # 默认模型
model = get_model_config("kimi")     # 指定模型
llm = create_llm("qwen")             # 创建 LLM 实例
print(list_models())                 # ["qwen", "kimi", "glm"]
```

## 工作流阶段

1. **create** → 创建项目目录结构
2. **architecture** → 设置项目参数 (主题、类型、章节数、字数) 并生成架构
3. **blueprint** → 生成章节目录
4. **generate** → 批量生成章节内容

命令说明:
- `create` 只创建目录，不设置参数
- `architecture` 设置参数并生成架构，参数只需设置一次
- 除 `create` 外，其他命令都需要 `-p/--project` 指定项目路径

前置条件:
- blueprint 需要 architecture 完成
- generate 需要 blueprint 完成

### 命令参数详解

#### architecture

```bash
poetry run novel-studio architecture -p <project> [选项]

选项:
  -t, --topic TEXT        故事主题
  -g, --genre TEXT        小说类型 (默认: 玄幻)
  -c, --chapters INTEGER  章节数量 (默认: 50)
  -w, --words INTEGER     每章字数 (默认: 3000)
  --guidance TEXT         补充说明/额外要求
  -i, --interactive       交互式向导模式
  -f, --force             强制重新生成 (需架构已存在)
  -m, --model TEXT        指定模型

输出文件: <project>/architecture.txt
```

**交互模式**: 使用 `--interactive` 逐步输入参数，生成后可打开编辑器审阅。

**强制重新生成**: 使用 `--force` 强制重新生成已有架构，配合 `--guidance` 添加额外要求。

#### blueprint

```bash
poetry run novel-studio blueprint -p <project> [选项]

选项:
  --guidance TEXT         补充说明/额外要求
  -i, --interactive       交互式向导模式
  -f, --force             强制重新生成 (需目录已存在)
  -m, --model TEXT        指定模型

输出文件: <project>/directory.txt
```

#### generate

```bash
poetry run novel-studio generate -p <project> [选项]

选项:
  -s, --start INTEGER     起始章节号 (默认: 自动检测)
  -e, --end INTEGER       结束章节号 (默认: 全部)
  -w, --writer-model TEXT 编写模型 (默认: default_model)
  -a, --auditor-model TEXT 审计模型 (默认: 等于 writer-model)
  --no-restore            跳过快照自动恢复
  --guidance TEXT         补充说明/额外要求
  -v, --verbose           详细输出

输出目录: <project>/chapters/
状态快照: <project>/state/
```

### 输出验证

每个命令完成后会验证输出文件:
- **create**: 检查 `progress.json` 和 `chapters/` 目录
- **architecture**: 检查 `architecture.txt` 存在且包含必要章节 (核心种子、角色动力学、世界构建)
- **blueprint**: 检查 `directory.txt` 存在且包含章节信息
- **generate**: 检查章节文件存在

成功时显示输出文件路径，失败时显示具体错误原因。

## 状态文件格式

### character_state.json

角色状态文件，记录每个角色的当前状态信息，支持 `.json` 格式（推荐）和 `.txt` 格式（旧版兼容）。

**文件路径**: `<project>/character_state.json`

**JSON 结构**:

```json
{
  "角色名": {
    "location": "当前位置",
    "items": ["物品1", "物品2"],
    "abilities": "能力等级描述",
    "status": "当前状态描述",
    "relationships": {"其他角色": "关系描述"},
    "recent_events": [
      {"chapter": 1, "description": "事件描述"}
    ],
    "faction": "所属势力/门派",
    "skills": ["功法1", "功法2"],
    "appearance": "外貌特征",
    "personality": "性格特点",
    "background": "背景/出身",
    "goals": "当前目标/动机"
  }
}
```

**字段说明** (共12个):

| 字段 | 类型 | 说明 |
|------|------|------|
| `location` | string | 当前位置 |
| `items` | list[string] | 拥有物品列表 |
| `abilities` | string | 能力等级 |
| `status` | string | 当前状态 (健康、受伤、修炼中等) |
| `relationships` | dict[string, string] | 与其他角色的关系映射 |
| `recent_events` | list[CharacterEvent] | 最近事件列表 |
| `faction` | string | 所属势力/门派 |
| `skills` | list[string] | 功法/技能列表 |
| `appearance` | string | 外貌特征 |
| `personality` | string | 性格特点 |
| `background` | string | 背景/出身 |
| `goals` | string | 当前目标/动机 |

**CharacterEvent 结构**:

```json
{
  "chapter": 1,
  "description": "事件描述"
}
```

### 快照文件

生成过程中自动保存状态快照到 `<project>/state/` 目录:

- `global_summary_0001.txt` - 全局摘要快照
- `character_state_0001.json` - 角色状态快照 (JSON 格式，推荐)
- `character_state_0001.txt` - 角色状态快照 (旧版 TXT 格式，兼容)

快照文件用于断点续传和恢复生成进度。

## CLI 开发规范

### 添加新命令

1. 在 `novel_studio/cli/commands/` 创建新文件
2. 使用 `@click.command()` 和 `@click.option()` 定义命令
3. 在 `main.py` 中注册: `main.add_command(new_command)`

### 命令模板

```python
import click
from novel_studio.cli.utils import print_success, print_error

@click.command()
@click.option("--project", "-p", default=".", help="Project path")
def new_command(project: str) -> None:
    """Command description."""
    try:
        # Implementation
        print_success("Done")
    except Exception as e:
        print_error(f"Failed: {e}")
        raise SystemExit(1)
```

## 测试规范

```python
from click.testing import CliRunner
from novel_studio.cli.commands.create import create

def test_create_command(tmp_path: Path):
    runner = CliRunner()
    result = runner.invoke(create, ["test-novel", "--path", str(tmp_path)])
    assert result.exit_code == 0
    assert (tmp_path / "test-novel").exists()
```

- 使用 `CliRunner` 测试 CLI 命令
- 使用 `tmp_path` fixture 创建临时目录
- 测试文件与源文件结构对应