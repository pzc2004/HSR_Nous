"""遗器 101-109 族（开服洞穴遗器第一批）e2e：staging→机制库验收批.

9 套（101/102/103/104/105/106/107/108/109），每套 2 件/4 件分例——2 件只触发 2pc、
4 件全触发。fixture 修正条目见各 fixture 头注。

口径常数（手算对轴）：装备员 atk 1000 / spd 100 / hp 3000，inline 行动 scaling atk 1.0；
假人 def 1000 → 防御区 0.5（lv80：1000/(1000+1000)），弱点全配 → 抗性区 1.0，
未击破 0.9，期望暴击区 = 0.05×1.5+0.95 = 1.025。直伤基准（无增伤）=
1000×0.5×0.9×1.025 = 461.25；带 2pc 元素增伤 0.1 → 507.375。
敌方反打装备员（无套装）：res 区 0.8（非弱点默认抗 0.2）→ 1000×0.5×0.8×0.9×1.025 = 369。
"""
from __future__ import annotations


import pytest

from tests._kit import action, cast, dummy, emit, fire_ult, relic_engine, stage, stats

Z = 0.5 * 0.9 * 1.025          # 直伤链：防御区×未击破×期望暴击区
CZ = 1.025                     # 期望暴击区（crit 0.05/0.5）


def _basic(dmg_type="fire"):
    """本族普攻（产 1 战技点、火属性缺省）."""
    return action("basic", damage_type=dmg_type, skill_point_gain=1)


_SKILL = action("skill", skill_point_cost=1)
_ULT = {"action_id": "t_ult", "name": "终结技", "action_type": "ultimate",
        "target_type": "single", "damage_type": "fire",
        "scaling": [{"atk": 1.0}], "toughness_dmg": 30}


class TestRelic101Passerby:
    """云无留迹的过客（101）：2pc 治疗量+10%（heal_bonus）；4pc 开局+1 战技点."""

    def test_2pc_heal_bonus(self):
        eng = relic_engine("101", 2, actions=(_basic(),))
        assert stats(eng)["heal_bonus"] == pytest.approx(0.1)
        # 行为：治疗管线 100 基数 → 110
        w = eng.state.actors["w"]
        assert eng.pipeline.heal(w, w, 100.0).value == pytest.approx(110.0)

    def test_2pc_no_4pc_sp(self):
        eng = relic_engine("101", 2, actions=(_basic(),))
        assert eng.state.skill_points == 3, "2 件不触发 4pc 开局战技点"

    def test_4pc_battle_start_sp(self):
        eng = relic_engine("101", 4, actions=(_basic(),))
        assert eng.state.skill_points == 4, "战斗开始立即恢复 1 战技点（3→4）"
        assert stats(eng)["heal_bonus"] == pytest.approx(0.1), "4 件仍持 2pc"


class TestRelic102Musketeer:
    """野穗伴行的快枪手（102）：2pc atk+12%；4pc spd+6% + 普攻增伤 10%."""

    def test_2pc_atk(self):
        eng = relic_engine("102", 2, actions=(_basic(),))
        p = stats(eng)
        assert p["atk"] == pytest.approx(1120.0), "atk = 1000×1.12"
        assert p["spd"] == pytest.approx(100.0), "2 件无 4pc 速度"
        assert cast(eng, "w", "t_basic") == pytest.approx(1120.0 * Z), (
            "普攻 = 1120×0.5×0.9×1.025 = 516.6（无普攻增伤桶）")

    def test_4pc_spd_and_basic_boost(self):
        eng = relic_engine("102", 4, actions=(_basic(),))
        p = stats(eng)
        assert p["atk"] == pytest.approx(1120.0)
        assert p["spd"] == pytest.approx(106.0), "spd = 100×1.06"
        assert p["dmg_bonus"].get("basic_dmg_boost", 0.0) == pytest.approx(0.1)
        assert cast(eng, "w", "t_basic") == pytest.approx(1120.0 * 1.1 * Z), (
            "普攻 = 1120×1.1×0.5×0.9×1.025 = 568.26")


class TestRelic104GlacialForest:
    """密林卧雪的猎人（104）：2pc 冰伤+10%；4pc 终结技后暴伤+25% 持续 2 回合."""

    def test_2pc_ice_dmg_no_ult_buff(self):
        eng = relic_engine("104", 2,
                           actions=(_basic("ice"), dict(_ULT, damage_type="ice")))
        assert stats(eng)["dmg_bonus"].get("ice", 0.0) == pytest.approx(0.1)
        fire_ult(eng, "w")
        assert stats(eng)["crit_dmg"] == pytest.approx(0.5), "2 件终结技不挂暴伤"
        assert "SET_104_ULT_CRITDMG" not in eng.state.actors["w"].modifiers

    def test_4pc_crit_dmg_after_ult(self):
        eng = relic_engine("104", 4,
                           actions=(_basic("ice"), dict(_ULT, damage_type="ice")))
        fire_ult(eng, "w")
        mod = eng.state.actors["w"].modifiers.get("SET_104_ULT_CRITDMG")
        assert mod is not None and mod.duration == 2, "暴伤 buff 持续 2 回合"
        assert stats(eng)["crit_dmg"] == pytest.approx(0.75)
        # 暴伤 0.75 后期望暴击区 = 0.05×1.75+0.95 = 1.0375
        cz = 0.05 * 1.75 + 0.95
        assert cast(eng, "w", "t_basic") == pytest.approx(1000.0 * 1.1 * 0.5 * 0.9 * cz), (
            "冰普攻 = 1000×1.1×0.5×0.9×1.0375 = 513.5625")


class TestRelic105StreetwiseBoxing:
    """街头出身的拳王（105）：2pc 物理+10%；4pc 攻击/受击叠攻 5%/层，上限 5 层."""

    def test_2pc_physical_no_stacks(self):
        eng = relic_engine("105", 2, actions=(_basic("physical"),))
        assert stats(eng)["dmg_bonus"].get("physical", 0.0) == pytest.approx(0.1)
        cast(eng, "w", "t_basic")
        assert "SET105_4PC_ATK" not in eng.state.actors["w"].modifiers, "2 件行动不叠层"

    def test_4pc_stacking(self):
        eng = relic_engine("105", 4, actions=(_basic("physical"),))
        w = eng.state.actors["w"]
        cast(eng, "w", "t_basic")
        assert w.modifiers["SET105_4PC_ATK"].stacks == 1
        assert stats(eng)["atk"] == pytest.approx(1050.0), "1 层 atk = 1000×1.05"
        # 受击叠层（after_being_hit 真事件载荷）
        emit(eng, "after_being_hit", amount=100.0, absorbed=0.0, damage_type="fire",
             source="e1", target="w", is_critical=False, action_type="basic",
             actor_type="monster", hit_targets=["w"], seg_index=0)
        assert w.modifiers["SET105_4PC_ATK"].stacks == 2
        assert stats(eng)["atk"] == pytest.approx(1100.0), "2 层 atk = 1000×1.10"
        # 再 4 动 → 6 层触发，上限 5 截断
        for _ in range(4):
            cast(eng, "w", "t_basic")
        assert w.modifiers["SET105_4PC_ATK"].stacks == 5, "上限 5 层"
        assert stats(eng)["atk"] == pytest.approx(1250.0), "5 层 atk = 1000×1.25"
        assert cast(eng, "w", "t_basic") == pytest.approx(1250.0 * 1.1 * Z), (
            "满层物理普攻 = 1250×1.1×0.5×0.9×1.025 = 634.21875")


class TestRelic106GuardOfSnow:
    """戍卫风雪的铁卫（106）：2pc 减伤 8%；4pc 回合开始 hp≤50% 回血 8% 上限 + 5 能量."""

    def test_2pc_dmg_reduction(self):
        eng = relic_engine("106", 2, actions=(_basic(),))
        assert stats(eng)["dmg_bonus"].get("dmg_reduction", 0.0) == pytest.approx(0.08)
        # 行为：敌方反打（atk 1000/scaling 1.0/fire）——res 0.8、def 0.5、未击破 0.9、
        # 期望暴击 1.025、减伤区 0.92 → 339.48
        e1, w = eng.state.actors["e1"], eng.state.actors["w"]
        act = next(a for a in eng.actions_by_actor["w"] if a.action_id == "t_basic")
        assert eng.pipeline.settle_damage("direct", e1, w, action=act).value == pytest.approx(339.48)

    def test_2pc_no_4pc_heal(self):
        eng = relic_engine("106", 2, actions=(_basic(),))
        w = eng.state.actors["w"]
        w.current_hp = 1000.0
        emit(eng, "on_turn_start", actor="w")
        assert w.current_hp == 1000.0 and w.current_energy == 0.0, "2 件无 4pc 回血回能"

    def test_4pc_turn_start_heal_energy(self):
        eng = relic_engine("106", 4, actions=(_basic(),))
        w = eng.state.actors["w"]
        w.current_hp = 1000.0   # 33% ≤ 50% 触发
        emit(eng, "on_turn_start", actor="w")
        assert w.current_hp == pytest.approx(1240.0), "回血 = 3000×0.08×(1+0) = 240"
        assert w.current_energy == pytest.approx(5.0), "回能 5 点（ERR=1.0）"

    def test_4pc_hp_gate(self):
        eng = relic_engine("106", 4, actions=(_basic(),))
        w = eng.state.actors["w"]
        w.current_hp = 2000.0   # 67% > 50% 不触发
        emit(eng, "on_turn_start", actor="w")
        assert w.current_hp == 2000.0 and w.current_energy == 0.0
        # 敌方回合开始不触发（$event.actor 门）
        w.current_hp = 1000.0
        emit(eng, "on_turn_start", actor="e1")
        assert w.current_hp == 1000.0


class TestRelic107Firesmith:
    """熔岩锻铸的火匠（107）：2pc 火伤+10%；4pc 战技增伤 12% + 终结技后下一击火伤 12%."""

    def test_2pc_fire_no_skill_boost(self):
        eng = relic_engine("107", 2, actions=(_basic(), _SKILL))
        assert stats(eng)["dmg_bonus"].get("fire", 0.0) == pytest.approx(0.1)
        assert cast(eng, "w", "t_skill") == pytest.approx(1000.0 * 1.1 * Z), (
            "2 件战技只吃火伤桶 = 507.375（无战技增伤桶）")

    def test_4pc_skill_boost(self):
        eng = relic_engine("107", 4, actions=(_basic(), _SKILL, _ULT))
        assert stats(eng)["dmg_bonus"].get("skill_dmg_boost", 0.0) == pytest.approx(0.12)
        assert cast(eng, "w", "t_skill") == pytest.approx(1000.0 * 1.22 * Z), (
            "战技 = 1000×(1+0.1+0.12)×0.5×0.9×1.025 = 562.725")

    def test_4pc_next_attack_fire_boost(self):
        eng = relic_engine("107", 4, actions=(_basic(), _SKILL, _ULT))
        assert cast(eng, "w", "t_basic") == pytest.approx(1000.0 * 1.1 * Z), "开大前普攻无 buff"
        fire_ult(eng, "w")
        assert "SET_107_FIRE_DMG_NEXT_ATK" in eng.state.actors["w"].modifiers
        assert cast(eng, "w", "t_basic") == pytest.approx(1000.0 * 1.22 * Z), (
            "开大后下一击 = 1000×(1+0.1+0.12)×0.5×0.9×1.025 = 562.725")
        assert "SET_107_FIRE_DMG_NEXT_ATK" not in eng.state.actors["w"].modifiers, (
            "下一击结算后 buff 消费（tick_anchor on_action）")
        assert cast(eng, "w", "t_basic") == pytest.approx(1000.0 * 1.1 * Z), "第二击回归无 buff"


class TestRelic108GeniusOfStars:
    """繁星璀璨的天才（108）：2pc 量子+10%；4pc 无条件无视 10% 防御 + 量子弱点额外 10%
    （2026-10-12 落地——has_weakness 通道① + scoped def_pen 命中域）."""

    def test_2pc_quantum_no_def_pen(self):
        eng = relic_engine("108", 2, actions=(_basic("quantum"),))
        assert stats(eng)["dmg_bonus"].get("quantum", 0.0) == pytest.approx(0.1)
        assert stats(eng)["def_pen"] == pytest.approx(0.0), "2 件无防御无视"
        assert cast(eng, "w", "t_basic") == pytest.approx(1000.0 * 1.1 * Z)

    def test_4pc_def_pen(self):
        """4pc：无条件 def_pen 0.1（面板）；假人有量子弱点 → scoped 额外 0.1（面板不读、
        命中域计入）——量子普攻 def 区 1000/(1000×0.8+1000)=1000/1800."""
        eng = relic_engine("108", 4, actions=(_basic("quantum"),))
        assert stats(eng)["def_pen"] == pytest.approx(0.1)
        assert cast(eng, "w", "t_basic") == pytest.approx(
            1000.0 * 1.1 * (1000.0 / 1800.0) * 0.9 * CZ), (
            "量子普攻 = 1100×(1000/1800)×0.9×1.025（量子弱点额外 0.1 已落地）")

    def test_4pc_scoped_def_pen_gate(self):
        """弱点门控两侧（2026-10-12 落地钉）：目标有量子弱点 → 额外 0.1（def 区 1000/1800）；
        无量子弱点 → 只无条件 0.1（def 区 1000/1900）。火普攻隔离增伤区（2pc 量子伤不命中，
        条件只读目标弱点列表、与攻击属性无关）。"""
        eng = relic_engine("108", 4, actions=(_basic(),))   # 火普攻；假人全弱点含量子
        assert cast(eng, "w", "t_basic") == pytest.approx(
            1000.0 * (1000.0 / 1800.0) * 0.9 * CZ), "有量子弱点 → def_pen 0.2"
        stage_no_q = stage(dummy(weakness=["fire", "ice", "thunder", "wind",
                                           "imaginary", "physical"]))
        eng2 = relic_engine("108", 4, actions=(_basic(),), st=stage_no_q)
        assert cast(eng2, "w", "t_basic") == pytest.approx(
            1000.0 * (1000.0 / 1900.0) * 0.9 * CZ), "无量子弱点 → 只无条件 def_pen 0.1"


class TestRelic109SizzlingThunder:
    """激奏雷电的乐队（109）：2pc 雷伤+10%；4pc 施放战技后攻+20% 持续 1 回合."""

    def test_2pc_thunder_no_atk_buff(self):
        eng = relic_engine("109", 2,
                           actions=(_basic("thunder"), dict(_SKILL, damage_type="thunder")))
        assert stats(eng)["dmg_bonus"].get("thunder", 0.0) == pytest.approx(0.1)
        cast(eng, "w", "t_skill")
        assert stats(eng)["atk"] == pytest.approx(1000.0), "2 件战技不挂加攻"

    def test_4pc_atk_after_skill(self):
        eng = relic_engine("109", 4,
                           actions=(_basic("thunder"), dict(_SKILL, damage_type="thunder")))
        assert cast(eng, "w", "t_skill") == pytest.approx(1000.0 * 1.1 * Z), (
            "当次战技在 on_action（结算后）前出手——不自吃加攻（时序待实测见 fixture 头注）")
        mod = eng.state.actors["w"].modifiers.get("SET_109_4PC_ATK")
        assert mod is not None and mod.duration == 2, (
            "加攻 buff 已挂（duration 2 owner_turn_end = 覆盖至下回合末，修正②）")
        assert stats(eng)["atk"] == pytest.approx(1200.0), "atk = 1000×1.20"
        assert cast(eng, "w", "t_basic") == pytest.approx(1200.0 * 1.1 * Z), (
            "buff 后普攻 = 1200×1.1×0.5×0.9×1.025 = 608.85")
