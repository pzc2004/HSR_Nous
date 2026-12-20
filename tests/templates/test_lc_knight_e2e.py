"""存护光锥族 e2e：白值三围 + 机制行为手算对轴 + 命途门控 + 叠影差分。

口径见 `tests/_kit.py`（inline 装备员 1000/100/3000、假人 def 1000、全弱点、期望模式）。
"""
from __future__ import annotations

import math

import pytest

from hsr_nous.sim.state import ShieldInstance
from tests._kit import (BASIC, FUA, Z, action, cast, dummy, emit, fire_ult, hp, make_engine,
                        mods, stage, stats, team, wearer)

#: 本族终结技（削韧 10，套件缺省 30）
ULT = action("ultimate", toughness_dmg=10)


def lc_engine(lc_id, *, s=1, path="preservation", actions=(), ally=False):
    """本族对局：inline 装备员（可选一名 harmony 队友）+ 单假人."""
    members = [wearer(lc_id, sup=s, path=path, actions=actions or (BASIC,))]
    if ally:
        members.append(wearer(actor_id="ally", path="harmony",
                              actions=[BASIC, dict(ULT, action_id="a_ult")]))
    return make_engine(team(*members))


def hit(eng, target, source="e1", action_type="basic"):
    """手发受击事件（装备者受击触发链）."""
    emit(eng, "after_being_hit", target=target, source=source, amount=100.0,
         action_type=action_type, damage_type="physical")


# ---------------------------------------------------------------------------
# 20003 琥珀：常驻防御% + 低血（<50%）额外防御%（enable_if 条件光环）
# ---------------------------------------------------------------------------
class TestLC20003:
    def test_def_full_and_low_hp_s1(self):
        eng = lc_engine("20003", s=1)
        # S1：常驻 #1=0.16 → def = 330.75×1.16
        assert math.isclose(stats(eng, "w")["def_"], 330.75 * 1.16, rel_tol=1e-9)
        # 压血到 40%（<50% 阈值 #2）→ 追加 #3=0.16 → 330.75×1.32
        eng.state.actors["w"].current_hp = 0.4 * stats(eng, "w")["hp"]
        assert math.isclose(stats(eng, "w")["def_"], 330.75 * 1.32, rel_tol=1e-9)

    def test_def_full_and_low_hp_s5(self):
        eng = lc_engine("20003", s=5)
        assert math.isclose(stats(eng, "w")["def_"], 330.75 * 1.32, rel_tol=1e-9)
        eng.state.actors["w"].current_hp = 0.4 * stats(eng, "w")["hp"]
        assert math.isclose(stats(eng, "w")["def_"], 330.75 * 1.64, rel_tol=1e-9)

    def test_path_gate(self):
        eng = lc_engine("20003", s=1, path="destruction")
        assert math.isclose(stats(eng, "w")["def_"], 330.75, rel_tol=1e-9)
        eng.state.actors["w"].current_hp = 0.4 * stats(eng, "w")["hp"]
        assert math.isclose(stats(eng, "w")["def_"], 330.75, rel_tol=1e-9), "命途不符低血件也不生效"


# ---------------------------------------------------------------------------
# 20010 戍御：装备者施放终结技 → 按自身生命上限回血
# ---------------------------------------------------------------------------
class TestLC20010:
    def test_ult_heal_s1(self):
        eng = lc_engine("20010", s=1, actions=[BASIC, ULT], ally=True)
        w = eng.state.actors["w"]
        w.current_hp = 1000.0
        fire_ult(eng, "w")
        # S1：#1=0.18 × max_hp(3000+952.56=3952.56) = 711.4608
        assert math.isclose(hp(eng, "w"), 1000.0 + 0.18 * 3952.56, rel_tol=1e-9)
        hp_before = hp(eng, "w")
        fire_ult(eng, "ally")
        assert math.isclose(hp(eng, "w"), hp_before, rel_tol=1e-9), "队友开大不触发（source 过滤）"

    def test_ult_heal_s5(self):
        eng = lc_engine("20010", s=5, actions=[BASIC, ULT])
        eng.state.actors["w"].current_hp = 1000.0
        fire_ult(eng, "w")
        assert math.isclose(hp(eng, "w"), 1000.0 + 0.30 * 3952.56, rel_tol=1e-9)

    def test_path_gate(self):
        eng = lc_engine("20010", s=1, path="destruction", actions=[BASIC, ULT])
        eng.state.actors["w"].current_hp = 1000.0
        fire_ult(eng, "w")
        assert math.isclose(hp(eng, "w"), 1000.0, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 20017 开疆：装备者击破弱点 → 按自身生命上限回血
# ---------------------------------------------------------------------------
class TestLC20017:
    def test_break_heal_s1(self):
        eng = lc_engine("20017", s=1)
        eng.state.actors["w"].current_hp = 1000.0
        emit(eng, "on_break", bar_index=0, element="fire", source="w", target="e1")
        assert math.isclose(hp(eng, "w"), 1000.0 + 0.12 * 3952.56, rel_tol=1e-9)
        hp_before = hp(eng, "w")
        emit(eng, "on_break", bar_index=0, element="fire", source="ally", target="e1")
        assert math.isclose(hp(eng, "w"), hp_before, rel_tol=1e-9), "他人击破不触发"

    def test_break_heal_s5(self):
        eng = lc_engine("20017", s=5)
        eng.state.actors["w"].current_hp = 1000.0
        emit(eng, "on_break", bar_index=0, element="fire", source="w", target="e1")
        assert math.isclose(hp(eng, "w"), 1000.0 + 0.20 * 3952.56, rel_tol=1e-9)

    def test_path_gate(self):
        eng = lc_engine("20017", s=1, path="destruction")
        eng.state.actors["w"].current_hp = 1000.0
        emit(eng, "on_break", bar_index=0, element="fire", source="w", target="e1")
        assert math.isclose(hp(eng, "w"), 1000.0, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 21009 朗道的选择：受击概率提高（aggro_boost）+ 受伤降低（dmg_dmg_reduction）
# ---------------------------------------------------------------------------
class TestLC21009:
    def test_passive_s1(self):
        eng = lc_engine("21009", s=1)
        eff = stats(eng, "w")
        assert math.isclose(eff["dmg_bonus"]["dmg_reduction"], 0.16, rel_tol=1e-9)
        assert math.isclose(eff["taunt_eff"], 100 * (1 + 2.0), rel_tol=1e-9), (
            "inline 白板嘲讽 100 ×(1+#1=2) = 300")

    def test_passive_s5(self):
        eng = lc_engine("21009", s=5)
        eff = stats(eng, "w")
        assert math.isclose(eff["dmg_bonus"]["dmg_reduction"], 0.24, rel_tol=1e-9)
        assert math.isclose(eff["taunt_eff"], 300.0, rel_tol=1e-9), "#1 全档恒定 2 → 嘲讽不随档"

    def test_path_gate(self):
        eng = lc_engine("21009", s=1, path="destruction")
        eff = stats(eng, "w")
        assert math.isclose(eff["dmg_bonus"].get("dmg_reduction", 0.0), 0.0, abs_tol=1e-12)
        assert math.isclose(eff["taunt_eff"], 100.0, rel_tol=1e-9), "无 aggro_boost → 白板种子 100"


# ---------------------------------------------------------------------------
# 21016 宇宙市场趋势：常驻防御% + 受击基础概率灼烧（装备者防御% DoT）
# ---------------------------------------------------------------------------
class TestLC21016:
    def test_def_and_burn_s1(self):
        eng = lc_engine("21016", s=1, ally=True)
        # S1：常驻 #1=0.16 → def = 396.9×1.16 = 460.404
        def_eff = 396.9 * 1.16
        assert math.isclose(stats(eng, "w")["def_"], def_eff, rel_tol=1e-9)
        hit(eng, "w")                                  # 装备者受击 → 攻击方挂灼烧
        assert "LC_21016_BURN" in mods(eng, "e1")
        assert mods(eng, "e1")["LC_21016_BURN"].duration == 2   # #4 全档恒定 2 回合
        hp1 = hp(eng, "e1")
        emit(eng, "on_turn_start", actor="e1")
        # 灼烧跳伤 = def_eff×#3(0.4)×Z（走 hook deal_damage 直伤链，含期望暴击区——待实测）
        assert math.isclose(hp1 - hp(eng, "e1"), def_eff * 0.4 * Z, rel_tol=1e-9)

    def test_no_trigger_on_ally_hit(self):
        eng = lc_engine("21016", s=1, ally=True)
        hit(eng, "ally")                               # 队友受击 ≠ 装备者受击
        assert "LC_21016_BURN" not in mods(eng, "e1")

    def test_burn_s5(self):
        eng = lc_engine("21016", s=5)
        def_eff = 396.9 * 1.32                          # S5 #1=0.32
        assert math.isclose(stats(eng, "w")["def_"], def_eff, rel_tol=1e-9)
        hit(eng, "w")
        hp1 = hp(eng, "e1")
        emit(eng, "on_turn_start", actor="e1")
        assert math.isclose(hp1 - hp(eng, "e1"), def_eff * 0.8 * Z, rel_tol=1e-9), (
            "S5 #3=0.8 灼烧跳伤差分")

    def test_path_gate(self):
        eng = lc_engine("21016", s=1, path="destruction")
        assert math.isclose(stats(eng, "w")["def_"], 396.9, rel_tol=1e-9)
        hit(eng, "w")
        assert "LC_21016_BURN" not in mods(eng, "e1")


# ---------------------------------------------------------------------------
# 21023 我们是地火：开战全队减伤 5 回合 + 按各自已损失生命回血
# ---------------------------------------------------------------------------
class TestLC21023:
    def test_battle_start_s1(self):
        eng = lc_engine("21023", s=1, ally=True)
        assert math.isclose(stats(eng, "w")["dmg_bonus"]["dmg_reduction"], 0.08, rel_tol=1e-9)
        assert math.isclose(stats(eng, "ally")["dmg_bonus"]["dmg_reduction"], 0.08, rel_tol=1e-9)
        assert mods(eng, "w")["LC_21023_DMG_DOWN"].duration == 5   # #3 全档恒定 5 回合
        # 满血开战 → 治疗量 0；压血后重发开战事件 → 各自已损失生命 ×#1(0.3)
        eng.state.actors["w"].current_hp = 2000.0       # max 3740.88 → 缺 1740.88
        eng.state.actors["ally"].current_hp = 1000.0    # max 3000 → 缺 2000
        emit(eng, "on_battle_start", encounter="s")
        assert math.isclose(hp(eng, "w"), 2000.0 + 0.3 * 1740.88, rel_tol=1e-9)
        assert math.isclose(hp(eng, "ally"), 1000.0 + 0.3 * 2000.0, rel_tol=1e-9)

    def test_s5(self):
        eng = lc_engine("21023", s=5, ally=True)
        assert math.isclose(stats(eng, "ally")["dmg_bonus"]["dmg_reduction"], 0.16, rel_tol=1e-9)
        eng.state.actors["ally"].current_hp = 1000.0
        emit(eng, "on_battle_start", encounter="s")
        assert math.isclose(hp(eng, "ally"), 1000.0 + 0.5 * 2000.0, rel_tol=1e-9)

    def test_path_gate(self):
        eng = lc_engine("21023", s=1, path="destruction", ally=True)
        assert math.isclose(stats(eng, "ally")["dmg_bonus"].get("dmg_reduction", 0.0), 0.0, abs_tol=1e-12)
        eng.state.actors["ally"].current_hp = 1000.0
        emit(eng, "on_battle_start", encounter="s")
        assert math.isclose(hp(eng, "ally"), 1000.0, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 21030 这就是我啦！：常驻防御% + 终结技伤害值 +防御力#2%（base_dmg_add 基数区，
# 逐目标逐次 MARK 闩）
# ---------------------------------------------------------------------------
class TestLC21030:
    ATK = 1000 + 370.44000000000005    # 装备员 + 光锥白值
    DEF_PANEL = 529.2 * 1.16           # S1 防御面板（常驻 16%）

    def test_def_s1(self):
        eng = lc_engine("21030", s=1)
        assert math.isclose(stats(eng, "w")["def_"], 529.2 * 1.16, rel_tol=1e-9)

    def test_def_s5(self):
        eng = lc_engine("21030", s=5)
        assert math.isclose(stats(eng, "w")["def_"], 529.2 * 1.32, rel_tol=1e-9)

    def test_path_gate(self):
        eng = lc_engine("21030", s=1, path="destruction")
        assert math.isclose(stats(eng, "w")["def_"], 529.2, rel_tol=1e-9)

    def test_ult_base_dmg_add_s1(self):
        """终结技伤害值 + 防御力×60%（S1 #2）加法注入基数区——手算对轴."""
        eng = lc_engine("21030", s=1, actions=[ULT])
        hp0 = hp(eng, "e1")
        fire_ult(eng, "w")
        expect = (1.0 * self.ATK + self.DEF_PANEL * 0.6) * Z
        assert hp0 - hp(eng, "e1") == pytest.approx(expect, rel=1e-9)

    def test_ult_base_dmg_add_s5(self):
        """叠影差分：S5 #2=1.2 → 基数 + 防御×120%."""
        eng = lc_engine("21030", s=5, actions=[ULT])
        hp0 = hp(eng, "e1")
        fire_ult(eng, "w")
        expect = (1.0 * self.ATK + 529.2 * 1.32 * 1.2) * Z
        assert hp0 - hp(eng, "e1") == pytest.approx(expect, rel=1e-9)

    def test_basic_attack_no_bonus(self):
        """反例：非终结技路由（普攻）不吃终结技伤害值加成（命中域 action_type 闸）."""
        eng = lc_engine("21030", s=1)
        hp0 = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert hp0 - hp(eng, "e1") == pytest.approx(1.0 * self.ATK * Z, rel=1e-9)

    def test_off_path_no_marks_no_bonus(self):
        """反例：命途不符——MARK 闩与终结技伤害值件全不武装，终结技无加成."""
        eng = lc_engine("21030", s=1, path="destruction", actions=[ULT])
        assert "LC_21030_ULT_BASE_DMG" not in mods(eng, "w")
        assert "LC_21030_MARK" not in mods(eng, "e1")
        hp0 = hp(eng, "e1")
        fire_ult(eng, "w")
        assert hp0 - hp(eng, "e1") == pytest.approx(1.0 * self.ATK * Z, rel=1e-9)

    def test_per_target_once_per_cast_and_rearm(self):
        """逐目标逐次闩：AoE 终结技两目标各生效 1 次；on_ultimate 重武装 → 第二发再吃."""
        w = wearer("21030", sup=1, path="preservation",
                   actions=[dict(ULT, target_type="aoe")])
        eng = make_engine(team(w), stage(
            dummy(1, name="假人", weakness=["fire"]),
            dummy(2, name="假人二", weakness=["fire"])))
        assert "LC_21030_MARK" in mods(eng, "e1") and "LC_21030_MARK" in mods(eng, "e2"), \
            "开局武装（首波敌全员持闩）"
        expect = (1.0 * self.ATK + self.DEF_PANEL * 0.6) * Z
        for aid in ("e1", "e2"):
            hp0 = hp(eng, aid)
            fire_ult(eng, "w", target=aid)
            assert hp0 - hp(eng, aid) == pytest.approx(expect, rel=1e-9), \
                f"{aid} 逐目标各生效 1 次（第二发=重武装后再吃）"

    def test_multi_instance_consumes_mark(self):
        """多段终结技：首段吃加成消耗闩，后续段同目标不再生效（逐目标 1 次口径）."""
        eng = lc_engine("21030", s=1, actions=[dict(ULT, instances=2)])
        hp0 = hp(eng, "e1")
        fire_ult(eng, "w")
        first = (1.0 * self.ATK + self.DEF_PANEL * 0.6) * Z
        second = 1.0 * self.ATK * Z
        assert hp0 - hp(eng, "e1") == pytest.approx(first + second, rel=1e-9), (
            "两段合计 = 首段带加成 + 次段裸倍率（闩已耗）")


# ---------------------------------------------------------------------------
# 21039 织造命运之线：效果抵抗 + 防御转增伤（stat_exprs 现场求值）
# ---------------------------------------------------------------------------
class TestLC21039:
    def test_passive_s1(self):
        eng = lc_engine("21039", s=1)
        eff = stats(eng, "w")
        assert math.isclose(eff["effect_res"], 0.12, rel_tol=1e-9)
        # all_dmg = min(def/100×0.008, 0.32) = 463.05/100×0.008
        assert math.isclose(eff["dmg_bonus"]["all"], 463.05 / 100 * 0.008, rel_tol=1e-9)

    def test_passive_s5(self):
        eng = lc_engine("21039", s=5)
        eff = stats(eng, "w")
        assert math.isclose(eff["effect_res"], 0.20, rel_tol=1e-9)
        assert math.isclose(eff["dmg_bonus"]["all"], 463.05 / 100 * 0.012, rel_tol=1e-9)

    def test_stat_exprs_live_update(self):
        """stat_exprs 懒求值：战中防御变化即刻反映（非快照）."""
        eng = lc_engine("21039", s=1)
        from hsr_nous.sim.state import Modifier
        eng._apply_modifier(eng.state.actors["w"], Modifier(
            modifier_id="T_DEF_UP", name="测试加防", modifier_type="buff",
            duration=0, dispellable=False, stat_effects={"def_pct": 1.0}))
        # def = 463.05×2 → all_dmg = min(926.1/100×0.008, 0.32)
        assert math.isclose(stats(eng, "w")["dmg_bonus"]["all"],
                            463.05 * 2 / 100 * 0.008, rel_tol=1e-9)

    def test_path_gate(self):
        eng = lc_engine("21039", s=1, path="destruction")
        eff = stats(eng, "w")
        assert math.isclose(eff["effect_res"], 0.0, abs_tol=1e-12)
        assert math.isclose(eff["dmg_bonus"].get("all", 0.0), 0.0, abs_tol=1e-12)


# ---------------------------------------------------------------------------
# 23005 制胜的瞬间：常驻防御%/效果命中/受击概率 + 受击后防御%（到自身回合结束）
# ---------------------------------------------------------------------------
class TestLC23005:
    def test_passive_and_hit_s1(self):
        eng = lc_engine("23005", s=1, ally=True)
        eff = stats(eng, "w")
        assert math.isclose(eff["def_"], 595.35 * 1.24, rel_tol=1e-9)
        assert math.isclose(eff["effect_hit"], 0.24, rel_tol=1e-9)
        assert math.isclose(eff["taunt_eff"], 300.0, rel_tol=1e-9)
        hit(eng, "w")
        # 受击后再 +#3=0.24 → 595.35×1.48；时长 1（到自身回合结束）
        assert math.isclose(stats(eng, "w")["def_"], 595.35 * 1.48, rel_tol=1e-9)
        assert mods(eng, "w")["LC_23005_HIT_DEF"].duration == 1
        hit(eng, "ally")
        assert math.isclose(stats(eng, "w")["def_"], 595.35 * 1.48, rel_tol=1e-9), (
            "队友受击不叠加（主体过滤）")

    def test_s5(self):
        eng = lc_engine("23005", s=5)
        assert math.isclose(stats(eng, "w")["def_"], 595.35 * 1.4, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["effect_hit"], 0.4, rel_tol=1e-9)
        hit(eng, "w")
        assert math.isclose(stats(eng, "w")["def_"], 595.35 * 1.8, rel_tol=1e-9)

    def test_path_gate(self):
        eng = lc_engine("23005", s=1, path="destruction")
        eff = stats(eng, "w")
        assert math.isclose(eff["def_"], 595.35, rel_tol=1e-9)
        assert math.isclose(eff["effect_hit"], 0.0, abs_tol=1e-12)
        assert math.isclose(eff["taunt_eff"], 100.0, rel_tol=1e-9)
        hit(eng, "w")
        assert math.isclose(stats(eng, "w")["def_"], 595.35, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 23011 她已闭上双眼：生命%/能量恢复效率 + 降血全队增伤 + 波次全队回血
# ---------------------------------------------------------------------------
class TestLC23011:
    def test_passive_and_triggers_s1(self):
        eng = lc_engine("23011", s=1, ally=True)
        eff = stats(eng, "w")
        assert math.isclose(eff["hp"], (3000 + 1270.08) * 1.24, rel_tol=1e-9)
        assert math.isclose(eff["energy_regen"], 1.0 + 0.12, rel_tol=1e-9)
        # 装备者生命值降低 → 全队增伤 #2=0.09，持续 2 回合（#5 全档恒定）
        emit(eng, "on_hp_decrease", amount=1.0, source="e1", reason="hit", target="w",
             damage_type="fire", action_type="basic", is_critical=False)
        assert math.isclose(stats(eng, "w")["dmg_bonus"]["all"], 0.09, rel_tol=1e-9)
        assert math.isclose(stats(eng, "ally")["dmg_bonus"]["all"], 0.09, rel_tol=1e-9)
        assert mods(eng, "ally")["LC_23011_TEAM_DMG"].duration == 2
        # 波次开始 → 各自已损失生命 ×#3(0.8)
        eng.state.actors["w"].current_hp = 2000.0       # max 5294.8992 → 缺 3294.8992
        eng.state.actors["ally"].current_hp = 1000.0    # max 3000 → 缺 2000
        emit(eng, "on_wave_start", wave_index=1)
        assert math.isclose(hp(eng, "w"), 2000.0 + 0.8 * 3294.8992, rel_tol=1e-9)
        assert math.isclose(hp(eng, "ally"), 1000.0 + 0.8 * 2000.0, rel_tol=1e-9)

    def test_s5(self):
        eng = lc_engine("23011", s=5, ally=True)
        assert math.isclose(stats(eng, "w")["hp"], (3000 + 1270.08) * 1.4, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.0 + 0.20, rel_tol=1e-9)
        emit(eng, "on_hp_decrease", amount=1.0, source="e1", reason="hit", target="w",
             damage_type="fire", action_type="basic", is_critical=False)
        assert math.isclose(stats(eng, "ally")["dmg_bonus"]["all"], 0.15, rel_tol=1e-9)
        eng.state.actors["ally"].current_hp = 1000.0
        emit(eng, "on_wave_start", wave_index=1)
        assert math.isclose(hp(eng, "ally"), 3000.0, rel_tol=1e-9), "#3=1.0 → 全额补满"

    def test_path_gate(self):
        eng = lc_engine("23011", s=1, path="destruction", ally=True)
        assert math.isclose(stats(eng, "w")["hp"], 3000 + 1270.08, rel_tol=1e-9)
        emit(eng, "on_hp_decrease", amount=1.0, source="e1", reason="hit", target="w",
             damage_type="fire", action_type="basic", is_critical=False)
        assert math.isclose(stats(eng, "ally")["dmg_bonus"].get("all", 0.0), 0.0, abs_tol=1e-12)
        eng.state.actors["ally"].current_hp = 1000.0
        emit(eng, "on_wave_start", wave_index=1)
        assert math.isclose(hp(eng, "ally"), 1000.0, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 23023 命运从未公平：常驻防御% + 追加攻击命中挂易伤
# ---------------------------------------------------------------------------
class TestLC23023:
    def test_def_and_fua_vuln_s1(self):
        eng = lc_engine("23023", s=1, actions=[BASIC, FUA])
        assert math.isclose(stats(eng, "w")["def_"], 661.5 * 1.4, rel_tol=1e-9)
        cast(eng, "w", "t_fua")
        assert "LC_23023_FUA_VULN" in mods(eng, "e1"), "追加命中挂易伤（#4=1.0 期望必中）"
        assert mods(eng, "e1")["LC_23023_FUA_VULN"].duration == 2   # #6 全档恒定 2
        assert math.isclose(stats(eng, "e1")["vulnerability"], 0.10, rel_tol=1e-9)

    def test_basic_no_vuln(self):
        eng = lc_engine("23023", s=1, actions=[BASIC, FUA])
        cast(eng, "w", "t_basic")
        assert "LC_23023_FUA_VULN" not in mods(eng, "e1"), "普攻命中不挂（action_type 过滤）"

    def test_fua_vuln_s5(self):
        eng = lc_engine("23023", s=5, actions=[BASIC, FUA])
        assert math.isclose(stats(eng, "w")["def_"], 661.5 * 1.64, rel_tol=1e-9)
        cast(eng, "w", "t_fua")
        assert math.isclose(stats(eng, "e1")["vulnerability"], 0.16, rel_tol=1e-9)

    def test_path_gate(self):
        eng = lc_engine("23023", s=1, path="destruction", actions=[BASIC, FUA])
        assert math.isclose(stats(eng, "w")["def_"], 661.5, rel_tol=1e-9)
        cast(eng, "w", "t_fua")
        assert "LC_23023_FUA_VULN" not in mods(eng, "e1")


# ---------------------------------------------------------------------------
# 23051 纵然山河万程：常驻攻击% + 终结技全队回血/最低血额外 + 卫戍（召唤物追加）
# ---------------------------------------------------------------------------
class TestLC23051:
    def test_atk_and_ult_s1(self):
        eng = lc_engine("23051", s=1, actions=[BASIC, ULT], ally=True)
        atk_eff = (1000 + 582.12) * 1.64                # S1 #1=0.64
        assert math.isclose(stats(eng, "w")["atk"], atk_eff, rel_tol=1e-9)
        eng.state.actors["w"].current_hp = 2000.0       # max 4058.4
        eng.state.actors["ally"].current_hp = 500.0     # 最低血 = ally
        fire_ult(eng, "w")
        heal = atk_eff * 0.1                            # #5=0.1 全队
        assert math.isclose(hp(eng, "w"), 2000.0 + heal, rel_tol=1e-9)
        assert math.isclose(hp(eng, "ally"), 500.0 + heal * 2, rel_tol=1e-9), (
            "最低血队友再吃 #6=0.1 额外回复")
        # 卫戍：全队基础增伤 #2=0.24；召唤物追加件挂上但无召唤物 → 门控关闭不计面板
        assert math.isclose(stats(eng, "w")["dmg_bonus"]["all"], 0.24, rel_tol=1e-9)
        assert math.isclose(stats(eng, "ally")["dmg_bonus"]["all"], 0.24, rel_tol=1e-9)
        assert "LC_23051_REDOUBT_SUMMON" in mods(eng, "ally")
        assert mods(eng, "ally")["LC_23051_REDOUBT"].duration == 3   # #4 全档恒定 3 回合

    def test_ult_s5(self):
        eng = lc_engine("23051", s=5, actions=[BASIC, ULT], ally=True)
        atk_eff = (1000 + 582.12) * (1 + 1.28)          # S5 #1=1.28
        assert math.isclose(stats(eng, "w")["atk"], atk_eff, rel_tol=1e-9)
        eng.state.actors["ally"].current_hp = 500.0
        fire_ult(eng, "w")
        assert math.isclose(hp(eng, "ally"), 500.0 + atk_eff * 0.2 * 2, rel_tol=1e-9)
        assert math.isclose(stats(eng, "ally")["dmg_bonus"]["all"], 0.48, rel_tol=1e-9)

    def test_ally_ult_no_trigger(self):
        eng = lc_engine("23051", s=1, actions=[BASIC, ULT], ally=True)
        eng.state.actors["ally"].current_hp = 500.0
        fire_ult(eng, "ally")
        assert math.isclose(hp(eng, "ally"), 500.0, rel_tol=1e-9), "队友开大不触发（source 过滤）"
        assert "LC_23051_REDOUBT" not in mods(eng, "ally")

    def test_path_gate(self):
        eng = lc_engine("23051", s=1, path="destruction", actions=[BASIC, ULT], ally=True)
        assert math.isclose(stats(eng, "w")["atk"], 1000 + 582.12, rel_tol=1e-9)
        eng.state.actors["ally"].current_hp = 500.0
        fire_ult(eng, "w")
        assert math.isclose(hp(eng, "ally"), 500.0, rel_tol=1e-9)
        assert "LC_23051_REDOUBT" not in mods(eng, "ally")


# ---------------------------------------------------------------------------
# 24002 记忆的质料：常驻效果抵抗（获盾/持盾减伤未覆盖）
# ---------------------------------------------------------------------------
class TestLC24002:
    def test_effect_res_s1(self):
        eng = lc_engine("24002", s=1)
        assert math.isclose(stats(eng, "w")["effect_res"], 0.08, rel_tol=1e-9)

    def test_effect_res_s5(self):
        eng = lc_engine("24002", s=5)
        assert math.isclose(stats(eng, "w")["effect_res"], 0.16, rel_tol=1e-9)

    def test_path_gate(self):
        eng = lc_engine("24002", s=1, path="destruction")
        assert math.isclose(stats(eng, "w")["effect_res"], 0.0, abs_tol=1e-12)


# ---------------------------------------------------------------------------
# 21002 余生的第一天：防御常驻（全属性抗性未覆盖——all_type_res 无消费端）
# ---------------------------------------------------------------------------
class TestLC21002:
    def test_def_s1(self):
        eng = lc_engine("21002", s=1)
        assert math.isclose(stats(eng, "w")["def_"], 463.05 * 1.16, rel_tol=1e-9)

    def test_def_s5(self):
        eng = lc_engine("21002", s=5)
        assert math.isclose(stats(eng, "w")["def_"], 463.05 * 1.24, rel_tol=1e-9)

    def test_all_res_pending(self):
        """全属性抗性未覆盖——无全抗 modifier."""
        eng = lc_engine("21002", s=1)
        assert "LC_21002_ALL_RES" not in mods(eng, "w")


# ---------------------------------------------------------------------------
# 21043 两个人的演唱会：防御常驻（持盾计数增伤未覆盖）
# ---------------------------------------------------------------------------
class TestLC21043:
    def test_def_s1(self):
        eng = lc_engine("21043", s=1)
        assert math.isclose(stats(eng, "w")["def_"], 463.05 * 1.16, rel_tol=1e-9)

    def test_def_s5(self):
        eng = lc_engine("21043", s=5)
        assert math.isclose(stats(eng, "w")["def_"], 463.05 * 1.32, rel_tol=1e-9)

    def test_shield_count_dmg_pending(self):
        """持盾角色计数增伤未覆盖——无 shield 计数查询通道."""
        eng = lc_engine("21043", s=1)
        assert math.isclose(stats(eng, "w")["dmg_bonus"].get("all", 0.0), 0.0, abs_tol=1e-12)


# ---------------------------------------------------------------------------
# 21053 愿旅途永远坦然：护盾量常驻 + 持盾增伤（on_turn_start 懒扫描挂/摘）
# ---------------------------------------------------------------------------
def grant_shield(eng, aid, *, source="w"):
    """给指定成员挂测试盾（套件无护盾构造封装）."""
    eng.state.actors[aid].shields.append(
        ShieldInstance(shield_id=f"S_{aid}", name="测试盾", remaining=500.0,
                       source_id=source))


class TestLC21053:
    def test_shield_bonus_s1(self):
        eng = lc_engine("21053", s=1)
        assert math.isclose(stats(eng, "w")["shield_bonus"], 0.12, rel_tol=1e-9)

    def test_shield_bonus_s5(self):
        eng = lc_engine("21053", s=5)
        assert math.isclose(stats(eng, "w")["shield_bonus"], 0.24, rel_tol=1e-9)

    def test_shielded_dmg_collected(self):
        """S1：装备员持盾 → 扫描挂上 all_dmg +12%；无盾队友不挂（逐受益人两侧）."""
        eng = lc_engine("21053", s=1, ally=True)
        grant_shield(eng, "w")
        emit(eng, "on_turn_start", actor="w")
        assert "LC_21053_SHIELDED_DMG" in mods(eng, "w")
        assert "LC_21053_SHIELDED_DMG" not in mods(eng, "ally"), "无盾队友不挂"
        assert math.isclose(stats(eng, "w")["dmg_bonus"]["all"], 0.12, rel_tol=1e-9)

    def test_shielded_dmg_removed_when_shield_gone(self):
        """盾破/消失 → 下次扫描摘除（懒扫描挂/摘互补）."""
        eng = lc_engine("21053", s=1)
        w = eng.state.actors["w"]
        grant_shield(eng, "w")
        emit(eng, "on_turn_start", actor="w")
        assert "LC_21053_SHIELDED_DMG" in mods(eng, "w")
        w.shields.clear()
        emit(eng, "on_turn_start", actor="w")
        assert "LC_21053_SHIELDED_DMG" not in mods(eng, "w")

    def test_shielded_dmg_axis_s1(self):
        """伤害轴：持盾装备员普攻 = atk×1.12×Z（S1）；无盾 = 裸伤（两侧）."""
        atk = 1000 + 370.44
        eng = lc_engine("21053", s=1)
        e1 = eng.state.actors["e1"]
        hp1 = e1.current_hp
        cast(eng, "w", "t_basic")
        assert math.isclose(hp1 - e1.current_hp, atk * Z, rel_tol=1e-9), "无盾裸伤"
        grant_shield(eng, "w")
        emit(eng, "on_turn_start", actor="w")
        hp1 = e1.current_hp
        cast(eng, "w", "t_basic")
        assert math.isclose(hp1 - e1.current_hp, atk * 1.12 * Z, rel_tol=1e-9)

    def test_shielded_dmg_path_gated(self):
        eng = lc_engine("21053", s=1, path="destruction")
        grant_shield(eng, "w")
        emit(eng, "on_turn_start", actor="w")
        assert "LC_21053_SHIELDED_DMG" not in mods(eng, "w")
        assert math.isclose(stats(eng, "w")["dmg_bonus"].get("all", 0.0), 0.0, abs_tol=1e-12)
