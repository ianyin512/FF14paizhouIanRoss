# models/default_skill_db.py

DEFAULT_SKILL_DB = {
    "jobs": {
        "战士": [],
        "骑士": [],
        "暗黑骑士": ["dark_missionary"],
        "枪刃": [],
        "武士": [],
        "龙骑士": [],
        "武僧": [],
        "忍者": [],
        "蝰蛇剑士": [],
        "镰刀": [],
        "机工士": [],
        "舞者": [],
        "吟游诗人": [],
        "白魔法师": [],
        "学者": [],
        "占星术士": ["collective_unconscious"],
        "贤者": [],
        "召唤师": [],
        "黑魔法师": [],
        "赤魔法师": ["magick_barrier"],
        "画家": [],
    },
    "skills": {
        # 先留示例技能（后续你在 Editor 里补全/改名/改CD）
        "dark_missionary": {"name": "暗黑布道", "cooldown": 90, "type": "mitigation"},
        "magick_barrier": {"name": "魔法屏障", "cooldown": 120, "type": "mitigation"},
        "collective_unconscious": {"name": "命运之轮", "cooldown": 60, "type": "mitigation"},
    }
}
