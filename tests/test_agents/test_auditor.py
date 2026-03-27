"""Tests for AuditorAgent."""

from pathlib import Path
from unittest.mock import MagicMock, patch


from novel_studio.agents.chapter import AuditorAgent


class TestWordCountCheck:
    """Tests for check_word_count method."""

    def test_check_word_count_passes_exact_match(self):
        agent = AuditorAgent()
        result = agent.check_word_count(3000, 3000, tolerance=0.15)
        assert result.passed is True
        assert result.actual_words == 3000
        assert result.target_words == 3000

    def test_check_word_count_passes_within_tolerance_lower(self):
        agent = AuditorAgent()
        result = agent.check_word_count(3000, 2550, tolerance=0.15)
        assert result.passed is True
        assert result.actual_words == 2550

    def test_check_word_count_passes_within_tolerance_upper(self):
        agent = AuditorAgent()
        result = agent.check_word_count(3000, 3450, tolerance=0.15)
        assert result.passed is True
        assert result.actual_words == 3450

    def test_check_word_count_fails_below_tolerance(self):
        agent = AuditorAgent()
        result = agent.check_word_count(3000, 2549, tolerance=0.15)
        assert result.passed is False
        assert result.actual_words == 2549

    def test_check_word_count_fails_above_tolerance(self):
        agent = AuditorAgent()
        result = agent.check_word_count(3000, 3451, tolerance=0.15)
        assert result.passed is False
        assert result.actual_words == 3451

    def test_check_word_count_returns_actual_count(self):
        agent = AuditorAgent()
        result = agent.check_word_count(3000, 2800, tolerance=0.15)
        assert result.actual_words == 2800
        assert result.target_words == 3000

    def test_check_word_count_calculates_bounds(self):
        agent = AuditorAgent()
        result = agent.check_word_count(3000, 2800, tolerance=0.15)
        assert result.tolerance == 0.15
        assert result.min_words == 2550
        assert result.max_words == 3450


class TestCheckQuality:
    """Tests for check_quality method."""

    def test_check_quality_parses_pass_result(self, tmp_path: Path):
        agent = AuditorAgent()
        chapter_content = "测试章节内容"

        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = """## 稽核结果

### 核心检查
- 角色状态一致: PASS - 符合
- 剧情连贯: PASS - 符合
- 伏笔执行: PASS - 符合
- 戏剧张力: PASS - 符合
- 章末钩子: PASS - 符合
- 无效章节: PASS - 符合

### 质量评估
- 情绪推进: 4
- 对话辨识度: 3
- 场景记忆点: 4
- 人物弧线推进: 3
- 关系线推进: 4
- 高潮密度匹配: 4

### 总结
- 稽核结果: PASS
- 核心问题: 无
- 改进建议: 无"""

        with patch("novel_studio.agents.chapter.create_llm", return_value=mock_llm):
            result = agent.check_quality(tmp_path, 1, chapter_content)

        assert result.passed is True
        assert result.word_count is None
        assert len(result.core_issues) == 0

    def test_check_quality_parses_fail_result(self, tmp_path: Path):
        agent = AuditorAgent()
        chapter_content = "测试章节内容"

        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = """## 稽核结果

### 核心检查
- 角色状态一致: FAIL - 角色位置不一致
- 剧情连贯: PASS - 符合
- 伏笔执行: PASS - 符合
- 戏剧张力: PASS - 符合
- 章末钩子: PASS - 符合
- 无效章节: PASS - 符合

### 质量评估
- 情绪推进: 3
- 对话辨识度: 2
- 场景记忆点: 3
- 人物弧线推进: 2
- 关系线推进: 3
- 高潮密度匹配: 3

### 总结
- 稽核结果: FAIL
- 核心问题: 角色位置不一致
- 改进建议: 修正角色位置描述"""

        with patch("novel_studio.agents.chapter.create_llm", return_value=mock_llm):
            result = agent.check_quality(tmp_path, 1, chapter_content)

        assert result.passed is False
        assert len(result.core_issues) == 1
        assert "角色状态一致" in result.core_issues[0]
        assert "角色位置不一致" in result.core_issues[0]

    def test_check_quality_extracts_scores(self, tmp_path: Path):
        agent = AuditorAgent()
        chapter_content = "测试章节内容"

        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = """## 稽核结果

### 核心检查
- 角色状态一致: PASS - 符合
- 剧情连贯: PASS - 符合
- 伏笔执行: PASS - 符合
- 戏剧张力: PASS - 符合
- 章末钩子: PASS - 符合
- 无效章节: PASS - 符合

### 质量评估
- 情绪推进: 4
- 对话辨识度: 5
- 场景记忆点: 4
- 人物弧线推进: 3
- 关系线推进: 4
- 高潮密度匹配: 5

### 总结
- 稽核结果: PASS
- 核心问题: 无
- 改进建议: 无"""

        with patch("novel_studio.agents.chapter.create_llm", return_value=mock_llm):
            result = agent.check_quality(tmp_path, 1, chapter_content)

        assert result.quality_scores["情绪推进"] == 4
        assert result.quality_scores["对话辨识度"] == 5
        assert result.quality_scores["场景记忆点"] == 4


class TestUpdateSummary:
    """Tests for update_summary method."""

    def test_update_summary_writes_to_file(self, tmp_path: Path):
        agent = AuditorAgent()
        chapter_content = "第1章的内容..."

        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = """# 全局摘要
更新时间：2024-01-01
当前进度：第 1 章 / 共 50 章

## 故事进展
这是故事摘要。

## 关键事件
1. 事件1 - 第1章

## 未解决的冲突
- 冲突1：始于第1章

## 伏笔状态
| 伏笔 | 状态 | 埋设 | 预期呼应 |
|-----|------|------|---------|
| 伏笔1 | 已埋设 | 第1章 | 第10章 |"""

        with patch("novel_studio.agents.chapter.create_llm", return_value=mock_llm):
            result = agent.update_summary(tmp_path, 1, chapter_content)

        summary_path = tmp_path / "global_summary.txt"
        assert summary_path.exists()
        assert "全局摘要" in result

    def test_update_summary_uses_existing_summary(self, tmp_path: Path):
        agent = AuditorAgent()
        (tmp_path / "global_summary.txt").write_text("已有摘要", encoding="utf-8")
        chapter_content = "第2章的内容..."

        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = "# 全局摘要\n更新摘要内容"

        with patch("novel_studio.agents.chapter.create_llm", return_value=mock_llm):
            result = agent.update_summary(tmp_path, 2, chapter_content)

        assert result == "# 全局摘要\n更新摘要内容"


class TestUpdateCharacterState:
    """Tests for update_character_state method."""

    def test_update_character_state_writes_to_file(self, tmp_path: Path):
        agent = AuditorAgent()
        chapter_content = "第1章内容..."

        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = '{"林风": {"location": "王都", "items": [], "abilities": "初级", "status": "正常", "relationships": {}, "recent_events": [{"chapter": 1, "description": "抵达王都"}], "faction": "", "skills": [], "appearance": "", "personality": "", "background": "", "goals": ""}}'

        with patch("novel_studio.agents.chapter.create_llm", return_value=mock_llm):
            result = agent.update_character_state(tmp_path, 1, chapter_content)

        state_path = tmp_path / "character_state.json"
        assert state_path.exists()
        assert "林风" in result
        assert result["林风"]["location"] == "王都"

    def test_update_character_state_uses_existing_state(self, tmp_path: Path):
        agent = AuditorAgent()
        (tmp_path / "character_state.json").write_text(
            '{"张三": {"location": "旧位置", "items": [], "abilities": "", "status": "", "relationships": {}, "recent_events": [], "faction": "", "skills": [], "appearance": "", "personality": "", "background": "", "goals": ""}}',
            encoding="utf-8",
        )
        chapter_content = "第2章内容..."

        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = '{"张三": {"location": "新位置", "items": [], "abilities": "", "status": "", "relationships": {}, "recent_events": [], "faction": "", "skills": [], "appearance": "", "personality": "", "background": "", "goals": ""}}'

        with patch("novel_studio.agents.chapter.create_llm", return_value=mock_llm):
            result = agent.update_character_state(tmp_path, 2, chapter_content)

        assert "张三" in result
        assert result["张三"]["location"] == "新位置"

    def test_update_character_state_migrates_txt_to_json(self, tmp_path: Path):
        agent = AuditorAgent()
        (tmp_path / "character_state.txt").write_text(
            "旧格式文本状态", encoding="utf-8"
        )
        chapter_content = "第1章内容..."

        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = '{"林风": {"location": "王都", "items": [], "abilities": "", "status": "", "relationships": {}, "recent_events": [], "faction": "", "skills": [], "appearance": "", "personality": "", "background": "", "goals": ""}}'

        with patch("novel_studio.agents.chapter.create_llm", return_value=mock_llm):
            agent.update_character_state(tmp_path, 1, chapter_content)

        json_path = tmp_path / "character_state.json"
        txt_path = tmp_path / "character_state.txt"
        assert json_path.exists()
        assert not txt_path.exists()


class TestBatchFinalize:
    """Tests for batch_finalize method."""

    def test_batch_finalize_reads_last_five_chapters(self, tmp_path: Path):
        agent = AuditorAgent()
        (tmp_path / "directory.txt").write_text("目录内容", encoding="utf-8")

        chapters_dir = tmp_path / "chapters"
        chapters_dir.mkdir()
        for i in range(1, 6):
            (chapters_dir / f"chapter_{i:04d}.txt").write_text(
                f"第{i}章内容", encoding="utf-8"
            )

        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = """## 批次定稿报告

### 风格漂移检查
- 叙述风格: 稳定
- 对话风格: 稳定
- 描写密度: 稳定
- 节奏密度: 稳定
- 文风稳定性: 稳定

### 风格漂移风险等级
无

### 伏笔执行状态
| 伏笔 | 计划 | 实际 | 状态 |
|-----|------|------|------|
| 测试伏笔 | 第1章埋设 | 第1章执行 | 符合 |

### 问题汇总
无

### 建议
无"""

        with patch("novel_studio.agents.chapter.create_llm", return_value=mock_llm):
            result = agent.batch_finalize(tmp_path, 5)

        assert "批次定稿报告" in result["report"]

    def test_batch_finalize_handles_insufficient_chapters(self, tmp_path: Path):
        agent = AuditorAgent()
        (tmp_path / "directory.txt").write_text("目录内容", encoding="utf-8")

        chapters_dir = tmp_path / "chapters"
        chapters_dir.mkdir()
        (chapters_dir / "chapter_0001.txt").write_text("第1章内容", encoding="utf-8")
        (chapters_dir / "chapter_0002.txt").write_text("第2章内容", encoding="utf-8")

        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = "## 批次定稿报告\n问题汇总: 无"

        with patch("novel_studio.agents.chapter.create_llm", return_value=mock_llm):
            result = agent.batch_finalize(tmp_path, 2)

        assert result["report"] is not None
