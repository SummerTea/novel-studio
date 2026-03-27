from novel_studio.utils.prompts import load_prompt


def test_character_update_prompt_exists():
    prompt = load_prompt("character_update")
    assert "角色状态更新" in prompt
    assert "{current_character_state}" in prompt
    assert "{chapter_content}" in prompt
