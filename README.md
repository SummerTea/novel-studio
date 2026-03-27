# Novel Studio

AI 驱动的小说批量生成命令行工具。

## 安装

### 方式 1：Poetry 安装（推荐开发使用）

```bash
poetry install
poetry shell
```

### 方式 2：pip 可编辑安装（开发使用）

```bash
git clone <repo-url>
cd novel
pip install -e .
```

### 方式 3：pip 从源码安装

```bash
git clone <repo-url>
cd novel
pip install .
```

### 方式 4：构建源码包后安装

```bash
pip install build
python -m build --sdist
pip install dist/novel-studio-0.1.0.tar.gz
```

## 快速开始

```bash
# 初始化配置
novel-studio init

# 创建项目
novel-studio create 我的小说

# 交互式设置参数并生成架构
novel-studio architecture -p 我的小说 --interactive

# 生成章节目录
novel-studio blueprint -p 我的小说

# 批量生成章节
novel-studio generate -p 我的小说 --verbose

# 一致性检查
novel-studio check -p 我的小说
```

## 命令说明

### create - 创建项目

```bash
novel-studio create <name> [-p <path>]
```

创建项目目录结构，不设置参数。

### architecture - 生成架构

```bash
novel-studio architecture -p <project> [选项]

选项:
  -t, --topic TEXT        故事主题
  -g, --genre TEXT        小说类型 (默认: 玄幻)
  -c, --chapters INTEGER  章节数量 (默认: 50)
  -w, --words INTEGER     每章字数 (默认: 3000)
  --guidance TEXT         补充说明
  -i, --interactive       交互式向导模式
  -f, --force             强制重新生成
  -m, --model TEXT        指定模型
```

### blueprint - 生成目录

```bash
novel-studio blueprint -p <project> [选项]

选项:
  --guidance TEXT         补充说明
  -i, --interactive       交互式向导模式
  -f, --force             强制重新生成
  -m, --model TEXT        指定模型
```

### generate - 生成章节

```bash
novel-studio generate -p <project> [选项]

选项:
  -s, --start INTEGER       起始章节号 (默认: 自动检测)
  -e, --end INTEGER         结束章节号 (默认: 全部)
  -w, --writer-model TEXT   写作模型
  -a, --auditor-model TEXT  审核模型 (默认与写作模型相同)
  --guidance TEXT           补充说明
  --clear-errors            清除未解决的错误后继续生成
  --ignore-errors           忽略错误继续生成
  --no-restore              跳过快照自动恢复
  -v, --verbose             详细输出
```

### check - 一致性检查

```bash
novel-studio check -p <project> [选项]

选项:
  -s, --start INTEGER   起始章节号
  -e, --end INTEGER     结束章节号
  -m, --model TEXT      使用的模型
```

检查维度：
- 设定一致性
- 角色状态
- 剧情连贯
- 伏笔追踪
- 时间线
- 地点一致

### status - 查看状态

```bash
novel-studio status -p <project>
```

### models - 列出模型

```bash
novel-studio models
```

## 输出文件

| 命令 | 输出文件 |
|------|----------|
| create | `<project>/progress.json`, `<project>/chapters/` |
| architecture | `<project>/architecture.txt` |
| blueprint | `<project>/directory.txt` |
| generate | `<project>/chapters/NNNN_章节名称.txt`, `<project>/state/` |
| check | `<project>/reports/consistency_XXXX-XXXX.txt` |

**章节文件命名格式**：`0001_废物最后的尊严.txt`（四位章节号_章节标题.txt）

## 断点续传

生成中断后，重新执行会自动检测未解决的错误：

```bash
# 查看错误
novel-studio generate -p <project>

# 清除错误后继续（推荐）
novel-studio generate -p <project> --clear-errors

# 忽略错误继续
novel-studio generate -p <project> --ignore-errors
```

## 配置

复制 `config.yaml.example` 为 `config.yaml`，配置模型：

```yaml
models:
  qwen:
    name: qwen3.5-plus
    api_key: sk-your-key
    base_url: https://dashscope.aliyuncs.com/compatible-mode/v1

default_model: qwen

project:
  base_path: ~/novels
  default_genre: 玄幻
  default_chapters: 50
```

## 开发

```bash
# 运行测试
poetry run pytest

# Lint 检查
poetry run ruff check . --fix

# 类型检查
poetry run mypy novel_studio/

# 提交前检查
poetry run ruff check . --fix && poetry run ruff format . && poetry run mypy novel_studio/ && poetry run pytest
```

详见 [AGENTS.md](./AGENTS.md)。

## 更多文档

- [Skill: Novel Studio CLI 使用指南](./skills/novel-studio-cli/SKILL.md)
- [设计文档](./docs/superpowers/specs/)