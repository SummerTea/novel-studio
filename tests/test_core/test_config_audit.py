import os
import tempfile
from pathlib import Path

from novel_studio.core.config import Settings, GenerationConfig, AuditConfig


def test_default_generation_config():
    config = GenerationConfig()
    assert config.context_window.full_chapters == 3
    assert config.context_window.summary_chapters == 10
    assert config.max_retry == 3


def test_default_audit_config():
    config = AuditConfig()
    assert config.word_count_tolerance == 1.0
    assert "character_state" in config.core_checks
    assert "emotion_progression" in config.quality_checks


def test_settings_includes_new_configs():
    settings = Settings()
    assert hasattr(settings, "generation")
    assert hasattr(settings, "audit")


def test_settings_nested_config_from_dict():
    settings = Settings(
        generation={
            "context_window": {"full_chapters": 5, "summary_chapters": 20},
            "max_retry": 2,
        },
        audit={
            "word_count_tolerance": 0.25,
            "core_checks": ["check_a", "check_b"],
            "quality_checks": ["q_check"],
        },
    )

    assert isinstance(settings.generation, GenerationConfig)
    assert isinstance(
        settings.generation.context_window, type(settings.generation.context_window)
    )
    assert settings.generation.max_retry == 2
    assert settings.generation.context_window.full_chapters == 5
    assert settings.generation.context_window.summary_chapters == 20

    assert isinstance(settings.audit, AuditConfig)
    assert settings.audit.word_count_tolerance == 0.25
    assert settings.audit.core_checks == ["check_a", "check_b"]
    assert settings.audit.quality_checks == ["q_check"]


def test_settings_generation_from_yaml():
    yaml_content = """
generation:
  context_window:
    full_chapters: 7
    summary_chapters: 30
  max_retry: 4
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(yaml_content)
        temp_path = f.name

    try:
        from novel_studio.core.config import _load_yaml_config

        yaml_config = _load_yaml_config(Path(temp_path))
        settings = Settings(**yaml_config)

        assert settings.generation.max_retry == 4
        assert settings.generation.context_window.full_chapters == 7
        assert settings.generation.context_window.summary_chapters == 30
    finally:
        os.unlink(temp_path)


def test_settings_audit_from_yaml():
    yaml_content = """
audit:
  word_count_tolerance: 0.20
  core_checks:
    - custom_check_1
    - custom_check_2
  quality_checks:
    - custom_quality
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(yaml_content)
        temp_path = f.name

    try:
        from novel_studio.core.config import _load_yaml_config

        yaml_config = _load_yaml_config(Path(temp_path))
        settings = Settings(**yaml_config)

        assert settings.audit.word_count_tolerance == 0.20
        assert settings.audit.core_checks == ["custom_check_1", "custom_check_2"]
        assert settings.audit.quality_checks == ["custom_quality"]
    finally:
        os.unlink(temp_path)


def test_settings_env_var_in_nested_config():
    os.environ["NEOVEL_TEST_RETRY"] = "5"

    yaml_content = """
generation:
  max_retry: ${NEOVEL_TEST_RETRY}
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(yaml_content)
        temp_path = f.name

    try:
        from novel_studio.core.config import _load_yaml_config

        yaml_config = _load_yaml_config(Path(temp_path))
        settings = Settings(**yaml_config)

        assert settings.generation.max_retry == 5
        assert isinstance(settings.generation.max_retry, int)
    finally:
        os.unlink(temp_path)
        del os.environ["NEOVEL_TEST_RETRY"]
