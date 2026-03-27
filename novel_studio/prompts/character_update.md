# 角色状态更新任务

你正在更新小说的角色状态。

## 当前角色状态

{current_character_state}

## 新章节内容

第 {chapter_num} 章:

{chapter_content}

## 你的任务

分析新章节内容，提取涉及角色的状态变化，输出 JSON 格式。

## 输出格式

输出纯 JSON（不要包含 ```json 标记）：

{
  "角色名": {
    "location": "当前位置",
    "items": ["物品1", "物品2"],
    "abilities": "能力等级",
    "status": "当前状态",
    "relationships": {"其他角色": "关系"},
    "recent_events": [{"chapter": N, "description": "事件描述"}],
    "faction": "所属势力",
    "skills": ["功法1", "功法2"],
    "appearance": "外貌特征",
    "personality": "性格特点",
    "background": "背景出身",
    "goals": "当前目标"
  }
}

## 注意事项

- 只输出有变化的角色，未涉及的角色不要输出
- 每个角色输出完整状态（非增量）
- 未变化的字段保持原值，新角色填充完整信息
- recent_events 添加本章节发生的新事件
- 确保输出是合法的 JSON 格式