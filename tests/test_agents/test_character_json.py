from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from novel_studio.agents.chapter import (
    CharacterStateParseError,
    clean_json_output,
    try_fix_json,
    parse_character_json,
)


class TestCleanJsonOutput:
    def test_removes_markdown_blocks(self):
        raw = '```json\n{"name": "value"}\n```'
        result = clean_json_output(raw)
        assert result == '{"name": "value"}'

    def test_removes_markdown_without_lang(self):
        raw = '```\n{"name": "value"}\n```'
        result = clean_json_output(raw)
        assert result == '{"name": "value"}'

    def test_no_markdown(self):
        raw = '{"name": "value"}'
        result = clean_json_output(raw)
        assert result == '{"name": "value"}'


class TestTryFixJson:
    def test_fix_trailing_comma(self):
        broken = '{"items": ["a", "b",]}'
        result = try_fix_json(broken, "trailing comma")
        assert result == {"items": ["a", "b"]}

    def test_fix_single_quotes(self):
        broken = "{'name': 'value'}"
        result = try_fix_json(broken, "single quotes")
        assert result == {"name": "value"}

    def test_extract_json_object(self):
        broken = 'Some text {"name": "value"} more text'
        result = try_fix_json(broken, "extract")
        assert result == {"name": "value"}

    def test_unfixable_returns_none(self):
        broken = "not json at all"
        result = try_fix_json(broken, "unfixable")
        assert result is None


class TestParseCharacterJson:
    def test_valid_json(self):
        raw = '{"林风": {"location": "青云宗", "items": [], "abilities": "", "status": "", "relationships": {}, "recent_events": [], "faction": "", "skills": [], "appearance": "", "personality": "", "background": "", "goals": ""}}'
        result = parse_character_json(raw)
        assert "林风" in result
        assert result["林风"]["location"] == "青云宗"

    def test_json_with_markdown(self):
        raw = '```json\n{"张三": {"location": "", "items": [], "abilities": "", "status": "", "relationships": {}, "recent_events": [], "faction": "", "skills": [], "appearance": "", "personality": "", "background": "", "goals": ""}}\n```'
        result = parse_character_json(raw)
        assert "张三" in result

    def test_invalid_json_raises(self):
        raw = "not valid json"
        with pytest.raises(CharacterStateParseError):
            parse_character_json(raw)

    def test_invalid_structure_raises(self):
        raw = '["not", "an", "object"]'
        with pytest.raises(CharacterStateParseError):
            parse_character_json(raw)

    def test_invalid_character_state_raises(self):
        raw = '{"林风": {"location": 123}}'
        with pytest.raises(CharacterStateParseError):
            parse_character_json(raw)


class TestUpdateCharacterState:
    def test_successful_update(self, tmp_path: Path):
        from novel_studio.agents.chapter import AuditorAgent

        agent = AuditorAgent()

        with patch("novel_studio.agents.chapter.create_llm") as mock_llm:
            mock_response = MagicMock()
            mock_response.content = '{"林风": {"location": "青云宗", "items": ["剑"], "abilities": "筑基", "status": "修炼", "relationships": {}, "recent_events": [{"chapter": 1, "description": "开始修炼"}], "faction": "青云宗", "skills": [], "appearance": "", "personality": "", "background": "", "goals": ""}}'
            mock_llm.return_value.invoke.return_value = mock_response

            result = agent.update_character_state(tmp_path, 1, "章节内容")

            assert "林风" in result
            assert result["林风"]["location"] == "青云宗"

            json_path = tmp_path / "character_state.json"
            assert json_path.exists()

    def test_retry_on_parse_failure(self, tmp_path: Path):
        from novel_studio.agents.chapter import AuditorAgent

        agent = AuditorAgent()

        with patch("novel_studio.agents.chapter.create_llm") as mock_llm:
            mock_response_bad = MagicMock()
            mock_response_bad.content = "invalid json"

            mock_response_good = MagicMock()
            mock_response_good.content = '{"林风": {"location": "", "items": [], "abilities": "", "status": "", "relationships": {}, "recent_events": [], "faction": "", "skills": [], "appearance": "", "personality": "", "background": "", "goals": ""}}'

            mock_llm.return_value.invoke.side_effect = [
                mock_response_bad,
                mock_response_good,
            ]

            result = agent.update_character_state(tmp_path, 1, "章节内容")

            assert "林风" in result
            assert mock_llm.return_value.invoke.call_count == 2
