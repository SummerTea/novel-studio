import pytest
from novel_studio.utils.prompts import load_prompt, fill_prompt


class TestLoadPrompt:
    def test_load_architecture_prompt(self):
        content = load_prompt("architecture")
        assert "{topic}" in content
        assert "{genre}" in content
        assert "{num_chapters}" in content

    def test_load_blueprint_prompt(self):
        content = load_prompt("blueprint")
        assert "{architecture_content}" in content
        assert "{num_chapters}" in content

    def test_load_nonexistent_prompt_raises(self):
        with pytest.raises(FileNotFoundError):
            load_prompt("nonexistent")


class TestFillPrompt:
    def test_fill_prompt_basic(self):
        template = "Hello {name}, you are {age} years old."
        result = fill_prompt(template, {"name": "Alice", "age": "25"})
        assert result == "Hello Alice, you are 25 years old."

    def test_fill_prompt_missing_variable(self):
        template = "Hello {name}, you are {age} years old."
        result = fill_prompt(template, {"name": "Alice"})
        assert result == "Hello Alice, you are {age} years old."

    def test_fill_prompt_extra_variables_ignored(self):
        template = "Hello {name}!"
        result = fill_prompt(template, {"name": "Alice", "extra": "ignored"})
        assert result == "Hello Alice!"
