# 章节文件命名格式改造实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将章节文件名从 `chapter_0001.txt` 改为 `0001_章节名称.txt` 格式

**Architecture:** 新增 `utils/naming.py` 集中处理命名逻辑，修改 `chapter.py`、`orchestrator.py`、`consistency.py`、`generate.py`、`status.py` 使用新命名模块

**Tech Stack:** Python 3.11+, re, pathlib, pytest

---

## File Structure

| 文件 | 操作 | 职责 |
|------|------|------|
| `novel_studio/utils/naming.py` | 创建 | 命名工具函数 |
| `tests/test_utils/test_naming.py` | 创建 | 命名模块单元测试 |
| `novel_studio/agents/chapter.py` | 修改 | WriterAgent 使用新命名 |
| `novel_studio/agents/orchestrator.py` | 修改 | write_chapter 使用新命名 |
| `novel_studio/agents/consistency.py` | 修改 | _read_chapters 使用 find_chapter_file |
| `novel_studio/cli/commands/generate.py` | 修改 | 输出路径使用新命名 |
| `novel_studio/cli/commands/status.py` | 修改 | 章节统计使用新 glob |

---

### Task 1: 创建命名工具模块

**Files:**
- Create: `novel_studio/utils/naming.py`
- Test: `tests/test_utils/test_naming.py`

- [ ] **Step 1: 编写 sanitize_chapter_title 测试**

```python
# tests/test_utils/test_naming.py
import pytest
from novel_studio.utils.naming import sanitize_chapter_title


def test_sanitize_chapter_title_replaces_special_chars():
    assert sanitize_chapter_title("废物-最后的尊严") == "废物_最后的尊严"
    assert sanitize_chapter_title("最终/决战") == "最终_决战"
    assert sanitize_chapter_title("章节\\名称") == "章节_名称"
    assert sanitize_chapter_title("test:file?name*") == "test_file_name_"


def test_sanitize_chapter_title_preserves_normal_chars():
    assert sanitize_chapter_title("废物最后的尊严") == "废物最后的尊严"
    assert sanitize_chapter_title("Chapter 1") == "Chapter 1"


def test_sanitize_chapter_title_truncates_long_title():
    long_title = "a" * 100
    result = sanitize_chapter_title(long_title, max_length=50)
    assert len(result) == 50


def test_sanitize_chapter_title_handles_empty():
    assert sanitize_chapter_title("") == "未命名"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
poetry run pytest tests/test_utils/test_naming.py -v
```

Expected: FAIL (module not found)

- [ ] **Step 3: 实现 sanitize_chapter_title**

```python
# novel_studio/utils/naming.py
import re
from pathlib import Path


def sanitize_chapter_title(title: str, max_length: int = 50) -> str:
    """清理章节名称中的特殊字符。

    使用白名单字符集，仅保留中文、英文、数字、空格和下划线。

    Args:
        title: 原始章节名称
        max_length: 最大长度，超过则截断

    Returns:
        清理后的章节名称
    """
    if not title or not title.strip():
        return "未命名"

    # 白名单: 中文、英文、数字、空格
    sanitized = re.sub(r"[^\u4e00-\u9fa5a-zA-Z0-9\s]", "_", title)

    # 将空格替换为下划线
    sanitized = sanitized.replace(" ", "_")

    # 合并连续下划线
    sanitized = re.sub(r"_+", "_", sanitized)

    # 去除首尾下划线
    sanitized = sanitized.strip("_")

    # 截断
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length].rstrip("_")

    return sanitized or "未命名"
```

- [ ] **Step 4: 运行测试确认通过**

```bash
poetry run pytest tests/test_utils/test_naming.py::test_sanitize_chapter_title -v
```

Expected: PASS

---

### Task 2: 实现 get_chapter_title 函数

**Files:**
- Modify: `novel_studio/utils/naming.py`
- Test: `tests/test_utils/test_naming.py`

- [ ] **Step 1: 编写测试**

```python
# tests/test_utils/test_naming.py (追加)
from novel_studio.utils.naming import get_chapter_title


def test_get_chapter_title_extracts_title():
    content = "## 第1章 - 废物最后的尊严\n\n- 章节定位：角色/事件"
    assert get_chapter_title(content, 1) == "废物最后的尊严"


def test_get_chapter_title_handles_different_formats():
    content1 = "## 第1章 - 测试标题"
    assert get_chapter_title(content1, 1) == "测试标题"

    content2 = "## 第10章-最终决战"
    assert get_chapter_title(content2, 10) == "最终决战"

    content3 = "## 第100章 - 带空格 - 副标题"
    assert get_chapter_title(content3, 100) == "带空格 - 副标题"


def test_get_chapter_title_returns_default_when_not_found():
    content = "## 第2章 - 其他章节"
    assert get_chapter_title(content, 1) == "未命名"

    assert get_chapter_title("", 1) == "未命名"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
poetry run pytest tests/test_utils/test_naming.py::test_get_chapter_title -v
```

- [ ] **Step 3: 实现函数**

```python
# novel_studio/utils/naming.py (追加)
def get_chapter_title(directory_content: str, chapter_num: int) -> str:
    """从 directory.txt 提取章节标题。

    支持格式：
    - "## 第N章 - 标题"
    - "## 第N章-标题"

    Args:
        directory_content: directory.txt 的内容
        chapter_num: 章节号

    Returns:
        章节标题，未找到返回 "未命名"
    """
    if not directory_content:
        return "未命名"

    # 匹配 "## 第N章 - 标题" 或 "## 第N章-标题"
    pattern = rf"## 第{chapter_num}章\s*-\s*(.+?)(?:\n|$)"
    match = re.search(pattern, directory_content)
    if match:
        return match.group(1).strip()

    return "未命名"
```

- [ ] **Step 4: 运行测试确认通过**

```bash
poetry run pytest tests/test_utils/test_naming.py::test_get_chapter_title -v
```

---

### Task 3: 实现 format_chapter_filename 和相关函数

**Files:**
- Modify: `novel_studio/utils/naming.py`
- Test: `tests/test_utils/test_naming.py`

- [ ] **Step 1: 编写测试**

```python
# tests/test_utils/test_naming.py (追加)
from novel_studio.utils.naming import (
    format_chapter_filename,
    format_draft_filename,
    parse_chapter_filename,
)


def test_format_chapter_filename():
    assert format_chapter_filename(1, "废物最后的尊严") == "0001_废物最后的尊严.txt"
    assert format_chapter_filename(10, "测试") == "0010_测试.txt"
    assert format_chapter_filename(100, "最终决战") == "0100_最终决战.txt"
    assert format_chapter_filename(9999, "end") == "9999_end.txt"


def test_format_draft_filename():
    assert format_draft_filename(1, "测试") == "0001_测试_draft.txt"
    assert format_draft_filename(100, "final") == "0100_final_draft.txt"


def test_parse_chapter_filename():
    assert parse_chapter_filename("0001_废物最后的尊严.txt") == (1, "废物最后的尊严")
    assert parse_chapter_filename("0100_最终决战.txt") == (100, "最终决战")
    assert parse_chapter_filename("invalid.txt") is None
    assert parse_chapter_filename("chapter_0001.txt") is None
```

- [ ] **Step 2: 运行测试确认失败**

```bash
poetry run pytest tests/test_utils/test_naming.py::test_format_chapter_filename -v
```

- [ ] **Step 3: 实现函数**

```python
# novel_studio/utils/naming.py (追加)
def format_chapter_filename(chapter_num: int, title: str) -> str:
    """生成章节文件名。

    Args:
        chapter_num: 章节号 (1-9999)
        title: 章节标题

    Returns:
        格式化的文件名，如 "0001_废物最后的尊严.txt"
    """
    sanitized = sanitize_chapter_title(title)
    return f"{chapter_num:04d}_{sanitized}.txt"


def format_draft_filename(chapter_num: int, title: str) -> str:
    """生成 draft 文件名。

    Args:
        chapter_num: 章节号
        title: 章节标题

    Returns:
        格式化的 draft 文件名
    """
    sanitized = sanitize_chapter_title(title)
    return f"{chapter_num:04d}_{sanitized}_draft.txt"


def parse_chapter_filename(filename: str) -> tuple[int, str] | None:
    """解析章节文件名。

    Args:
        filename: 文件名（不含路径）

    Returns:
        (章节号, 标题) 或 None（如果格式不匹配）
    """
    pattern = r"^(\d{4})_(.+?)\.txt$"
    match = re.match(pattern, filename)
    if match:
        chapter_num = int(match.group(1))
        title = match.group(2)
        # 去除 _draft 后缀（如果存在）
        if title.endswith("_draft"):
            title = title[:-6]
        return (chapter_num, title)
    return None
```

- [ ] **Step 4: 运行测试确认通过**

```bash
poetry run pytest tests/test_utils/test_naming.py -v
```

---

### Task 4: 实现 find_chapter_file 函数

**Files:**
- Modify: `novel_studio/utils/naming.py`
- Test: `tests/test_utils/test_naming.py`

- [ ] **Step 1: 编写测试**

```python
# tests/test_utils/test_naming.py (追加)
from pathlib import Path
from novel_studio.utils.naming import find_chapter_file


def test_find_chapter_file_finds_existing(tmp_path: Path):
    (tmp_path / "0001_测试章节.txt").write_text("content")

    result = find_chapter_file(tmp_path, 1)
    assert result is not None
    assert result.name == "0001_测试章节.txt"


def test_find_chapter_file_returns_none_when_not_found(tmp_path: Path):
    result = find_chapter_file(tmp_path, 999)
    assert result is None


def test_find_chapter_file_ignores_draft_files(tmp_path: Path):
    (tmp_path / "0001_测试_draft.txt").write_text("draft")

    result = find_chapter_file(tmp_path, 1)
    assert result is None
```

- [ ] **Step 2: 运行测试确认失败**

```bash
poetry run pytest tests/test_utils/test_naming.py::test_find_chapter_file -v
```

- [ ] **Step 3: 实现函数**

```python
# novel_studio/utils/naming.py (追加)
def find_chapter_file(chapters_dir: Path, chapter_num: int) -> Path | None:
    """查找章节文件。

    Args:
        chapters_dir: 章节目录
        chapter_num: 章节号

    Returns:
        文件路径或 None（不包括 draft 文件）
    """
    if not chapters_dir.exists():
        return None

    # 匹配 "NNNN_*.txt" 但排除 *_draft.txt
    pattern = f"{chapter_num:04d}_*.txt"
    for file in chapters_dir.glob(pattern):
        if not file.name.endswith("_draft.txt"):
            return file

    return None
```

- [ ] **Step 4: 运行测试确认通过**

```bash
poetry run pytest tests/test_utils/test_naming.py -v
```

- [ ] **Step 5: 提交命名模块**

```bash
git add novel_studio/utils/naming.py tests/test_utils/test_naming.py
git commit -m "feat: add naming module for chapter filename formatting"
```

---

### Task 5: 修改 chapter.py 使用新命名

**Files:**
- Modify: `novel_studio/agents/chapter.py`

- [ ] **Step 1: 添加导入**

在文件顶部添加：

```python
from novel_studio.utils.naming import (
    format_draft_filename,
    find_chapter_file,
    get_chapter_title,
)
```

- [ ] **Step 2: 删除 DRAFT_FILENAME 常量**

删除第 106 行：
```python
DRAFT_FILENAME = "chapter_{chapter_num:04d}_draft.txt"
```

- [ ] **Step 3: 修改 _read_previous_chapters 函数**

将第 234 行：
```python
chapter_path = chapters_dir / f"chapter_{i:04d}.txt"
```

改为：
```python
chapter_path = find_chapter_file(chapters_dir, i)
if chapter_path is None:
    continue
```

- [ ] **Step 4: 修改 WriterAgent.write 方法**

将第 346 行：
```python
draft_filename = DRAFT_FILENAME.format(chapter_num=chapter_num)
```

改为：
```python
directory_path = project_path / "directory.txt"
directory_content = directory_path.read_text(encoding="utf-8") if directory_path.exists() else ""
title = get_chapter_title(directory_content, chapter_num)
draft_filename = format_draft_filename(chapter_num, title)
```

- [ ] **Step 5: 修改 get_draft_path 方法**

将第 413-415 行：
```python
return (
    project_path / "chapters" / DRAFT_FILENAME.format(chapter_num=chapter_num)
)
```

改为：
```python
directory_path = project_path / "directory.txt"
directory_content = directory_path.read_text(encoding="utf-8") if directory_path.exists() else ""
title = get_chapter_title(directory_content, chapter_num)
return project_path / "chapters" / format_draft_filename(chapter_num, title)
```

- [ ] **Step 6: 修改 AuditorAgent.check_quality 方法**

将第 479-483 行：
```python
draft_path = (
    project_path
    / "chapters"
    / DRAFT_FILENAME.format(chapter_num=chapter_num)
)
```

改为：
```python
directory_path = project_path / "directory.txt"
directory_content = directory_path.read_text(encoding="utf-8") if directory_path.exists() else ""
title = get_chapter_title(directory_content, chapter_num)
draft_path = project_path / "chapters" / format_draft_filename(chapter_num, title)
```

- [ ] **Step 7: 修改 AuditorAgent.batch_finalize 方法**

将第 724 行：
```python
chapter_path = chapters_dir / f"chapter_{i:04d}.txt"
if chapter_path.exists():
```

改为：
```python
chapter_path = find_chapter_file(chapters_dir, i)
if chapter_path is not None:
```

- [ ] **Step 8: 运行测试**

```bash
poetry run pytest tests/test_agents/test_chapter.py -v
```

- [ ] **Step 9: 提交**

```bash
git add novel_studio/agents/chapter.py
git commit -m "refactor: use new naming module in chapter.py"
```

---

### Task 6: 修改 orchestrator.py 使用新命名

**Files:**
- Modify: `novel_studio/agents/orchestrator.py`

- [ ] **Step 1: 添加导入**

在文件顶部添加：
```python
from novel_studio.utils.naming import format_chapter_filename, get_chapter_title
```

- [ ] **Step 2: 修改 write_chapter 方法**

将第 251 行：
```python
chapter_path = chapters_dir / f"chapter_{chapter_num:04d}.txt"
```

改为：
```python
directory_path = project_path / "directory.txt"
directory_content = directory_path.read_text(encoding="utf-8") if directory_path.exists() else ""
title = get_chapter_title(directory_content, chapter_num)
chapter_path = chapters_dir / format_chapter_filename(chapter_num, title)
```

- [ ] **Step 3: 运行测试**

```bash
poetry run pytest tests/test_agents/ -v
```

- [ ] **Step 4: 提交**

```bash
git add novel_studio/agents/orchestrator.py
git commit -m "refactor: use new naming module in orchestrator.py"
```

---

### Task 7: 修改 consistency.py 使用新命名

**Files:**
- Modify: `novel_studio/agents/consistency.py`

- [ ] **Step 1: 添加导入**

在文件顶部添加：
```python
from novel_studio.utils.naming import find_chapter_file
```

- [ ] **Step 2: 修改 _read_chapters 方法**

将第 134 行：
```python
chapter_path = chapters_dir / f"chapter_{i:04d}.txt"
if chapter_path.exists():
```

改为：
```python
chapter_path = find_chapter_file(chapters_dir, i)
if chapter_path is not None:
```

- [ ] **Step 3: 运行测试**

```bash
poetry run pytest tests/test_agents/test_consistency.py -v
```

- [ ] **Step 4: 提交**

```bash
git add novel_studio/agents/consistency.py
git commit -m "refactor: use new naming module in consistency.py"
```

---

### Task 8: 修改 generate.py 使用新命名

**Files:**
- Modify: `novel_studio/cli/commands/generate.py`

- [ ] **Step 1: 添加导入**

在文件顶部添加：
```python
from novel_studio.utils.naming import format_chapter_filename, get_chapter_title, find_chapter_file
```

- [ ] **Step 2: 修改第 216 行**

将：
```python
chapter_file = (
    project_path / "chapters" / f"chapter_{chapter_num:04d}.txt"
)
```

改为：
```python
directory_path = project_path / "directory.txt"
directory_content = directory_path.read_text(encoding="utf-8") if directory_path.exists() else ""
title = get_chapter_title(directory_content, chapter_num)
chapter_file = project_path / "chapters" / format_chapter_filename(chapter_num, title)
```

- [ ] **Step 3: 修改第 258 行**

将：
```python
chapter_file = chapters_dir / f"chapter_{i:04d}.txt"
if chapter_file.exists():
```

改为：
```python
chapter_file = find_chapter_file(chapters_dir, i)
if chapter_file is not None:
```

- [ ] **Step 4: 运行测试**

```bash
poetry run pytest tests/test_cli/test_generate.py -v
```

- [ ] **Step 5: 提交**

```bash
git add novel_studio/cli/commands/generate.py
git commit -m "refactor: use new naming module in generate.py"
```

---

### Task 9: 修改 status.py 使用新命名

**Files:**
- Modify: `novel_studio/cli/commands/status.py`

- [ ] **Step 1: 修改章节统计逻辑**

将第 61-64 行：
```python
chapters_count = (
    len(list(chapters_dir.glob("chapter_*.txt")))
    if chapters_dir.exists()
    else 0
)
```

改为：
```python
chapters_count = (
    len([f for f in chapters_dir.glob("*_*.txt") if not f.name.endswith("_draft.txt")])
    if chapters_dir.exists()
    else 0
)
```

- [ ] **Step 2: 运行测试**

```bash
poetry run pytest tests/test_cli/test_status.py -v
```

- [ ] **Step 3: 提交**

```bash
git add novel_studio/cli/commands/status.py
git commit -m "refactor: update chapter counting in status.py"
```

---

### Task 10: 运行完整测试套件并提交

- [ ] **Step 1: 运行所有测试**

```bash
poetry run pytest -v
```

- [ ] **Step 2: 运行 lint 和类型检查**

```bash
poetry run ruff check . --fix && poetry run ruff format . && poetry run mypy novel_studio/
```

- [ ] **Step 3: 最终提交**

```bash
git add -A
git commit -m "feat: change chapter filename format to NNNN_章节名称.txt"
```

---

## Summary

| Task | 描述 | 文件数 |
|------|------|--------|
| 1-4 | 创建 naming.py 模块和测试 | 2 (新) |
| 5 | 修改 chapter.py | 1 |
| 6 | 修改 orchestrator.py | 1 |
| 7 | 修改 consistency.py | 1 |
| 8 | 修改 generate.py | 1 |
| 9 | 修改 status.py | 1 |
| 10 | 测试和提交 | - |

**总计:** 修改 5 个文件，新增 2 个文件