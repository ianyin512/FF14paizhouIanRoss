# storage.py
import json
from pathlib import Path
import os
from copy import deepcopy
from models.default_skill_db import DEFAULT_SKILL_DB

def get_app_data_dir() -> Path:
    base = os.getenv("APPDATA") or str(Path.home())
    d = Path(base) / "FF14Paizhou"
    d.mkdir(parents=True, exist_ok=True)
    return d

DATA_FILE = get_app_data_dir() / "skill_db.json"

# 如果你之前用过 DRK/RDM/AST 这些旧键名，这里做一次迁移映射
OLD_TO_ZH_JOB_MAP = {
    "WAR": "战士",
    "PLD": "骑士",
    "DRK": "暗黑骑士",
    "GNB": "枪刃",

    "SAM": "武士",
    "DRG": "龙骑士",
    "MNK": "武僧",
    "NIN": "忍者",
    "VPR": "蝰蛇剑士",
    "RPR": "镰刀",

    "MCH": "机工士",
    "DNC": "舞者",
    "BRD": "吟游诗人",

    "WHM": "白魔法师",
    "SCH": "学者",
    "AST": "占星术士",
    "SGE": "贤者",

    "SMN": "召唤师",
    "BLM": "黑魔法师",
    "RDM": "赤魔法师",
    "PCT": "画家",
}


def _normalize_and_migrate(db: dict) -> dict:
    """
    1) 如果存在旧职业键（如 DRK/RDM/AST），迁移到中文职业名
    2) 补全缺失的中文职业键（以 DEFAULT_SKILL_DB["jobs"] 为准）
    3) 保留已有 skills，不覆盖用户改动
    """
    db = deepcopy(db) if isinstance(db, dict) else deepcopy(DEFAULT_SKILL_DB)

    # 基础结构兜底
    db.setdefault("jobs", {})
    db.setdefault("skills", {})

    jobs = db["jobs"]

    # 迁移旧键名 -> 中文键名
    for old_key, zh_key in OLD_TO_ZH_JOB_MAP.items():
        if old_key in jobs:
            old_list = jobs.get(old_key) or []
            if zh_key not in jobs:
                jobs[zh_key] = []
            existing = jobs[zh_key]
            for sid in old_list:
                if sid not in existing:
                    existing.append(sid)
            del jobs[old_key]

    # ✅ 补全所有中文职业：直接以 DEFAULT_SKILL_DB 的 jobs 为准（避免 ALL_JOBS_ZH 导入问题）
    for job in DEFAULT_SKILL_DB["jobs"].keys():
        jobs.setdefault(job, [])

    # skills 兜底
    if not isinstance(db["skills"], dict):
        db["skills"] = {}

    # 如果 skills 为空，给默认技能（否则编辑器看不到任何可编辑内容）
    if len(db["skills"]) == 0:
        db["skills"] = deepcopy(DEFAULT_SKILL_DB["skills"])

    return db


def load_skill_db():
    if DATA_FILE.exists():
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return _normalize_and_migrate(raw)

    return _normalize_and_migrate(DEFAULT_SKILL_DB)


def save_skill_db(skill_db):
    normalized = _normalize_and_migrate(skill_db)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(normalized, f, indent=2, ensure_ascii=False)
