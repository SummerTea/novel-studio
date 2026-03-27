# 章节文件命名格式改造设计

## 背景

当前章节文件命名格式为 `chapter_0001.txt`，无法直观识别章节内容。用户希望改为 `N_章节名称.txt` 格式，便于文件管理和内容识别。

## 需求

1. 新文件名格式：`0001_章节名称.txt`（四位补零）
2. 章节名称来源于 `directory.txt` 中的 `## 第N章 - 章节名称` 行
3. 特殊字符（`-`、`/`、`\` 等）替换为下划线
4. 不需要向后兼容旧格式

## 改造范围

### 新增文件

**`novel_studio/utils/naming.py`**

```python
import re
from pathlib import Path

def sanitize_chapter_title(title: str) -> str:
    """清理章节名称中的特殊字符。
    
    Args:
        title: 原始章节名称
        
    Returns:
        清理后的章节名称，特殊字符替换为下划线
    """
    ...

def get_chapter_title(directory_content: str, chapter_num: int) -> str:
    """从 directory.txt 提取章节标题。
    
    Args:
        directory_content: directory.txt 的内容
        chapter_num: 章节号
        
    Returns:
        章节标题，未找到返回 "未命名"
    """
    ...

def format_chapter_filename(chapter_num: int, title: str) -> str:
    """生成章节文件名。
    
    Args:
        chapter_num: 章节号 (1-9999)
        title: 章节标题
        
    Returns:
        格式化的文件名，如 "0001_废物最后的尊严.txt"
    """
    ...

def parse_chapter_filename(filename: str) -> tuple[int, str] | None:
    """解析章节文件名。
    
    Args:
        filename: 文件名
        
    Returns:
        (章节号, 标题) 或 None（如果格式不匹配）
    """
    ...

def format_draft_filename(chapter_num: int, title: str) -> str:
    """生成 draft 文件名。
    
    Returns:
        格式化的 draft 文件名，如 "0001_废物最后的尊严_draft.txt"
    """
    ...

def find_chapter_file(chapters_dir: Path, chapter_num: int) -> Path | None:
    """查找章节文件。
    
    Args:
        chapters_dir: 章节目录
        chapter_num: 章节号
        
    Returns:
        文件路径或 None
    """
    ...
```

### 修改文件

#### 1. `novel_studio/agents/chapter.py`

**改动点：**

1. `DRAFT_FILENAME` 常量改为函数调用
2. `_parse_chapter_metadata()` 增加标题提取
3. `_read_previous_chapters()` 使用新的文件查找逻辑
4. `WriterAgent.write()` 使用新命名格式

**关键修改：**

```python
# 之前
chapter_path = chapters_dir / f"chapter_{i:04d}.txt"
draft_filename = DRAFT_FILENAME.format(chapter_num=chapter_num)

# 之后
from novel_studio.utils.naming import (
    format_chapter_filename,
    format_draft_filename,
    find_chapter_file,
    get_chapter_title,
)

# 读取时使用 find_chapter_file
chapter_path = find_chapter_file(chapters_dir, i)
# 生成时使用 format_chapter_filename
draft_filename = format_draft_filename(chapter_num, title)
```

#### 2. `novel_studio/agents/orchestrator.py`

**改动点：**

1. `generate_single_chapter()` 使用新命名格式
2. `save_snapshot()` 文件名（可选，建议保持不变）

**关键修改：**

```python
# 之前
chapter_path = chapters_dir / f"chapter_{chapter_num:04d}.txt"

# 之后
from novel_studio.utils.naming import format_chapter_filename

title = get_chapter_title(directory_content, chapter_num)
chapter_path = chapters_dir / format_chapter_filename(chapter_num, title)
```

#### 3. `novel_studio/agents/consistency.py`

**改动点：**

1. `check_consistency()` 章节路径查找

```python
# 之前
chapter_path = chapters_dir / f"chapter_{i:04d}.txt"

# 之后
from novel_studio.utils.naming import find_chapter_file

chapter_path = find_chapter_file(chapters_dir, i)
```

#### 4. `novel_studio/cli/commands/generate.py`

**改动点：**

1. 文件路径引用使用新命名格式

#### 5. `novel_studio/cli/commands/status.py`

**改动点：**

1. 章节统计逻辑使用 `find_chapter_file` 或 glob 模式

```python
# 之前
len(list(chapters_dir.glob("chapter_*.txt")))

# 之后
len(list(chapters_dir.glob("*_*.txt")))  # 或者使用 find_chapter_file
```

## 数据流

```
directory.txt
    │
    ▼ get_chapter_title()
章节标题 ("废物最后的尊严")
    │
    ▼ sanitize_chapter_title()
清理后的标题 ("废物最后的尊严")
    │
    ▼ format_chapter_filename(1, title)
文件名 ("0001_废物最后的尊严.txt")
```

## 测试策略

### 单元测试

**`tests/test_utils/test_naming.py`**

```python
def test_sanitize_chapter_title():
    assert sanitize_chapter_title("废物-最后的尊严") == "废物_最后的尊严"
    assert sanitize_chapter_title("最终/决战") == "最终_决战"

def test_get_chapter_title():
    content = "## 第1章 - 废物最后的尊严\n..."
    assert get_chapter_title(content, 1) == "废物最后的尊严"

def test_format_chapter_filename():
    assert format_chapter_filename(1, "废物最后的尊严") == "0001_废物最后的尊严.txt"
    assert format_chapter_filename(100, "最终决战") == "0100_最终决战.txt"

def test_parse_chapter_filename():
    assert parse_chapter_filename("0001_废物最后的尊严.txt") == (1, "废物最后的尊严")
    assert parse_chapter_filename("invalid.txt") is None

def test_find_chapter_file(tmp_path):
    # 创建测试文件
    (tmp_path / "0001_测试章节.txt").write_text("content")
    
    # 查找
    result = find_chapter_file(tmp_path, 1)
    assert result.name == "0001_测试章节.txt"
```

### 集成测试

更新 `tests/test_agents/test_chapter.py` 和 `tests/test_cli/test_generate.py` 中的文件路径断言。

## 迁移指南

对于已有项目，需要手动重命名章节文件：

```bash
# 示例迁移脚本
for f in chapters/chapter_*.txt; do
    num=$(basename "$f" | sed 's/chapter_\([0-9]*\).txt/\1/')
    # 需要从 directory.txt 获取标题
    # mv "$f" "chapters/${num}_${title}.txt"
done
```

## 风险评估

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 文件名过长 | 某些系统限制 255 字符 | 截断标题，保留前 50 字符 |
| 标题重复 | 文件名冲突 | 极低风险，directory.txt 生成时已确保唯一 |
| 特殊字符遗漏 | 文件系统错误 | 使用白名单字符集 |

## 实施计划

1. 创建 `utils/naming.py` 并实现所有函数
2. 编写单元测试
3. 修改 `chapter.py`
4. 修改 `orchestrator.py`
5. 修改 `consistency.py`
6. 修改 CLI 命令
7. 更新集成测试
8. 更新文档