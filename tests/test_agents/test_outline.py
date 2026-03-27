"""Tests for OutlineAgent."""

import json
from unittest.mock import MagicMock, patch

import pytest

from novel_studio.agents.outline import OutlineAgent


class TestOutlineAgentArchitecture:
    @pytest.fixture
    def agent(self):
        return OutlineAgent()

    @pytest.fixture
    def tmp_project(self, tmp_path):
        (tmp_path / "chapters").mkdir()
        return tmp_path

    def test_generate_architecture_returns_needs_input(self, agent, tmp_project):
        content = "# 核心种子\n这是一个测试架构\n# 角色动力学\ntest\n# 世界构建\ntest"
        (tmp_project / "architecture.txt").write_text(content)

        with patch("novel_studio.agents.outline._create_content_agent") as mock_create:
            mock_agent = MagicMock()
            mock_agent.invoke.return_value = {"messages": [{"content": content}]}
            mock_create.return_value = mock_agent

            result = agent.generate_architecture(
                project_path=tmp_project,
                topic="修仙",
                genre="玄幻",
                num_chapters=50,
                word_count=3000,
            )

        assert result.status == "needs_input"
        assert result.phase == "architecture"
        assert result.waiting_for == "user_review"
        assert "核心种子" in result.content

    def test_generate_architecture_initializes_project(self, agent, tmp_project):
        content = "# 核心种子\n测试架构\n# 角色动力学\ntest\n# 世界构建\ntest"
        (tmp_project / "architecture.txt").write_text(content)

        with patch("novel_studio.agents.outline._create_content_agent") as mock_create:
            mock_agent = MagicMock()
            mock_agent.invoke.return_value = {"messages": [{"content": content}]}
            mock_create.return_value = mock_agent

            agent.generate_architecture(
                project_path=tmp_project,
                topic="修仙",
                genre="玄幻",
                num_chapters=50,
                word_count=3000,
            )

        assert (tmp_project / "chapters").exists()
        assert (tmp_project / "progress.json").exists()

    def test_generate_architecture_writes_progress(self, agent, tmp_project):
        content = "# 核心种子\n测试架构\n# 角色动力学\ntest\n# 世界构建\ntest"
        (tmp_project / "architecture.txt").write_text(content)

        with patch("novel_studio.agents.outline._create_content_agent") as mock_create:
            mock_agent = MagicMock()
            mock_agent.invoke.return_value = {"messages": [{"content": content}]}
            mock_create.return_value = mock_agent

            agent.generate_architecture(
                project_path=tmp_project,
                topic="修仙",
                genre="玄幻",
                num_chapters=50,
                word_count=3000,
            )

        progress = json.loads((tmp_project / "progress.json").read_text())
        assert progress["phase_status"]["architecture"] == "IN_PROGRESS"

    def test_confirm_architecture_writes_files(self, agent, tmp_project):
        with patch(
            "novel_studio.agents.outline._extract_character_state"
        ) as mock_extract:
            mock_extract.return_value = "# 角色状态\n## 主角\n- 当前位置：未知"

            result = agent.confirm_architecture(
                project_path=tmp_project,
                architecture_content="# 核心种子\n测试架构",
                num_chapters=50,
                word_count=3000,
                genre="玄幻",
                approved=True,
            )

        assert result.status == "success"
        assert (tmp_project / "architecture.txt").exists()
        assert (tmp_project / "character_state.txt").exists()
        assert (tmp_project / "metadata.txt").exists()

    def test_confirm_architecture_updates_progress(self, agent, tmp_project):
        progress_data = {
            "current_phase": "architecture",
            "phase_status": {"architecture": "IN_PROGRESS"},
        }
        (tmp_project / "progress.json").write_text(json.dumps(progress_data))

        with patch(
            "novel_studio.agents.outline._extract_character_state"
        ) as mock_extract:
            mock_extract.return_value = "# 角色状态"

            agent.confirm_architecture(
                project_path=tmp_project,
                architecture_content="# 核心种子\n测试架构",
                num_chapters=50,
                word_count=3000,
                genre="玄幻",
                approved=True,
            )

        progress = json.loads((tmp_project / "progress.json").read_text())
        assert progress["phase_status"]["architecture"] == "COMPLETED"

    def test_confirm_architecture_not_approved_returns_needs_input(
        self, agent, tmp_project
    ):
        result = agent.confirm_architecture(
            project_path=tmp_project,
            architecture_content="# 核心种子\n测试架构",
            num_chapters=50,
            word_count=3000,
            genre="玄幻",
            approved=False,
            modifications="需要更多角色",
        )

        assert result.status == "needs_input"
        assert "需要更多角色" in result.metadata.get("modifications", "")


class TestOutlineAgentBlueprint:
    @pytest.fixture
    def agent(self):
        return OutlineAgent()

    @pytest.fixture
    def project_with_architecture(self, tmp_path):
        """Create a project with completed architecture."""
        (tmp_path / "chapters").mkdir()
        (tmp_path / "architecture.txt").write_text("# 核心种子\n测试架构")
        progress = {
            "phase_status": {"architecture": "COMPLETED", "blueprint": "PENDING"},
            "chapter_progress": {"total": 50, "completed": 0},
        }
        (tmp_path / "progress.json").write_text(json.dumps(progress))
        return tmp_path

    def test_generate_blueprint_returns_needs_input(
        self, agent, project_with_architecture
    ):
        content = "# 小说目录\n## 第1章 - 测试"
        (project_with_architecture / "directory.txt").write_text(content)

        with patch("novel_studio.agents.outline._create_content_agent") as mock_create:
            mock_agent = MagicMock()
            mock_agent.invoke.return_value = {"messages": [{"content": content}]}
            mock_create.return_value = mock_agent

            result = agent.generate_blueprint(project_path=project_with_architecture)

        assert result.status == "needs_input"
        assert result.phase == "blueprint"
        assert result.waiting_for == "user_review"

    def test_generate_blueprint_fails_without_architecture(self, agent, tmp_path):
        (tmp_path / "chapters").mkdir()
        progress = {"phase_status": {"architecture": "PENDING"}}
        (tmp_path / "progress.json").write_text(json.dumps(progress))

        result = agent.generate_blueprint(project_path=tmp_path)

        assert result.status == "failed"
        assert "架构阶段尚未完成" in result.errors[0]

    def test_generate_blueprint_fails_without_progress(self, agent, tmp_path):
        (tmp_path / "chapters").mkdir()

        result = agent.generate_blueprint(project_path=tmp_path)

        assert result.status == "failed"

    def test_confirm_blueprint_writes_files(self, agent, project_with_architecture):
        result = agent.confirm_blueprint(
            project_path=project_with_architecture,
            blueprint_content="# 小说目录\n## 第1章 - 测试",
            approved=True,
        )

        assert result.status == "success"
        assert (project_with_architecture / "directory.txt").exists()

    def test_confirm_blueprint_updates_progress(self, agent, project_with_architecture):
        agent.confirm_blueprint(
            project_path=project_with_architecture,
            blueprint_content="# 小说目录\n## 第1章 - 测试",
            approved=True,
        )

        progress = json.loads((project_with_architecture / "progress.json").read_text())
        assert progress["phase_status"]["blueprint"] == "COMPLETED"

    def test_confirm_blueprint_not_approved_returns_needs_input(
        self, agent, project_with_architecture
    ):
        result = agent.confirm_blueprint(
            project_path=project_with_architecture,
            blueprint_content="# 小说目录",
            approved=False,
            modifications="需要更多伏笔",
        )

        assert result.status == "needs_input"
        assert "需要更多伏笔" in result.metadata.get("modifications", "")


class TestOutputValidation:
    def test_check_output_file_exists(self, tmp_path):
        from novel_studio.agents.outline import _check_output_file

        (tmp_path / "test.txt").write_text("content")
        exists, content = _check_output_file(tmp_path, "test.txt")
        assert exists is True
        assert content == "content"

    def test_check_output_file_not_exists(self, tmp_path):
        from novel_studio.agents.outline import _check_output_file

        exists, error = _check_output_file(tmp_path, "notexist.txt")
        assert exists is False
        assert "不存在" in error

    def test_check_output_file_empty(self, tmp_path):
        from novel_studio.agents.outline import _check_output_file

        (tmp_path / "empty.txt").write_text("")
        exists, error = _check_output_file(tmp_path, "empty.txt")
        assert exists is False
        assert "为空" in error

    def test_validate_architecture_success(self, tmp_path):
        from novel_studio.agents.outline import _validate_architecture_output

        content = "# 核心种子\ntest\n# 角色动力学\ntest\n# 世界构建\ntest"
        (tmp_path / "architecture.txt").write_text(content)
        is_valid, result = _validate_architecture_output(tmp_path)
        assert is_valid is True
        assert "核心种子" in result

    def test_validate_architecture_missing_section(self, tmp_path):
        from novel_studio.agents.outline import _validate_architecture_output

        content = "# 核心种子\ntest\n# 角色动力学\ntest"
        (tmp_path / "architecture.txt").write_text(content)
        is_valid, error = _validate_architecture_output(tmp_path)
        assert is_valid is False
        assert "世界构建" in error

    def test_validate_blueprint_success(self, tmp_path):
        from novel_studio.agents.outline import _validate_blueprint_output

        content = "# 小说目录\n## 第1章 - 测试\n..."
        (tmp_path / "directory.txt").write_text(content)
        is_valid, result = _validate_blueprint_output(tmp_path)
        assert is_valid is True

    def test_validate_blueprint_missing_chapters(self, tmp_path):
        from novel_studio.agents.outline import _validate_blueprint_output

        content = "# 小说目录\n..."
        (tmp_path / "directory.txt").write_text(content)
        is_valid, error = _validate_blueprint_output(tmp_path)
        assert is_valid is False
        assert "章节信息" in error
