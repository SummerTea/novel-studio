from pathlib import Path
from novel_studio.utils.naming import (
    sanitize_chapter_title,
    get_chapter_title,
    format_chapter_filename,
    format_draft_filename,
    parse_chapter_filename,
    find_chapter_file,
)


def test_sanitize_chapter_title_replaces_special_chars():
    assert sanitize_chapter_title("废物-最后的尊严") == "废物_最后的尊严"
    assert sanitize_chapter_title("最终/决战") == "最终_决战"
    assert sanitize_chapter_title("章节\\名称") == "章节_名称"
    assert sanitize_chapter_title("test:file?name*") == "test_file_name"


def test_sanitize_chapter_title_preserves_normal_chars():
    assert sanitize_chapter_title("废物最后的尊严") == "废物最后的尊严"
    assert sanitize_chapter_title("Chapter 1") == "Chapter_1"


def test_sanitize_chapter_title_truncates_long_title():
    long_title = "a" * 100
    result = sanitize_chapter_title(long_title, max_length=50)
    assert len(result) == 50


def test_sanitize_chapter_title_handles_empty():
    assert sanitize_chapter_title("") == "未命名"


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
