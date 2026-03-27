import pytest

from novel_studio.agents.exceptions import (
    ArchitectureGenerationError,
    BlueprintGenerationError,
    NovelStudioError,
)


class TestExceptions:
    def test_novel_studio_error_is_exception(self):
        assert issubclass(NovelStudioError, Exception)

    def test_architecture_error_inherits_base(self):
        assert issubclass(ArchitectureGenerationError, NovelStudioError)

    def test_blueprint_error_inherits_base(self):
        assert issubclass(BlueprintGenerationError, NovelStudioError)

    def test_errors_can_be_raised(self):
        with pytest.raises(NovelStudioError):
            raise ArchitectureGenerationError("test")

        with pytest.raises(ArchitectureGenerationError):
            raise ArchitectureGenerationError("test")

    def test_error_message(self):
        error = ArchitectureGenerationError("generation failed")
        assert str(error) == "generation failed"

        error2 = BlueprintGenerationError("blueprint error")
        assert str(error2) == "blueprint error"
