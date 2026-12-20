"""部位反查索引（`_body_part_index`）与旧「逐候选全扫」口径逐 id 等价.

索引把「每个 enemy_id 缺直接键时全扫整份怪物花名册」改成一次建表、O(1) 查。本测试用
旧口径的参考实现逐 id 对拍，覆盖：直接键命中 / 唯一匹配 / 无匹配 / 多匹配 / 花名册外 id。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest

from hsr_nous.pipeline.enemies.loader import (
    _body_part_index,
    _is_int_like,
    get_body_part_values,
    get_enemy_ability_sources,
    list_monster_ids,
)


def _legacy_get_body_part_values(enemy_id: str, *,
                                 tbgd_dir: Optional[str] = None) -> Dict[str, Any]:
    """建索引之前的实现（逐候选全扫），作对拍基准."""
    direct = get_enemy_ability_sources(enemy_id, tbgd_dir=tbgd_dir).get("custom_values") or {}
    if any(str(key).startswith("PartEntity") and str(key).endswith("_MonsterID")
           for key in direct):
        return direct
    matches = []
    for candidate in list_monster_ids(tbgd_dir=tbgd_dir):
        values = get_enemy_ability_sources(candidate, tbgd_dir=tbgd_dir).get("custom_values") or {}
        if any(str(key).startswith("PartEntity") and str(key).endswith("_MonsterID")
               and _is_int_like(value) and int(value) == int(enemy_id)
               for key, value in values.items()):
            matches.append(values)
    return matches[0] if len(matches) == 1 else {}


def _has_part_key(values: Dict[str, Any]) -> bool:
    return any(str(key).startswith("PartEntity") and str(key).endswith("_MonsterID")
               for key in values)


def _sample_ids() -> List[str]:
    roster = list_monster_ids()
    if not roster:
        pytest.skip("tbgd 怪物花名册缺失")
    index = _body_part_index()
    direct = [i for i in roster
              if _has_part_key(get_enemy_ability_sources(i).get("custom_values") or {})][:3]
    unique = [str(i) for i, m in index.items() if len(m) == 1][:4]
    multi = [str(i) for i, m in index.items() if len(m) > 1][:2]
    return direct + unique + multi + ["999999999"]


def test_index_matches_legacy_full_scan():
    ids = _sample_ids()
    for enemy_id in ids:
        assert get_body_part_values(enemy_id) == _legacy_get_body_part_values(enemy_id), (
            f"enemy_id={enemy_id}：索引查表与旧逐候选全扫口径分叉")


def test_sample_covers_direct_and_reverse_branches():
    """样本必须真的覆盖到「直接键命中」与「反查唯一匹配」两路，否则上一条是空对拍."""
    ids = _sample_ids()
    assert any(_has_part_key(get_enemy_ability_sources(i).get("custom_values") or {})
               for i in ids), "样本里没有直接键命中的 id"
    index = _body_part_index()
    assert any(str(i) in ids and len(m) == 1 for i, m in index.items()), (
        "样本里没有反查唯一匹配的部位 id")
