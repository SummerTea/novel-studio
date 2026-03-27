from novel_studio.utils.prompts import load_prompt


def test_chapter_audit_prompt_exists():
    prompt = load_prompt("chapter_audit")
    assert "稽核任务" in prompt
    assert "{chapter_content}" in prompt
    assert "{chapter_metadata}" in prompt
    assert "{character_state}" in prompt
    assert "{architecture_content}" in prompt
