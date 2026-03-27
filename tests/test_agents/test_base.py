"""Tests for base agent."""

import pytest

from novel_studio.agents.base import AgentResult


def test_agent_result_success():
    result = AgentResult(status="success", content="test content")
    assert result.status == "success"
    assert result.content == "test content"
    assert result.errors == []


def test_agent_result_with_errors():
    result = AgentResult(
        status="failed",
        content="",
        errors=["Error 1", "Error 2"],
    )
    assert result.status == "failed"
    assert len(result.errors) == 2


class TestAgentResultExtension:
    def test_agent_result_with_phase(self):
        result = AgentResult(
            status="needs_input",
            content="test content",
            phase="architecture",
            waiting_for="user_review",
        )
        assert result.phase == "architecture"
        assert result.waiting_for == "user_review"

    def test_agent_result_phase_none_by_default(self):
        result = AgentResult(status="success")
        assert result.phase is None
        assert result.waiting_for is None

    def test_agent_result_invalid_status_raises(self):
        with pytest.raises(Exception):
            AgentResult(status="invalid")


def test_agent_result_accepts_chapter_generation_phase():
    result = AgentResult(
        status="success",
        content="test",
        phase="chapter_generation",
    )
    assert result.phase == "chapter_generation"


def test_agent_result_accepts_finalize_phase():
    result = AgentResult(
        status="success",
        content="test",
        phase="finalize",
    )
    assert result.phase == "finalize"
