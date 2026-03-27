from pydantic import BaseModel, Field


class ProjectConfig(BaseModel):
    name: str = Field(..., min_length=1, description="Project name")
    topic: str = Field(default="", description="Story topic")
    genre: str = Field(default="玄幻", description="Novel genre")
    num_chapters: int = Field(
        default=50, ge=1, le=500, description="Number of chapters"
    )
    word_count: int = Field(
        default=3000, ge=500, le=10000, description="Words per chapter"
    )
    user_guidance: str = Field(default="", description="Additional guidance")


def validate_project_name(name: str) -> tuple[bool, str]:
    """Validate project name for CLI input.

    Args:
        name: The project name to validate.

    Returns:
        A tuple of (is_valid, error_message). error_message is empty string if valid.
    """
    if not name or not name.strip():
        return False, "项目名称不能为空"
    if len(name) > 100:
        return False, "项目名称不能超过100个字符"
    return True, ""
