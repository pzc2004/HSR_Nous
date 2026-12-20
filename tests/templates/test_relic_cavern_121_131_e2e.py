"""121-131 族遗器 e2e：staging→机制库验收批（human_queue 分诊落版）.

本批 5 套（121/122/128/129/131），每套 2 件/4 件分例——2 件只触发 2pc、4 件全触发。
fixture 修正/挡因条目见各 fixture 头注。

口径常数（110-120 族同模子）：装备员 atk 1000 / spd 100 / hp 3000，inline scaling atk 1.0；
假人 def 1000 → 防御区 0.5；弱点全配 → 抗性 1.0；未击破 0.9；期望暴击区 1.025
（crit 0.05/0.5）。直伤基准（无增伤）= 1000×0.5×0.9×1.025 = 461.25。
"""
from __future__ import annotations

import pytest

from tests._kit import BASIC, action, cast, emit, fire_ult, relic_engine, stats, wearer

# ---------------------------------------------------------------------------
# 行动（共享构造器 action + 本族变体）
# ---------------------------------------------------------------------------

_BASIC_FIRE = BASIC
_SKILL_FIRE = action("skill", energy_gain=0)
_SKILL_ALLY = {"action_id": "t_skill_a", "name": "战技·辅", "action_type": "skill",
               "target_type": "ally_single", "skill_point_cost": 1, "energy_gain": 0}
_ULT_FIRE = action("ultimate", toughness_dmg=20)
_ULT_ALLY = {"action_id": "t_ult_a", "name": "终结技·辅", "action_type": "ultimate",
             "target_type": "ally_single", "energy_cost": 100, "energy_gain": 0}

#: 直伤链：防御区×未击破×期望暴击区
Z = 0.5 * 0.9 * 1.025
#: 122 专用：2pc 暴击率 +8% → 期望暴击区 0.13×1.5+0.87=1.065
Z122 = 0.5 * 0.9 * 1.065


# ---------------------------------------------------------------------------
# 121 重循苦旅的司铎：2pc 速度 +6%；4pc 对我方单体放技挂目标暴伤叠层
# ---------------------------------------------------------------------------
class TestRelic121Sacerdos:
    def test_4pc_crit_dmg_on_ally_skill(self):
        """4pc：对我方单体放战技 → 目标暴伤 +18%（2 回合）；再放叠 2 层 +36%（cap 2）."""
        ally = wearer(actor_id="a")
        eng = relic_engine("121", 4, actions=(_BASIC_FIRE, _SKILL_ALLY), extra=(ally,))
        cast(eng, "w", "t_skill_a", target="a")
        assert stats(eng, "a")["crit_dmg"] == pytest.approx(0.5 + 0.18)
        assert eng.state.actors["a"].modifiers["SET_121_CRITDMG"].duration == 2
        cast(eng, "w", "t_skill_a", target="a")
        assert stats(eng, "a")["crit_dmg"] == pytest.approx(0.5 + 0.36)
        cast(eng, "w", "t_skill_a", target="a")
        assert eng.state.actors["a"].modifiers["SET_121_CRITDMG"].stacks == 2, "cap 2"
        assert stats(eng, "a")["crit_dmg"] == pytest.approx(0.5 + 0.36)

    def test_4pc_ally_ult_also_triggers(self):
        ally = wearer(actor_id="a")
        eng = relic_engine("121", 4, actions=(_BASIC_FIRE, _ULT_ALLY), extra=(ally,))
        fire_ult(eng, "w", "t_ult_a", target="a")
        assert stats(eng, "a")["crit_dmg"] == pytest.approx(0.5 + 0.18)

    def test_2pc_only_no_4pc(self):
        ally = wearer(actor_id="a")
        eng = relic_engine("121", 2, actions=(_BASIC_FIRE, _SKILL_ALLY), extra=(ally,))
        cast(eng, "w", "t_skill_a", target="a")
        assert stats(eng, "a")["crit_dmg"] == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# 122 识海迷坠的学者：2pc 暴击率 +8%；4pc 战技/终结技增伤 + 终结技后下次战技加增
# ---------------------------------------------------------------------------
class TestRelic122Scholar:
    def test_4pc_skill_ult_dmg(self):
        """4pc：战技/终结技 +20%（类型桶常驻）；普攻不吃."""
        eng = relic_engine("122", 4, actions=(_BASIC_FIRE, _SKILL_FIRE, _ULT_FIRE))
        assert stats(eng)["dmg_bonus"]["skill_dmg_boost"] == pytest.approx(0.2)
        assert stats(eng)["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.2)
        assert cast(eng, "w", "t_skill") == pytest.approx(1000 * 1.2 * Z122)
        assert cast(eng, "w", "t_basic") == pytest.approx(1000 * 1.0 * Z122)
        assert fire_ult(eng, "w", "t_ult") == pytest.approx(1000 * 1.2 * Z122)

    def test_4pc_next_skill_after_ult(self):
        """终结技后下一次战技额外 +25%（hit_condition scoped）；再下次战技回落 +20%."""
        eng = relic_engine("122", 4, actions=(_BASIC_FIRE, _SKILL_FIRE, _ULT_FIRE))
        fire_ult(eng, "w", "t_ult")
        assert cast(eng, "w", "t_skill") == pytest.approx(1000 * 1.45 * Z122)
        assert cast(eng, "w", "t_skill") == pytest.approx(1000 * 1.2 * Z122), "一次性消费"

    def test_2pc_only_no_4pc(self):
        eng = relic_engine("122", 2, actions=(_BASIC_FIRE, _SKILL_FIRE, _ULT_FIRE))
        assert cast(eng, "w", "t_skill") == pytest.approx(1000 * 1.0 * Z122)


# ---------------------------------------------------------------------------
# 129 闪耀功勋的魔法少女：2pc 暴伤 +16%；4pc 欢愉伤无视防御 10%（2026-09-23 落地）
# + 每累计 5 笑点额外无视 1%×N 钳 10（2026-10-12 落地——装备侧
# custom_resources 通道 + hit_stat_exprs 命中域折算）
# ---------------------------------------------------------------------------
class TestRelic129MagicalGirl:
    @staticmethod
    def _elation_dmg(eng):
        """欢愉路由直测（settle elation——hit_condition 命中域 def_pen 消费端）."""
        w, e1 = eng.state.actors["w"], eng.state.actors["e1"]
        return eng.pipeline.settle_damage(
            "elation", w, e1, element="fire",
            params={"ability_multiplier": 1000.0, "punchline_source": 30.0}).value

    @staticmethod
    def _direct_dmg(eng):
        w, e1 = eng.state.actors["w"], eng.state.actors["e1"]
        return eng.pipeline.settle_damage(
            "direct", w, e1,
            action=next(iter(eng.actions_by_actor.get("w", [])), None),
            params={"base_override": 1000.0}).value

    def test_4pc_base_def_pen(self):
        """4pc 基础半生效钉：欢愉路由 10% 穿透（defMulti 100/190）；直伤路由不吃（反例）."""
        eng = relic_engine("129", 4)
        assert eng.state.actors["w"].resources.get("rec_129_punch_tally", 0.0) == 0.0, (
            "累计池初始化（装备侧 custom_resources 通道）")
        base = self._elation_dmg(eng)
        naked = base * 0.5 / (100 / 190)   # 折回零穿透基准（defMulti 100/190 → 0.5）
        eng2 = relic_engine("129", 2)             # 2pc 无 4pc → 零穿透
        assert self._elation_dmg(eng2) == pytest.approx(naked, rel=1e-9), "2pc 无穿透（反例）"

    def test_4pc_stack_tally_and_fold(self):
        """叠层半生效钉：笑点获得累计 → min(//5,10)×1% 命中域折算——13 点=2 层
        （0.10+0.02 → defMulti 100/186）；负向清池不计；钳 10 层."""
        eng = relic_engine("129", 4)
        w = eng.state.actors["w"]
        v0 = self._elation_dmg(eng)
        eng._gain_resource(w, "punchline", 13.0)
        assert w.resources["rec_129_punch_tally"] == 13.0, "正向获得累计"
        v2 = self._elation_dmg(eng)
        ratio = (100 / (100 * (1 - 0.12) + 100)) / (100 / (100 * (1 - 0.10) + 100))
        assert v2 / v0 == pytest.approx(ratio, rel=1e-9), "2 层穿透增量比"
        eng._gain_resource(w, "punchline", -13.0)   # 阿哈清池负向——不计入累计
        assert w.resources["rec_129_punch_tally"] == 13.0, "负向清池不计（反例）"
        eng._gain_resource(w, "punchline", 60.0)    # 累计 73 → 14 层 → 钳 10
        v10 = self._elation_dmg(eng)
        ratio_cap = (100 / (100 * (1 - 0.20) + 100)) / (100 / (100 * (1 - 0.10) + 100))
        assert v10 / v0 == pytest.approx(ratio_cap, rel=1e-9), "钳 10 层（0.10+0.10）"

    def test_direct_route_unaffected(self):
        """反例：直伤路由（非欢愉伤害）不吃本件穿透（hit_condition 路由标识闸）."""
        eng = relic_engine("129", 4, actions=(_BASIC_FIRE,))
        eng._gain_resource(eng.state.actors["w"], "punchline", 30.0)
        v_129 = self._direct_dmg(eng)
        eng2 = relic_engine("129", 2, actions=(_BASIC_FIRE,))
        assert v_129 == pytest.approx(self._direct_dmg(eng2), rel=1e-9), (
            "直伤路由 4pc 与 2pc 同值（穿透不命中）")


# ---------------------------------------------------------------------------
# 131 星如我见的领航员：4pc 进战/战技叠层（战技终结技增伤），回合开始/终结技后摘除
# ---------------------------------------------------------------------------
class TestRelic131Navigator:
    def test_4pc_battle_start_stack(self):
        eng = relic_engine("131", 4, actions=(_BASIC_FIRE, _SKILL_FIRE, _ULT_FIRE))
        assert eng.state.actors["w"].modifiers["SET_131_NAV_STACK"].stacks == 1
        assert stats(eng)["dmg_bonus"]["skill_dmg_boost"] == pytest.approx(0.18)
        assert stats(eng)["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.18)

    def test_4pc_skill_stacks_cap3(self):
        eng = relic_engine("131", 4, actions=(_BASIC_FIRE, _SKILL_FIRE))
        cast(eng, "w", "t_skill")
        assert eng.state.actors["w"].modifiers["SET_131_NAV_STACK"].stacks == 2
        assert stats(eng)["dmg_bonus"]["skill_dmg_boost"] == pytest.approx(0.36)
        cast(eng, "w", "t_skill")
        cast(eng, "w", "t_skill")
        assert eng.state.actors["w"].modifiers["SET_131_NAV_STACK"].stacks == 3
        assert stats(eng)["dmg_bonus"]["skill_dmg_boost"] == pytest.approx(0.54)

    def test_4pc_turn_start_and_ult_remove(self):
        """回合开始 -1 层；施放终结技后 -1 层（on_ultimate 在终结技结算后发射）."""
        eng = relic_engine("131", 4, actions=(_BASIC_FIRE, _SKILL_FIRE, _ULT_FIRE))
        cast(eng, "w", "t_skill")                       # 2 层
        emit(eng, "on_turn_start", actor="w")
        assert eng.state.actors["w"].modifiers["SET_131_NAV_STACK"].stacks == 1
        fire_ult(eng, "w", "t_ult")
        assert eng.state.actors["w"].modifiers["SET_131_NAV_STACK"].stacks == 0
        assert stats(eng)["dmg_bonus"]["skill_dmg_boost"] == pytest.approx(0.0)

    def test_2pc_only_no_stacks(self):
        eng = relic_engine("131", 2, actions=(_BASIC_FIRE, _SKILL_FIRE))
        assert "SET_131_NAV_STACK" not in eng.state.actors["w"].modifiers
        assert stats(eng)["atk"] == pytest.approx(1000 * 1.12)
