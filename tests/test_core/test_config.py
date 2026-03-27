"""Tests for configuration management."""

import pytest
from langchain_openai import ChatOpenAI

from novel_studio.core.config import (
    ModelConfig,
    ProjectConfig,
    Settings,
)


def test_model_config_defaults():
    config = ModelConfig()
    assert config.name == "gpt-4"
    assert config.api_key == ""
    assert config.base_url == "https://api.openai.com/v1"
    assert config.temperature == 0.85
    assert config.max_tokens == 16384


def test_model_config_custom():
    config = ModelConfig(
        name="gpt-4o",
        api_key="sk-test",
        base_url="https://api.custom.com/v1",
        temperature=0.5,
        max_tokens=8192,
    )
    assert config.name == "gpt-4o"
    assert config.api_key == "sk-test"
    assert config.base_url == "https://api.custom.com/v1"
    assert config.temperature == 0.5
    assert config.max_tokens == 8192


def test_model_config_ollama():
    config = ModelConfig(
        name="llama3",
        api_key="",
        base_url="http://localhost:11434/v1",
    )
    assert config.name == "llama3"
    assert config.base_url == "http://localhost:11434/v1"


def test_project_config_defaults():
    config = ProjectConfig()
    assert config.default_genre == "玄幻"
    assert config.default_chapters == 50
    assert config.default_word_count == 3000


def test_project_config_custom():
    config = ProjectConfig(
        default_genre="都市",
        default_chapters=100,
        default_word_count=5000,
    )
    assert config.default_genre == "都市"
    assert config.default_chapters == 100


def test_settings_defaults():
    settings = Settings()
    assert "default" in settings.models
    assert settings.default_model == "default"
    assert settings.max_retry_count == 3


def test_settings_multiple_models():
    settings = Settings(
        models={
            "gpt4": ModelConfig(name="gpt-4"),
            "deepseek": ModelConfig(
                name="deepseek-chat", base_url="https://api.deepseek.com/v1"
            ),
        },
        default_model="gpt4",
    )
    assert len(settings.models) == 2
    assert settings.get_model("gpt4").name == "gpt-4"
    assert settings.get_model("deepseek").base_url == "https://api.deepseek.com/v1"


def test_settings_get_model():
    settings = Settings(
        models={
            "model_a": ModelConfig(name="gpt-4"),
            "model_b": ModelConfig(name="gpt-3.5-turbo"),
        },
        default_model="model_a",
    )
    assert settings.get_model().name == "gpt-4"
    assert settings.get_model("model_b").name == "gpt-3.5-turbo"


def test_settings_invalid_model():
    settings = Settings()
    with pytest.raises(KeyError):
        settings.get_model("nonexistent")


def test_list_models():
    settings = Settings(
        models={
            "model_a": ModelConfig(name="gpt-4"),
            "model_b": ModelConfig(name="claude"),
        }
    )
    models = list(settings.models.keys())
    assert "model_a" in models
    assert "model_b" in models


def test_create_llm():
    config = ModelConfig(
        name="gpt-4o",
        api_key="sk-test-key",
        base_url="https://api.test.com/v1",
        temperature=0.5,
        max_tokens=8192,
    )
    llm = ChatOpenAI(
        model=config.name,
        api_key=config.api_key,
        base_url=config.base_url,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
    )
    assert isinstance(llm, ChatOpenAI)
    assert llm.model_name == "gpt-4o"
    assert llm.temperature == 0.5
