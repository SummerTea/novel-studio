from novel_studio.utils.prompts import load_prompt


def test_summary_update_prompt_exists():
    prompt = load_prompt("summary_update")
    assert "摘要更新" in prompt
    assert "{current_summary}" in prompt
    assert "{chapter_content}" in prompt
    assert "{chapter_num}" in prompt
