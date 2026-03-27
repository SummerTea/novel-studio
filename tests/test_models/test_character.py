from novel_studio.models.character import CharacterEvent, CharacterState


def test_character_event():
    event = CharacterEvent(chapter=10, description="突破境界")
    assert event.chapter == 10
    assert event.description == "突破境界"


def test_character_state_defaults():
    state = CharacterState()
    assert state.location == ""
    assert state.items == []
    assert state.abilities == ""
    assert state.status == ""
    assert state.relationships == {}
    assert state.recent_events == []
    assert state.faction == ""
    assert state.skills == []
    assert state.appearance == ""
    assert state.personality == ""
    assert state.background == ""
    assert state.goals == ""


def test_character_state_full():
    state = CharacterState(
        location="青云宗",
        items=["玄铁剑"],
        abilities="筑基中期",
        status="修炼中",
        relationships={"苏婉儿": "道侣"},
        recent_events=[CharacterEvent(chapter=50, description="突破")],
        faction="青云宗",
        skills=["青云剑诀"],
        appearance="剑眉星目",
        personality="沉稳",
        background="外门弟子",
        goals="金丹",
    )
    assert state.location == "青云宗"
    assert len(state.recent_events) == 1


def test_character_state_dict():
    data = {
        "林风": {
            "location": "青云宗",
            "items": ["剑"],
            "abilities": "筑基",
            "status": "修炼",
            "relationships": {},
            "recent_events": [],
            "faction": "青云宗",
            "skills": [],
            "appearance": "",
            "personality": "",
            "background": "",
            "goals": "",
        }
    }
    states = {k: CharacterState(**v) for k, v in data.items()}
    assert "林风" in states
    assert states["林风"].location == "青云宗"
