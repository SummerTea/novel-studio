import pytest
from pydantic import ValidationError

from novel_studio.utils.validation import ProjectConfig


def test_project_config_valid():
    config = ProjectConfig(
        name="test-novel",
        topic="修仙",
        genre="玄幻",
        num_chapters=50,
        word_count=3000,
    )
    assert config.name == "test-novel"
    assert config.num_chapters == 50


def test_project_config_default_values():
    config = ProjectConfig(name="test-novel")
    assert config.genre == "玄幻"
    assert config.num_chapters == 50
    assert config.word_count == 3000


def test_project_config_invalid_chapters():
    with pytest.raises(ValidationError):
        ProjectConfig(name="test", num_chapters=0)


def test_project_config_invalid_word_count():
    with pytest.raises(ValidationError):
        ProjectConfig(name="test", word_count=100)


def test_project_config_empty_name():
    with pytest.raises(ValidationError):
        ProjectConfig(name="")
