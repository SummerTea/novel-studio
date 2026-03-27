from novel_studio.utils.prompts import load_prompt


def test_batch_finalize_prompt_exists():
    prompt = load_prompt("batch_finalize")
    assert "批次定稿" in prompt
    assert "{chapters_content}" in prompt
    assert "{directory_content}" in prompt
