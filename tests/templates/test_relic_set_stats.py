"""遗器套装纯面板断言：全族一张表（套装 id + 件数 → 面板键期望值）.

只收「起引擎后直读面板」的断言——不施放、不看 modifier / 血量；带行为的断言留在各族 e2e 文件。
"""
from __future__ import annotations

import pytest

from tests._kit import relic_engine
from tests._kit import stats as panel

#: (套装 id, 件数, 装备员属性覆盖 或 None, {面板键路径: 期望值})；键路径用点号分层（如 dmg_bonus.wind）
CAVERN_STATS: list[tuple] = [
    # 103 净庭教宗的圣骑士：2pc 防御 +15%（面板 shield_bonus 0）/ 4pc 护盾量 +20%
    ("103", 2, None, {"shield_bonus": 0.0}),
    ("103", 4, None, {"shield_bonus": 0.2}),
    # 111 流星追迹的怪盗：2pc 击破 +16% / 4pc 击破 +16%
    ("111", 2, None, {"break_effect": 0.16}),
    ("111", 4, None, {"break_effect": 0.32}),
    # 113 宝命长存的莳者：2pc 生命 +12%
    ("113", 2, None, {"hp": 3000 * 1.12}),
    # 116 幽锁深牢的系囚：2pc 攻击 +12%
    ("116", 2, None, {"atk": 1120.0}),
    # 119 荡除蠹灾的铁骑：2pc 击破 +16%
    ("119", 2, None, {"break_effect": 0.16}),
    # 120 风举云飞的勇烈：2pc 攻击 +12% / 4pc 暴击 +6%
    ("120", 2, None, {"atk": 1120.0, "crit_rate": 0.05}),
    ("120", 4, None, {"crit_rate": 0.11}),
    # 121 重循苦旅的司铎：2pc 速度 +6%
    ("121", 2, None, {"spd": 106.0}),
    # 122 识海迷坠的学者：2pc 暴击率 +8%
    ("122", 2, None, {"crit_rate": 0.05 + 0.08}),
    # 128 自匿星芒的隐士：2pc 护盾量 +10% / 4pc 护盾量额外 +12%；暴伤后半未实现
    ("128", 2, None, {"shield_bonus": 0.1}),
    ("128", 4, None, {"shield_bonus": 0.1 + 0.12}),
    ("128", 4, None, {"crit_dmg": 0.5}),
    # 129 闪耀功勋的魔法少女：2pc 暴伤 +16%
    ("129", 2, None, {"crit_dmg": 0.5 + 0.16}),
]

#: 同上——位面饰品与翁法罗斯族
PLANAR_STATS: list[tuple] = [
    # 124 哀歌覆国的诗人：4pc 速度 -8% + 档位（spd 120 → 110.4 ≥ 110 无档）
    ("124", 4, {"spd": 120}, {"spd": 120 * 0.92, "crit_rate": 0.05}),
    # 301 太空封印站：2pc 攻击 +12%（spd 119 未达 120 门槛）
    ("301", 2, {"spd": 119}, {"atk": 1120.0}),
    # 303 泛银河商业公司：effect_hit +10%；攻击 = 效果命中×25% 折算
    ("303", 1, {"effect_hit": 0.0}, {"effect_hit": 0.0, "atk": 1000.0}),
    ("303", 2, {"effect_hit": 0.0}, {"effect_hit": 0.1, "atk": 1025.0}),
    ("303", 4, {"effect_hit": 0.0}, {"effect_hit": 0.1, "atk": 1025.0}),
    # 304 筑城者的贝洛伯格：防御 +15%；effect_hit ≥50% 动态门再加 15%
    ("304", 1, {"def": 500, "effect_hit": 0.0}, {"def_": 500.0}),
    ("304", 2, {"def": 500, "effect_hit": 0.0}, {"def_": 575.0}),
    ("304", 2, {"def": 500, "effect_hit": 0.5}, {"def_": 650.0}),
    ("304", 4, {"def": 500, "effect_hit": 0.5}, {"def_": 650.0}),
    ("304", 2, {"def": 500, "effect_hit": 0.39}, {"def_": 575.0}),
    # 305 星体差分机：暴伤 +16%；进战暴伤 ≥120% 快照 → 暴击率 +60%
    ("305", 1, {"crit_dmg": 1.1}, {"crit_rate": 0.05, "crit_dmg": 1.1}),
    ("305", 2, {"crit_dmg": 1.1}, {"crit_rate": 0.65, "crit_dmg": 1.26}),
    ("305", 4, {"crit_dmg": 1.1}, {"crit_rate": 0.65, "crit_dmg": 1.26}),
    # 306 停转的萨尔索图：暴击率 +8%
    ("306", 1, {"crit_rate": 0.45}, {"crit_rate": 0.45}),
    ("306", 2, {"crit_rate": 0.45}, {"crit_rate": 0.53}),
    ("306", 4, {"crit_rate": 0.45}, {"crit_rate": 0.53}),
    # 307 盗贼公国塔利亚：击破特攻 +16%；spd ≥145 动态门再加 20%
    ("307", 1, {"spd": 145}, {"break_effect": 0.0}),
    ("307", 2, {"spd": 100}, {"break_effect": 0.16}),
    ("307", 2, {"spd": 144}, {"break_effect": 0.16}),
    ("307", 2, {"spd": 145}, {"break_effect": 0.36}),
    ("307", 4, {"spd": 145}, {"break_effect": 0.36}),
    # 309 繁星竞技场：暴击率 +8%
    ("309", 1, {"crit_rate": 0.62}, {"crit_rate": 0.62}),
    ("309", 2, {"crit_rate": 0.62}, {"crit_rate": 0.7}),
    ("309", 4, {"crit_rate": 0.62}, {"crit_rate": 0.7}),
    # 313 无主荒星茨冈尼亚：暴击率 +4%
    ("313", 1, None, {"crit_rate": 0.05}),
    ("313", 2, None, {"crit_rate": 0.09}),
    ("313", 4, None, {"crit_rate": 0.09}),
    # 316 劫火莲灯铸炼宫：速度 +6%
    ("316", 4, None, {"spd": 106.0}),
    # 319 谧宁拾骨地：生命 +12%；生命上限 ≥5000 再 +28% 暴伤
    ("319", 2, None, {"hp": 3000 * 1.12, "crit_dmg": 0.5}),
    ("319", 2, {"hp": 4500}, {"hp": 4500 * 1.12, "crit_dmg": 0.78}),
    ("319", 4, {"hp": 4500}, {"hp": 4500 * 1.12, "crit_dmg": 0.78}),
    # 320 渊思寂虑的巨树：速度 +6%；速度 ≥135/180 分档治疗量 +12%/+20%
    ("320", 2, None, {"spd": 106.0, "heal_bonus": 0.0}),
    ("320", 2, {"spd": 130}, {"spd": 130 * 1.06, "heal_bonus": 0.12}),
    ("320", 2, {"spd": 170}, {"spd": 170 * 1.06, "heal_bonus": 0.20}),
    ("320", 4, {"spd": 170}, {"heal_bonus": 0.20}),
    # 321 妖精织梦的乐园：在场人数差值映射（单飞封顶 3 层 36%）
    ("321", 2, None, {"dmg_bonus.all": 0.36}),
    # 322 沉欢醉饮的海隅：攻击 +12%
    ("322", 4, None, {"atk": 1120.0}),
    # 325 零号关卡朋克洛德：欢愉度 +8%；欢愉度 ≥0.4/0.8 分档暴伤 +20%/+32%
    ("325", 2, None, {"elation": 0.08, "crit_dmg": 0.5}),
    ("325", 2, {"elation": 0.32}, {"elation": 0.40, "crit_dmg": 0.70}),
    ("325", 2, {"elation": 0.75}, {"elation": 0.83, "crit_dmg": 0.82}),
    ("325", 4, {"elation": 0.75}, {"elation": 0.83, "crit_dmg": 0.82}),
    # 328 寰宇生研院：能量上限 >200 每点 +0.2% 增伤（溢出 160 点封顶）
    ("328", 4, {"max_energy": 260}, {"dmg_bonus.all": 0.12}),
]

_ROWS = CAVERN_STATS + PLANAR_STATS


@pytest.mark.parametrize("set_id, pieces, stats, expected", _ROWS,
                         ids=[f"{s}-{p}" for s, p, _, _ in _ROWS])
def test_set_panel_stat(set_id, pieces, stats, expected):
    eng = relic_engine(set_id, pieces, stats=stats)
    for path, want in expected.items():
        value = panel(eng)
        for k in path.split("."):
            value = value[k]
        assert value == pytest.approx(want), (
            f"套装 {set_id} {pieces} 件：{path} 期望 {want}，实际 {value}")
