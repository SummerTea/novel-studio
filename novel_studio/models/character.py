from pydantic import BaseModel, Field


class CharacterEvent(BaseModel):
    chapter: int = Field(description="章节号")
    description: str = Field(description="事件描述")


class CharacterState(BaseModel):
    location: str = Field(default="", description="当前位置")
    items: list[str] = Field(default_factory=list, description="拥有物品")
    abilities: str = Field(default="", description="能力等级")
    status: str = Field(default="", description="当前状态")
    relationships: dict[str, str] = Field(default_factory=dict, description="关系映射")
    recent_events: list[CharacterEvent] = Field(
        default_factory=list, description="最近事件"
    )
    faction: str = Field(default="", description="所属势力/门派")
    skills: list[str] = Field(default_factory=list, description="功法/技能列表")
    appearance: str = Field(default="", description="外貌特征")
    personality: str = Field(default="", description="性格特点")
    background: str = Field(default="", description="背景/出身")
    goals: str = Field(default="", description="当前目标/动机")
