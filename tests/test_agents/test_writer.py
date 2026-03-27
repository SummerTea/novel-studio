import json
from pathlib import Path


from novel_studio.agents.chapter import WriterAgent


def test_build_context_reads_required_files(tmp_path: Path):
    (tmp_path / "architecture.txt").write_text("架构内容", encoding="utf-8")
    (tmp_path / "directory.txt").write_text("## 第1章 - 测试章节", encoding="utf-8")
    (tmp_path / "global_summary.txt").write_text("摘要", encoding="utf-8")
    (tmp_path / "character_state.txt").write_text("角色状态", encoding="utf-8")
    (tmp_path / "progress.json").write_text(
        json.dumps({"chapter_progress": {"total": 10}}), encoding="utf-8"
    )

    chapters_dir = tmp_path / "chapters"
    chapters_dir.mkdir()
    (chapters_dir / "0001_测试章节.txt").write_text("第1章内容", encoding="utf-8")

    agent = WriterAgent()
    context = agent.build_context(tmp_path, chapter_num=2, target_words=3000)

    assert "架构内容" in context["architecture_content"]
    assert "global_summary" in context
    assert "character_state" in context


def test_build_context_limits_previous_chapters(tmp_path: Path):
    (tmp_path / "architecture.txt").write_text("架构", encoding="utf-8")
    directory_content = "\n".join([f"## 第{i}章 - 第{i}章标题" for i in range(1, 7)])
    (tmp_path / "directory.txt").write_text(directory_content, encoding="utf-8")
    (tmp_path / "global_summary.txt").write_text("摘要", encoding="utf-8")
    (tmp_path / "character_state.txt").write_text("状态", encoding="utf-8")
    (tmp_path / "progress.json").write_text(
        json.dumps({"chapter_progress": {"total": 50}}), encoding="utf-8"
    )

    chapters_dir = tmp_path / "chapters"
    chapters_dir.mkdir()

    for i in range(1, 6):
        (chapters_dir / f"{i:04d}_第{i}章标题.txt").write_text(
            f"第{i}章", encoding="utf-8"
        )

    agent = WriterAgent()
    context = agent.build_context(tmp_path, chapter_num=6, target_words=3000)

    assert "第3章" in context["previous_chapters"]
    assert "第4章" in context["previous_chapters"]
    assert "第5章" in context["previous_chapters"]
