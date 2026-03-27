---
name: novel-studio-cli
description: Use when working with novel-studio CLI to create, generate, and manage AI novel projects. Covers project creation, architecture generation, blueprint creation, chapter generation, consistency checking, and error recovery.
---

# Novel Studio CLI 使用指南

## 概述

Novel Studio 是一个 AI 小说批量生成 CLI 工具，支持完整的小说创作流程：创建项目 → 生成架构 → 生成目录 → 批量生成章节 → 一致性检查。

**核心原则：流程化创作，质量可控。**

## 安装与配置

### 方式 1：Poetry 安装（推荐开发使用）

```bash
git clone <repo-url>
cd novel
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

### 初始化配置

```bash
novel-studio init
```

配置文件位置：`~/.config/novel-studio/config.yaml`

### 查看可用模型

```bash
novel-studio models
```

---

## 工作流阶段

### 1. 创建项目

```bash
novel-studio create <项目名> [--path <路径>]
```

**输出：**
- `<项目名>/progress.json` - 进度文件
- `<项目名>/chapters/` - 章节目录

### 2. 生成架构

```bash
novel-studio architecture -p <项目路径> [选项]

选项:
  -t, --topic TEXT        故事主题
  -g, --genre TEXT        小说类型 (默认: 玄幻)
  -c, --chapters INTEGER  章节数量 (默认: 50)
  -w, --words INTEGER     每章字数 (默认: 3000)
  --guidance TEXT         补充说明/额外要求
  -i, --interactive       交互式向导模式
  -f, --force             强制重新生成
  -m, --model TEXT        指定模型
```

**输出文件：** `<项目>/architecture.txt`

**架构内容包含：**
- 核心种子
- 角色动力学（主角、配角）
- 世界构建
- 三幕式情节

### 3. 生成目录

```bash
novel-studio blueprint -p <项目路径> [选项]

选项:
  --guidance TEXT         补充说明
  -i, --interactive       交互式向导模式
  -f, --force             强制重新生成
  -m, --model TEXT        指定模型
```

**输出文件：** `<项目>/directory.txt`

**目录内容包含：**
- 悬念节奏曲线
- 章节元数据（14项）
- 伏笔追踪表

### 4. 生成章节

```bash
novel-studio generate -p <项目路径> [选项]

选项:
  -s, --start INTEGER     起始章节号 (默认: 自动检测)
  -e, --end INTEGER       结束章节号 (默认: 全部)
  -w, --writer-model TEXT 写作模型
  -a, --auditor-model TEXT 审核模型 (默认: 等于 writer-model)
  --no-restore            跳过快照自动恢复
  --clear-errors          清除未解决的错误后继续生成
  --ignore-errors         忽略错误继续生成
  --guidance TEXT         补充说明
  -v, --verbose           详细输出
```

**输出目录：** `<项目>/chapters/`

**每章生成流程：**
1. WriterAgent 写入 draft 文件
2. AuditorAgent 检查字数和质量
3. 审核通过 → 写入最终文件，删除 draft
4. 审核失败 → 删除 draft，重试（最多 3 次）

**每 5 章自动执行：**
- 批次定稿报告
- 风格漂移检查
- 摘要压缩
- 角色状态对账

### 5. 一致性检查

```bash
novel-studio check -p <项目路径> [选项]

选项:
  -s, --start INTEGER     起始章节号
  -e, --end INTEGER       结束章节号
  -m, --model TEXT        使用的模型
```

**输出目录：** `<项目>/reports/`

**检查维度：**
- 设定一致性（架构与章节内容）
- 角色状态（能力、物品、关系）
- 剧情连贯（事件逻辑）
- 伏笔追踪（埋设与呼应）
- 时间线（事件顺序）
- 地点一致（角色移动）

### 6. 查看状态

```bash
novel-studio status -p <项目路径>
```

---

## 断点续传

### 场景 1：命令超时中断

```bash
# 生成中断后，重新执行会自动检测并提示错误
novel-studio generate -p <项目>

# 输出：
✗ 存在未解决的错误，请先处理:
✗   第 6 章 (timeout): 生成超时
ℹ 使用 --clear-errors 清除错误，或 --ignore-errors 忽略错误继续生成

# 方式 1：清除错误后继续（推荐）
novel-studio generate -p <项目> --clear-errors

# 方式 2：忽略错误继续
novel-studio generate -p <项目> --ignore-errors
```

### 场景 2：从指定快照恢复

```bash
# 从第 5 章快照恢复后继续生成第 6 章
novel-studio generate -p <项目> -s 6 -e 10

# 跳过快照恢复
novel-studio generate -p <project> --no-restore
```

---

## 状态文件

### progress.json

```json
{
  "phase_status": {
    "architecture": "COMPLETED",
    "blueprint": "COMPLETED",
    "chapter_generation": "IN_PROGRESS"
  },
  "chapter_progress": {
    "total": 10,
    "completed": 5,
    "last_chapter": 5,
    "last_successful_snapshot": 5
  },
  "word_count": 2000,
  "errors": [
    {
      "chapter": 6,
      "type": "timeout",
      "message": "生成超时",
      "resolved": false,
      "attempt": 1
    }
  ]
}
```

### 状态快照

位置：`<项目>/state/`

- `global_summary_0001.txt` - 全局摘要快照
- `character_state_0001.json` - 角色状态快照（JSON 格式）

---

## 双模型配置

使用不同的模型进行写作和审核：

```bash
# 写作使用 qwen，审核使用 glm
novel-studio generate -p <project> -w qwen -a glm

# 写作和审核使用同一模型
novel-studio generate -p <project> -w minimax
```

---

## 完整工作流示例

```bash
# 1. 创建项目
novel-studio create my-novel --path ~/novels

# 2. 生成架构（指定模型）
novel-studio architecture -p ~/novels/my-novel \
  -t "一个少年在修仙世界逆袭成为至强者的故事" \
  -g "玄幻" \
  -c 10 \
  -w 2000 \
  -m minimax

# 3. 生成目录
novel-studio blueprint -p ~/novels/my-novel -m minimax

# 4. 生成章节（双模型）
novel-studio generate -p ~/novels/my-novel \
  -w minimax \
  -a minimax \
  -v

# 5. 一致性检查
novel-studio check -p ~/novels/my-novel -s 1 -e 10 -m minimax

# 6. 查看状态
novel-studio status -p ~/novels/my-novel
```

---

## 错误处理

### 常见错误类型

| 错误类型 | 说明 | 处理方式 |
|---------|------|---------|
| `timeout` | 生成超时 | `--clear-errors` 后重试 |
| `network_error` | 网络错误 | 检查网络后 `--clear-errors` |
| `generation_failed` | 生成失败（质量检查不通过） | 检查提示词，`--clear-errors` 后重试 |

### 错误恢复策略

```bash
# 1. 查看错误详情
cat <project>/progress.json | grep -A 10 "errors"

# 2. 清除错误继续
novel-studio generate -p <project> --clear-errors

# 3. 如果问题持续，尝试调整参数
novel-studio generate -p <project> \
  --clear-errors \
  --guidance "注意：减少描写，加快节奏"
```

---

## 配置详解

### 配置文件位置

| 场景 | 位置 |
|------|------|
| 用户配置（全局） | `~/.config/novel-studio/config.yaml` |
| 项目配置（本地） | `<project>/config.yaml` |
| 示例配置 | `config.yaml.example` |

**优先级：** 项目配置 > 用户配置 > 默认值

### 配置文件结构

```yaml
# 模型配置
models:
  qwen:
    name: qwen3.5-plus              # 模型名称
    api_key: sk-your-key            # API key（或使用 ${ENV_VAR}）
    base_url: https://...           # API base URL
    temperature: 0.75               # 温度参数
    max_tokens: 8192                # 最大输出 token

# 默认模型
default_model: qwen

# 项目配置
project:
  base_path: ~/novels               # 项目基础路径
  default_genre: 玄幻               # 默认类型
  default_chapters: 50              # 默认章节数
  default_word_count: 3000          # 默认每章字数

# 生成配置
generation:
  max_retry: 3                      # 单章最大重试次数
  json_parse_retries: 3             # JSON 解析重试次数
  context_window:
    full_chapters: 3                # 完整前序章节数
    summary_chapters: 10            # 摘要覆盖章节数

# 稽核配置
audit:
  word_count_tolerance: 1.0         # 字数容差（1.0 = ±100%）
  core_checks:                      # 核心检查项
    - character_state
    - plot_consistency
    - foreshadow_execute
  quality_checks:                   # 质量检查项
    - emotion_progression
    - dialogue_distinction

# 全局配置
max_retry_count: 3
log_level: INFO
```

### 必需配置项

| 配置项 | 说明 | 示例 |
|--------|------|------|
| `models.<name>.name` | 模型标识 | `qwen3.5-plus` |
| `models.<name>.api_key` | API 密钥 | `sk-xxx` 或 `${QWEN_API_KEY}` |
| `models.<name>.base_url` | API 地址 | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| `default_model` | 默认模型名 | `qwen` |

### 可选配置项

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `temperature` | 0.7 | 生成温度 |
| `max_tokens` | 4096 | 最大输出 |
| `project.default_chapters` | 50 | 默认章节数 |
| `project.default_word_count` | 3000 | 默认字数 |
| `generation.max_retry` | 3 | 重试次数 |
| `audit.word_count_tolerance` | 1.0 | 字数容差 |

### 环境变量支持

```yaml
models:
  qwen:
    api_key: ${QWEN_API_KEY}        # 从环境变量读取
```

```bash
# 设置环境变量
export QWEN_API_KEY=sk-your-key
```

---

## 故障排查

### 问题 1：模型未找到

**错误信息：**
```
Model 'minimax' not found. Available: ['qwen']
```

**原因：** 配置文件中未定义该模型，或配置文件路径错误。

**排查步骤：**
```bash
# 1. 检查可用模型
novel-studio models

# 2. 检查配置文件位置
ls ~/.config/novel-studio/config.yaml

# 3. 检查配置文件内容
cat ~/.config/novel-studio/config.yaml | grep -A 5 "models:"

# 4. 如果使用项目配置
cat <project>/config.yaml | grep -A 5 "models:"
```

**解决方案：**
- 在配置文件中添加模型定义
- 复制 `config.yaml.example` 到正确位置

---

### 问题 2：API 调用失败

**错误信息：**
```
ConnectionError: Failed to connect to API
```

**原因：** API key 无效、base_url 错误或网络问题。

**排查步骤：**
```bash
# 1. 测试 API 连接
curl -H "Authorization: Bearer $API_KEY" https://your-api-url/v1/models

# 2. 检查环境变量
echo $QWEN_API_KEY

# 3. 检查配置中的 API key
cat ~/.config/novel-studio/config.yaml | grep api_key
```

**解决方案：**
- 验证 API key 是否正确
- 检查 base_url 是否正确
- 确认网络连接正常

---

### 问题 3：生成超时

**错误信息：**
```
timeout: 生成超时
```

**原因：** 模型响应慢、章节内容过长或网络不稳定。

**排查步骤：**
```bash
# 1. 查看错误详情
cat <project>/progress.json | grep -A 5 "errors"

# 2. 检查快照状态
ls <project>/state/

# 3. 查看已生成章节
ls <project>/chapters/
```

**解决方案：**
```bash
# 清除错误后继续
novel-studio generate -p <project> --clear-errors

# 减少单次生成章节数
novel-studio generate -p <project> -s 1 -e 3
```

---

### 问题 4：字数检查失败

**错误信息：**
```
Word count failed: target=2000, actual=500, range=[0, 4000]
```

**原因：** 模型输出过短，可能是 prompt 问题或模型能力限制。

**排查步骤：**
```bash
# 检查 draft 文件内容
cat <project>/chapters/NNNN_章节标题_draft.txt

# 查看生成日志
# 添加 -v 参数查看详细输出
```

**解决方案：**
```bash
# 调整字数容差
# 在 config.yaml 中设置：
# audit:
#   word_count_tolerance: 2.0

# 或添加 guidance 提示
novel-studio generate -p <project> --guidance "请详细描写，字数不少于 2000 字"
```

---

### 问题 5：JSON 解析失败

**错误信息：**
```
CharacterStateParseError: Failed to parse JSON after 3 retries
```

**原因：** 角色状态更新时模型输出格式错误。

**排查步骤：**
```bash
# 检查当前角色状态文件
cat <project>/character_state.json

# 检查快照文件
cat <project>/state/character_state_XXXX.json
```

**解决方案：**
- 程序会自动重试 3 次
- 如果持续失败，手动编辑 `character_state.json` 修正格式
- 或删除 `character_state.json` 从快照恢复

---

### 问题 6：配置文件未生效

**症状：** 修改配置后行为未改变。

**排查步骤：**
```bash
# 1. 检查配置文件优先级
ls <project>/config.yaml           # 项目配置（最高优先）
ls ~/.config/novel-studio/config.yaml  # 用户配置

# 2. 查看实际使用的配置
novel-studio models               # 查看加载的模型

# 3. 检查配置文件格式
python -c "import yaml; yaml.safe_load(open('config.yaml'))"
```

**解决方案：**
- 确保配置文件在正确位置
- 检查 YAML 格式是否正确（缩进、引号）
- 删除重复的项目配置

---

### 问题 7：快照恢复失败

**错误信息：**
```
未找到第 N 章快照，使用当前状态
```

**原因：** 快照文件不存在或损坏。

**排查步骤：**
```bash
# 检查快照目录
ls <project>/state/

# 检查特定快照
ls <project>/state/global_summary_0005.txt
ls <project>/state/character_state_0005.json
```

**解决方案：**
```bash
# 跳过快照恢复，使用当前状态
novel-studio generate -p <project> --no-restore

# 或手动复制快照
cp <project>/state/global_summary_0005.txt <project>/global_summary.txt
cp <project>/state/character_state_0005.json <project>/character_state.json
```

---

## 文件结构

```
<project>/
├── architecture.txt          # 架构文件
├── directory.txt             # 章节目录
├── progress.json             # 进度状态
├── character_state.json      # 角色状态（最新）
├── global_summary.txt        # 全局摘要（最新）
├── metadata.txt              # 元数据
├── chapters/
│   ├── 0001_废物最后的尊严.txt    # 最终章节（章节号_标题.txt）
│   ├── 0002_退婚之辱.txt
│   └── ...
├── state/
│   ├── character_state_0001.json  # 角色状态快照
│   ├── global_summary_0001.txt    # 全局摘要快照
│   └── ...
└── reports/
    └── consistency_0001-0010.txt  # 一致性检查报告
```

### 章节文件命名

**格式**：`NNNN_章节标题.txt`

- `NNNN`：四位章节号，如 `0001`、`0010`、`0100`
- `章节标题`：从 `directory.txt` 中提取的章节名称，特殊字符替换为下划线
- Draft 文件：`NNNN_章节标题_draft.txt`

**示例**：
- 最终文件：`0001_废物最后的尊严.txt`
- Draft 文件：`0001_废物最后的尊严_draft.txt`

---

## 注意事项

### 生成前检查

- [ ] 配置文件中模型 API key 正确
- [ ] 项目目录结构完整（`progress.json`, `chapters/`）
- [ ] 架构和目录阶段已完成

### 生成中监控

- [ ] 观察 verbose 输出中的字数统计
- [ ] 每 5 章查看批次定稿报告
- [ ] 发现风格漂移时调整 guidance

### 生成后验证

- [ ] 运行一致性检查
- [ ] 检查章节文件完整性
- [ ] 查看角色状态更新是否正确

---

## 最佳实践

1. **分批生成**：每次生成 5-10 章，避免一次性生成过多
2. **双模型配置**：写作模型和审核模型使用不同配置
3. **定期检查**：每完成一批次运行一致性检查
4. **错误处理**：使用 `--clear-errors` 清理错误状态
5. **快照备份**：`state/` 目录是恢复关键，定期备份