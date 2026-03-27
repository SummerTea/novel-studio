"""Configuration management using Pydantic Settings."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings

import logging

logger = logging.getLogger(__name__)

CONFIG_DIR = Path.home() / ".config" / "novel-studio"
CONFIG_FILE = CONFIG_DIR / "config.yaml"


class ModelConfig(BaseSettings):
    name: str = Field(default="gpt-4", description="Model name")
    api_key: str = Field(default="", description="API key")
    base_url: str = Field(
        default="https://api.openai.com/v1", description="API base URL"
    )
    temperature: float = Field(
        default=0.85, ge=0.0, le=2.0, description="Generation temperature"
    )
    max_tokens: int = Field(default=16384, description="Max tokens per request")


class ProjectConfig(BaseSettings):
    base_path: Path = Field(
        default=Path.home() / "novels", description="Base directory for novel projects"
    )
    default_genre: str = Field(default="玄幻", description="Default novel genre")
    default_chapters: int = Field(default=50, description="Default number of chapters")
    default_word_count: int = Field(
        default=3000, description="Default words per chapter"
    )


class ContextWindowConfig(BaseModel):
    full_chapters: int = Field(default=3, ge=1, le=10)
    summary_chapters: int = Field(default=10, ge=1, le=50)


class GenerationConfig(BaseModel):
    context_window: ContextWindowConfig = Field(default_factory=ContextWindowConfig)
    max_retry: int = Field(default=3, ge=1, le=5)
    json_parse_retries: int = Field(
        default=3, ge=1, le=5, description="JSON解析重试次数"
    )


class AuditConfig(BaseModel):
    word_count_tolerance: float = Field(default=1.0, ge=0.0, le=2.0)
    core_checks: list[str] = Field(
        default_factory=lambda: [
            "character_state",
            "plot_consistency",
            "foreshadow_execute",
            "dramatic_tension",
            "chapter_hook",
            "invalid_chapter",
        ]
    )
    quality_checks: list[str] = Field(
        default_factory=lambda: [
            "emotion_progression",
            "dialogue_distinction",
            "scene_memo",
            "character_arc",
            "relationship_progress",
            "climax_density",
        ]
    )


class Settings(BaseSettings):
    models: dict[str, ModelConfig] = Field(
        default_factory=lambda: {"default": ModelConfig()},
        description="Available model configurations",
    )
    default_model: str = Field(
        default="default", description="Default model key to use"
    )
    project: ProjectConfig = Field(default_factory=ProjectConfig)
    generation: GenerationConfig = Field(default_factory=GenerationConfig)
    audit: AuditConfig = Field(default_factory=AuditConfig)
    max_retry_count: int = Field(
        default=3, description="Max retry count for chapter generation"
    )
    log_level: str = Field(default="INFO", description="Logging level")

    @field_validator("models", mode="before")
    @classmethod
    def parse_models(cls, v: Any) -> dict[str, ModelConfig]:
        if isinstance(v, dict):
            result = {}
            for key, value in v.items():
                if isinstance(value, ModelConfig):
                    result[key] = value
                elif isinstance(value, dict):
                    value = _expand_env_vars(value)
                    result[key] = ModelConfig(**value)
                else:
                    raise ValueError(f"Invalid model config for key '{key}'")
            return result
        return v

    def get_model(self, name: str | None = None) -> ModelConfig:
        key = name or self.default_model
        if key not in self.models:
            raise KeyError(
                f"Model '{key}' not found. Available: {list(self.models.keys())}"
            )
        return self.models[key]


def _expand_env_vars(value: Any) -> Any:
    """Expand environment variables in string values like ${VAR_NAME}."""
    if isinstance(value, str):
        if value.startswith("${") and value.endswith("}"):
            var_name = value[2:-1]
            return os.environ.get(var_name, "")
        return value
    elif isinstance(value, dict):
        return {k: _expand_env_vars(v) for k, v in value.items()}
    elif isinstance(value, list):
        return [_expand_env_vars(item) for item in value]
    return value


def _ensure_config_dir() -> None:
    """Ensure config directory exists."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def _load_yaml_config(config_path: Path | None = None) -> dict[str, Any]:
    """Load configuration from YAML file.

    Args:
        config_path: Optional custom config path. Defaults to ~/.config/novel-studio/config.yaml

    Returns:
        Configuration dict, empty if file doesn't exist.
    """
    if config_path is None:
        config_path = CONFIG_FILE

    if not config_path.exists():
        logger.debug(f"Config file not found: {config_path}")
        return {}

    with open(config_path, encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    return _expand_env_vars(config)


@lru_cache
def get_settings() -> Settings:
    """Get settings with YAML config override support.

    Config file location: ~/.config/novel-studio/config.yaml
    """
    _ensure_config_dir()
    yaml_config = _load_yaml_config()
    return Settings(**yaml_config)


def get_model_config(name: str | None = None) -> ModelConfig:
    """Get model configuration by name."""
    return get_settings().get_model(name)


def get_project_config() -> ProjectConfig:
    """Get project configuration."""
    return get_settings().project


def get_config_path() -> Path:
    """Get config file path.

    Returns:
        Path to ~/.config/novel-studio/config.yaml
    """
    return CONFIG_FILE


def init_config() -> Path:
    """Initialize config directory and create example config if not exists.

    Returns:
        Path to config file.
    """
    _ensure_config_dir()

    if not CONFIG_FILE.exists():
        example_config = """# Novel Studio 配置文件
# 配置文件位置: ~/.config/novel-studio/config.yaml

models:
  qwen:
    name: qwen3.5-plus
    api_key: ${QWEN_API_KEY}  # 使用环境变量
    base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
    temperature: 0.75
    max_tokens: 8192

default_model: qwen

project:
  base_path: ~/novels
  default_genre: 玄幻
  default_chapters: 50
  default_word_count: 3000

generation:
  max_retry: 3
  json_parse_retries: 3
  context_window:
    full_chapters: 3
    summary_chapters: 10
"""
        CONFIG_FILE.write_text(example_config, encoding="utf-8")
        logger.info(f"Created example config: {CONFIG_FILE}")

    return CONFIG_FILE


def list_models() -> list[str]:
    """List available model names."""
    return list(get_settings().models.keys())


def reload_settings() -> Settings:
    """Reload settings (clears cache)."""
    get_settings.cache_clear()
    return get_settings()


def create_llm(name: str | None = None) -> ChatOpenAI:
    """Create ChatOpenAI instance from model configuration.

    Args:
        name: Model name. Uses default model if None.

    Returns:
        ChatOpenAI instance configured with model settings.

    Example:
        >>> llm = create_llm()
        >>> llm = create_llm("qwen")
        >>> response = llm.invoke("写一个故事开头")
    """
    config = get_model_config(name)
    return ChatOpenAI(
        model=config.name,
        api_key=SecretStr(config.api_key),
        base_url=config.base_url,
        temperature=config.temperature,
    )
