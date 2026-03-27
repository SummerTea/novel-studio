from novel_studio.utils.prompts import load_prompt


def test_chapter_write_prompt_exists():
    prompt = load_prompt("chapter_write")
    assert "章节编写任务" in prompt
    assert "{architecture_content}" in prompt
    assert "{directory_content}" in prompt
    assert "{global_summary}" in prompt
    assert "{character_state}" in prompt
    assert "{previous_chapters}" in prompt
    assert "{chapter_metadata}" in prompt
    assert "{target_words}" in prompt
    assert "{user_guidance}" in prompt
