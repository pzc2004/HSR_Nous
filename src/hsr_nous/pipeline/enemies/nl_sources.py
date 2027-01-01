"""敌人多源 NL 合并：hakushin 名字桥（zh/en）+ 米游社官方机制 + fandom EN 倍率.

对齐桥：get_monster_meta（hakushin monster.json）给 zh/en 官方名——
- zh → 米游社官方敌对物种（miyoushe_enemy_data.json，机制结构权威）
- en → fandom EN（fandom_enemy_data.json，覆盖最全 + 精确倍率）
数值偶尔藏（米游社「一定比例」）由 fandom 倍率补；机制结构以米游社官方为准。
当前变体的结构化参数优先于同名页面数值，冲突只标待核，不跨变体覆盖。
纯数据访问层（pipeline），不 import sim/adapters。
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

from hsr_nous.pipeline.enemies.loader import get_monster_meta
from hsr_nous.pipeline.paths import repo_data_dir


@lru_cache(maxsize=1)
def _miyoushe() -> Dict[str, Any]:
    p = repo_data_dir() / "miyoushe_enemy_data.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


@lru_cache(maxsize=1)
def _fandom() -> Dict[str, Any]:
    p = repo_data_dir() / "fandom_enemy_data.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _match_cn(data: Dict[str, Any], zh: str) -> Optional[Dict[str, Any]]:
    if zh in data:
        return data[zh]
    # 编号变体后缀（「王下一桶」vs「王下一桶（完整）」）取首匹配
    cand = [k for k in data if k.startswith(zh)]
    return data[cand[0]] if cand else None


def get_enemy_nl_sources(enemy_id: str) -> Dict[str, Any]:
    """合并敌人多源 NL：meta(zh/en/desc/weak) + 米游社官方技能 + fandom EN 技能.

    返回 {meta, miyoushe, fandom, zh, en}；缺源对应键为 None。
    """
    meta = get_monster_meta(str(enemy_id)) or {}
    zh, en = meta.get("zh"), meta.get("en")
    my = _match_cn(_miyoushe(), zh) if zh else None
    fan = _fandom().get(en) if en else None
    return {"meta": meta, "zh": zh, "en": en, "miyoushe": my, "fandom": fan}


def coverage_report(enemy_ids: list[str]) -> Dict[str, int]:
    """统计多源覆盖：各有米游社/fandom/两者/全无 的敌人数."""
    both = my_only = fan_only = none = 0
    for eid in enemy_ids:
        s = get_enemy_nl_sources(eid)
        has_my, has_fan = bool(s["miyoushe"]), bool(s["fandom"])
        if has_my and has_fan:
            both += 1
        elif has_my:
            my_only += 1
        elif has_fan:
            fan_only += 1
        else:
            none += 1
    return {"both": both, "miyoushe_only": my_only,
            "fandom_only": fan_only, "none": none, "total": len(enemy_ids)}
