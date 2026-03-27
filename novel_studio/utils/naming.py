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

    sanitized = re.sub(r"[^\u4e00-\u9fa5a-zA-Z0-9\s]", "_", title)
    sanitized = sanitized.replace(" ", "_")
    sanitized = re.sub(r"_+", "_", sanitized)
    sanitized = sanitized.strip("_")

    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length].rstrip("_")

    return sanitized or "未命名"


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

    pattern = rf"## 第{chapter_num}章\s*-\s*(.+?)(?:\n|$)"
    match = re.search(pattern, directory_content)
    if match:
        return match.group(1).strip()

    return "未命名"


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
        if title.endswith("_draft"):
            title = title[:-6]
        return (chapter_num, title)
    return None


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

    pattern = f"{chapter_num:04d}_*.txt"
    for file in chapters_dir.glob(pattern):
        if not file.name.endswith("_draft.txt"):
            return file

    return None
