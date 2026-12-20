"""丰饶光锥族 e2e：白值三围 + 机制行为手算对轴 + 命途门控 + 叠影差分。

覆盖 20001/20008/20015/21000/21007/21014/21021/21028/21035/21048/21055/
22001/23008/23013/23017/23032 丰饶光锥；口径常数见 `tests/_kit.py`。
"""
from __future__ import annotations

import pytest

from tests._kit import (BASIC, Z, action, cast, dummy, emit, energy, fire_ult, hp,
                        make_engine, remaining, stage, stats, team, wearer)

#: 显式不回能的行动变体——能量断言隔离行动回能
from tests._lc_white import white
BASIC_ZERO_E = action("basic", energy_gain=0)
BASIC_AOE = action("basic", action_id="t_basic_aoe", name="普攻·群",
                   target_type="aoe", energy_gain=0)
SKILL_ZERO_E = action("skill", energy_gain=0, skill_point_cost=1)
ULT_ZERO_E = action("ultimate", energy_gain=0)


def member(aid, *, path="abundance", lc=None, sup=1, actions=(BASIC,), base=None):
    """本族成员：默认丰饶命途的 inline 装备员/队友（lc=None 即不带光锥）。"""
    return wearer(lc, sup=sup, path=path, actor_id=aid, actions=actions, stats=base)


def lc_engine(lc_id, *, sup=1, path="abundance", actions=(BASIC,), extra=(), n_enemies=1,
              max_toughness=100, base=None):
    """本族对局：inline 装备员 + 可选队友 + n 个全弱点假人（fixed_av 1500）。"""
    w = wearer(lc_id, sup=sup, path=path, actions=actions, stats=base)
    enemies = [dummy(i + 1, max_toughness=max_toughness) for i in range(n_enemies)]
    return make_engine(team(w, *extra), stage(*enemies))


def heal100(eng):
    """装备员自疗 100 基数（heal_bonus 行为断言）。"""
    w = eng.state.actors["w"]
    return eng.pipeline.heal(w, w, 100.0).value


def heal_and_emit(eng, amount, source="w", target="w"):
    """真实治疗管线并手发 on_hp_increase（与治疗 hook 同口径同发射点）。"""
    st = eng.state.actors[source]
    tgt = eng.state.actors[target]
    tgt.current_hp = max(0.0, tgt.current_hp - 1e6)   # 打残确保实际回血
    result = eng.pipeline.heal(st, tgt, amount)
    actual = float(result.node.get("actualAmount", 0.0))
    excess = max(0.0, float(result.value) - actual)
    emit(eng, "on_hp_increase", amount=actual, excess=excess, source=source,
         reason="heal", target=target, action_id="")
    return actual


def hit(eng, source, target="e1", source_type="character"):
    """手发受击事件（期望模式 is_critical=False）。"""
    emit(eng, "after_being_hit", amount=100.0, absorbed=0.0, damage_type="fire",
         source=source, target=target, is_critical=False, seg_index=0,
         actor_type=source_type, action_type="basic", hit_targets=[target])


# ---------------------------------------------------------------------------
# 20001 物穰：治疗量 +12-24%（官方为战技/终结技施放域，此处按常驻计算，待实测）
# ---------------------------------------------------------------------------

class TestLC20001:
    def test_heal_bonus_s1(self):
        eng = lc_engine("20001")
        assert stats(eng)["heal_bonus"] == pytest.approx(0.12)
        assert heal100(eng) == pytest.approx(112.0)

    def test_heal_bonus_s5(self):
        eng = lc_engine("20001", sup=5)
        assert stats(eng)["heal_bonus"] == pytest.approx(0.24)
        assert heal100(eng) == pytest.approx(124.0)

    def test_path_mismatch(self):
        eng = lc_engine("20001", path="destruction")
        assert stats(eng)["heal_bonus"] == pytest.approx(0.0)
        assert heal100(eng) == pytest.approx(100.0)


# ---------------------------------------------------------------------------
# 20008 嘉果：战斗开始我方全体 +6-12 能量（吃 ERR）
# ---------------------------------------------------------------------------

class TestLC20008:
    def test_battle_start_energy_s1(self):
        eng = lc_engine("20008", extra=(member("a2", path=""),))
        assert energy(eng) == pytest.approx(6.0)
        assert energy(eng, "a2") == pytest.approx(6.0), "我方全体同回"

    def test_battle_start_energy_s5(self):
        eng = lc_engine("20008", sup=5)
        assert energy(eng) == pytest.approx(12.0)

    def test_path_mismatch(self):
        eng = lc_engine("20008", path="destruction")
        assert energy(eng) == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 20015 蕃息：装备者普攻后下一次行动提前 12-20%
# ---------------------------------------------------------------------------

class TestLC20015:
    def test_advance_after_basic_s1(self):
        eng = lc_engine("20015")
        assert remaining(eng) == pytest.approx(10000.0)
        cast(eng, "w", "t_basic")
        assert remaining(eng) == pytest.approx(8800.0)   # 提前 12% = 剩余距离 -1200

    def test_advance_after_basic_s5(self):
        eng = lc_engine("20015", sup=5)
        cast(eng, "w", "t_basic")
        assert remaining(eng) == pytest.approx(8000.0)   # 提前 20%

    def test_ally_basic_no_advance(self):
        eng = lc_engine("20015", extra=(member("a2", path=""),))
        cast(eng, "a2", "t_basic")
        assert remaining(eng) == pytest.approx(10000.0), "队友普攻不拉装备者的条"

    def test_path_mismatch(self):
        eng = lc_engine("20015", path="destruction")
        cast(eng, "w", "t_basic")
        assert remaining(eng) == pytest.approx(10000.0)


# ---------------------------------------------------------------------------
# 21000 一场术后对话：能量恢复效率 +8-16% + 治疗量 +12-24%（官方为终结技施放域，
# 此处按常驻计算，待实测）
# ---------------------------------------------------------------------------

class TestLC21000:
    def test_err_and_heal_s1(self):
        eng = lc_engine("21000")
        assert stats(eng)["energy_regen"] == pytest.approx(1.08)
        assert heal100(eng) == pytest.approx(112.0)
        cast(eng, "w", "t_basic")      # 默认普攻回能 20 × 1.08
        assert energy(eng) == pytest.approx(21.6)

    def test_err_and_heal_s5(self):
        eng = lc_engine("21000", sup=5)
        assert stats(eng)["energy_regen"] == pytest.approx(1.16)
        assert heal100(eng) == pytest.approx(124.0)

    def test_path_mismatch(self):
        eng = lc_engine("21000", path="destruction")
        assert stats(eng)["energy_regen"] == pytest.approx(1.0)
        assert heal100(eng) == pytest.approx(100.0)
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(20.0)


# ---------------------------------------------------------------------------
# 21007 同一种心情：治疗量 +10-20% + 施放战技时我方全体 +2-4 能量（吃 ERR）
# ---------------------------------------------------------------------------

class TestLC21007:
    def test_heal_and_skill_energy_s1(self):
        eng = lc_engine("21007", actions=(BASIC_ZERO_E, SKILL_ZERO_E),
                        extra=(member("a2", path=""),))
        assert heal100(eng) == pytest.approx(110.0)
        cast(eng, "w", "t_skill")
        assert energy(eng) == pytest.approx(2.0)
        assert energy(eng, "a2") == pytest.approx(2.0), "我方全体同回"

    def test_skill_energy_s5(self):
        eng = lc_engine("21007", sup=5, actions=(SKILL_ZERO_E,))
        assert heal100(eng) == pytest.approx(120.0)
        cast(eng, "w", "t_skill")
        assert energy(eng) == pytest.approx(4.0)

    def test_basic_no_energy(self):
        eng = lc_engine("21007", actions=(BASIC_ZERO_E,))
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(0.0), "普攻不触发战技回能"

    def test_path_mismatch(self):
        eng = lc_engine("21007", path="destruction", actions=(SKILL_ZERO_E,))
        assert heal100(eng) == pytest.approx(100.0)
        cast(eng, "w", "t_skill")
        assert energy(eng) == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 21014 此时恰好：效果抵抗 +16-32% + 治疗量=min(效果抵抗×#2, #3)（stat_exprs 现场求值）
# ---------------------------------------------------------------------------

class TestLC21014:
    def test_res_and_heal_s1(self):
        eng = lc_engine("21014")
        assert stats(eng)["effect_res"] == pytest.approx(0.16)
        # heal_bonus = min(0.33×0.16, 0.15) = 0.0528
        assert stats(eng)["heal_bonus"] == pytest.approx(0.33 * 0.16)
        assert heal100(eng) == pytest.approx(100 * (1 + 0.33 * 0.16))

    def test_heal_s5(self):
        eng = lc_engine("21014", sup=5)
        assert stats(eng)["effect_res"] == pytest.approx(0.32)
        # heal_bonus = min(0.45×0.32, 0.27) = 0.144
        assert stats(eng)["heal_bonus"] == pytest.approx(0.45 * 0.32)

    def test_heal_cap(self):
        eng = lc_engine("21014", base={"effect_res": 0.5})
        # 面板效果抵抗 0.66 → min(0.33×0.66, 0.15) = 0.15（封顶档）
        assert stats(eng)["heal_bonus"] == pytest.approx(0.15)
        assert heal100(eng) == pytest.approx(115.0)

    def test_path_mismatch(self):
        eng = lc_engine("21014", path="destruction")
        assert stats(eng)["effect_res"] == pytest.approx(0.0)
        assert stats(eng)["heal_bonus"] == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 21028 暖夜不会漫长：生命上限 +16-32% + 普攻/战技后我方全体按各自生命上限 +2-4% 回血
# ---------------------------------------------------------------------------

class TestLC21028:
    HP_S1 = 4058.4 * 1.16
    def test_hp_pct_and_aoe_heal_s1(self):
        eng = lc_engine("21028", actions=(BASIC_ZERO_E, SKILL_ZERO_E),
                        extra=(member("a2", path=""),))
        assert stats(eng)["hp"] == pytest.approx(self.HP_S1)
        eng.state.actors["w"].current_hp = 1000.0
        eng.state.actors["a2"].current_hp = 1000.0
        cast(eng, "w", "t_basic")
        assert hp(eng, "w") == pytest.approx(1000 + self.HP_S1 * 0.02)
        assert hp(eng, "a2") == pytest.approx(1000 + 3000 * 0.02), "各自生命上限缩放"
        eng.state.actors["w"].current_hp = 1000.0
        cast(eng, "w", "t_skill")
        assert hp(eng, "w") == pytest.approx(1000 + self.HP_S1 * 0.02), "战技同触发"

    def test_heal_s5(self):
        eng = lc_engine("21028", sup=5, actions=(BASIC_ZERO_E,))
        hp_s5 = 4058.4 * 1.32
        assert stats(eng)["hp"] == pytest.approx(hp_s5)
        eng.state.actors["w"].current_hp = 1000.0
        cast(eng, "w", "t_basic")
        assert hp(eng, "w") == pytest.approx(1000 + hp_s5 * 0.04)

    def test_ult_no_heal(self):
        eng = lc_engine("21028", actions=(ULT_ZERO_E,))
        eng.state.actors["w"].current_hp = 1000.0
        fire_ult(eng, "w")
        assert hp(eng, "w") == pytest.approx(1000.0), "终结技不触发"

    def test_path_mismatch(self):
        eng = lc_engine("21028", path="destruction", actions=(BASIC_ZERO_E,))
        assert stats(eng)["hp"] == pytest.approx(4058.4), "生命上限段不生效、白值仍在"
        eng.state.actors["w"].current_hp = 1000.0
        cast(eng, "w", "t_basic")
        assert hp(eng, "w") == pytest.approx(1000.0)


# ---------------------------------------------------------------------------
# 21035 何物为真：击破特攻 +24-48% + 普攻后自疗 2-4% 生命上限 + 800
# ---------------------------------------------------------------------------

class TestLC21035:
    def test_break_effect_and_heal_s1(self):
        eng = lc_engine("21035", actions=(BASIC_ZERO_E,))
        assert stats(eng)["break_effect"] == pytest.approx(0.24)
        eng.state.actors["w"].current_hp = 1000.0
        cast(eng, "w", "t_basic")
        assert hp(eng, "w") == pytest.approx(1000 + 0.02 * 4058.4 + 800)

    def test_heal_s5(self):
        eng = lc_engine("21035", sup=5, actions=(BASIC_ZERO_E,))
        assert stats(eng)["break_effect"] == pytest.approx(0.48)
        eng.state.actors["w"].current_hp = 1000.0
        cast(eng, "w", "t_basic")
        assert hp(eng, "w") == pytest.approx(1000 + 0.04 * 4058.4 + 800)

    def test_path_mismatch(self):
        eng = lc_engine("21035", path="destruction", actions=(BASIC_ZERO_E,))
        assert stats(eng)["break_effect"] == pytest.approx(0.0)
        eng.state.actors["w"].current_hp = 1000.0
        cast(eng, "w", "t_basic")
        assert hp(eng, "w") == pytest.approx(1000.0)


# ---------------------------------------------------------------------------
# 21048 梦的蒙太奇：速度 +8-12% + 攻击已击破目标回 3-5 能（每次攻击 1 次、每回合 2 次）
# ---------------------------------------------------------------------------

class TestLC21048:
    def test_spd_s1(self):
        assert stats(lc_engine("21048"))["spd"] == pytest.approx(108.0)

    def test_energy_proc_and_caps_s1(self):
        eng = lc_engine("21048", actions=(BASIC_ZERO_E,), max_toughness=30)
        for _ in range(3):               # 3 击削韧 30→0，第 3 击造成击破（命中前未破）
            cast(eng, "w", "t_basic")
        assert eng.state.actors["e1"].broken is True
        assert energy(eng) == pytest.approx(0.0), "造成击破的那一击不触发"
        cast(eng, "w", "t_basic")       # 第 4 击：命中前已破 → 触发 1
        assert energy(eng) == pytest.approx(3.0)
        assert eng.state.actors["w"].modifiers["LC_21048_PROC_TURN"].stacks == 1
        cast(eng, "w", "t_basic")       # 触发 2
        assert energy(eng) == pytest.approx(6.0)
        cast(eng, "w", "t_basic")       # 每回合 2 次上限
        assert energy(eng) == pytest.approx(6.0)
        emit(eng, "on_turn_start", actor="w")   # 回合开始重置
        assert eng.state.actors["w"].modifiers["LC_21048_PROC_TURN"].stacks == 2
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(9.0)

    def test_aoe_counts_once_per_attack(self):
        eng = lc_engine("21048", actions=(BASIC_AOE,), n_enemies=2, max_toughness=30)
        for _ in range(3):
            cast(eng, "w", "t_basic_aoe")
        assert eng.state.actors["e1"].broken and eng.state.actors["e2"].broken
        cast(eng, "w", "t_basic_aoe")   # 群攻命中 2 个已破目标 → 按一次攻击计 1 次
        assert energy(eng) == pytest.approx(3.0)

    def test_energy_proc_s5(self):
        eng = lc_engine("21048", sup=5, actions=(BASIC_ZERO_E,), max_toughness=30)
        assert stats(eng)["spd"] == pytest.approx(112.0)
        for _ in range(4):
            cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(5.0)

    def test_path_mismatch(self):
        eng = lc_engine("21048", path="destruction", actions=(BASIC_ZERO_E,), max_toughness=30)
        assert stats(eng)["spd"] == pytest.approx(100.0)
        for _ in range(4):
            cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 21055 直到明天的明天：治疗量 +12-24% + 我方目标 HP≥50% 时增伤 +12-20%（逐目标门控）
# ---------------------------------------------------------------------------

class TestLC21055:
    def test_heal_and_conditional_dmg_s1(self):
        eng = lc_engine("21055", extra=(member("a2", path=""),))
        assert heal100(eng) == pytest.approx(112.0)
        assert stats(eng)["dmg_bonus"]["all"] == pytest.approx(0.12), "满血生效"
        assert stats(eng, "a2")["dmg_bonus"]["all"] == pytest.approx(0.12), "队友同生效"
        eng.state.actors["a2"].current_hp = 1200.0      # a2 掉到 40%
        assert stats(eng, "a2")["dmg_bonus"].get("all", 0.0) == pytest.approx(0.0), \
            "逐目标门控：a2 失效不影响装备者"
        assert stats(eng)["dmg_bonus"]["all"] == pytest.approx(0.12)
        eng.state.actors["w"].current_hp = 1200.0       # 装备者掉到 40%
        assert stats(eng)["dmg_bonus"].get("all", 0.0) == pytest.approx(0.0)

    def test_damage_number_s1(self):
        eng = lc_engine("21055")
        dmg = 1476.28 * Z                     # 攻击含光锥白值 476.28
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(dmg * 1.12)
        eng.state.actors["w"].current_hp = 1200.0
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(dmg), "低于 50% 无增伤"

    def test_dmg_s5(self):
        eng = lc_engine("21055", sup=5)
        assert heal100(eng) == pytest.approx(124.0)
        assert stats(eng)["dmg_bonus"]["all"] == pytest.approx(0.2)

    def test_path_mismatch(self):
        eng = lc_engine("21055", path="destruction")
        assert heal100(eng) == pytest.approx(100.0)
        assert stats(eng)["dmg_bonus"].get("all", 0.0) == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 23008 棺的回响：攻击力 +24-40% + 攻击每击中 1 敌回 3-5 能（每次攻击 ≤3 次）
#   + 终结技后我方全体速度 +12-20（1 回合）
# ---------------------------------------------------------------------------

class TestLC23008:
    def test_attack_energy_single_s1(self):
        eng = lc_engine("23008", actions=(BASIC_ZERO_E,))
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(3.0)
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(6.0), "每次攻击后额度补满"

    def test_attack_energy_aoe_cap_s1(self):
        eng = lc_engine("23008", actions=(BASIC_AOE,), n_enemies=4)
        cast(eng, "w", "t_basic_aoe")
        assert energy(eng) == pytest.approx(9.0), "4 目标按每次攻击最多 3 次截断"

    def test_ult_spd_buff_s1(self):
        eng = lc_engine("23008", actions=(ULT_ZERO_E,), extra=(member("a2", path=""),))
        fire_ult(eng, "w")
        assert stats(eng)["spd"] == pytest.approx(112.0)
        assert stats(eng, "a2")["spd"] == pytest.approx(112.0), "我方全体同加速"
        mod = eng.state.actors["w"].modifiers["LC_23008_SPD_BUFF"]
        assert mod.duration == 1
        assert energy(eng) == pytest.approx(3.0), "终结技攻击同触发击中回能"

    def test_s5(self):
        eng = lc_engine("23008", sup=5, actions=(ULT_ZERO_E,))
        assert stats(eng)["atk"] == pytest.approx((1000 + white("23008")[1]) * 1.4)
        fire_ult(eng, "w")
        assert stats(eng)["spd"] == pytest.approx(120.0)
        assert energy(eng) == pytest.approx(5.0)

    def test_path_mismatch(self):
        eng = lc_engine("23008", path="destruction", actions=(ULT_ZERO_E,))
        fire_ult(eng, "w")
        assert stats(eng)["spd"] == pytest.approx(100.0)
        assert energy(eng) == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 23013 时节不居：生命上限 +18-30% + 治疗量 +12-20%
# （装备者治疗量记入记录池，我方攻击命中触发 池×#3 附加伤害）
# ---------------------------------------------------------------------------

class TestLC23013:
    def test_hp_and_heal_s1(self):
        eng = lc_engine("23013")
        assert stats(eng)["hp"] == pytest.approx((3000 + white("23013")[0]) * 1.18)
        assert heal100(eng) == pytest.approx(112.0)

    def test_hp_and_heal_s5(self):
        eng = lc_engine("23013", sup=5)
        assert stats(eng)["hp"] == pytest.approx((3000 + white("23013")[0]) * 1.3)
        assert heal100(eng) == pytest.approx(120.0)

    def test_path_mismatch(self):
        eng = lc_engine("23013", path="destruction")
        assert heal100(eng) == pytest.approx(100.0)

    def test_record_pool_and_trigger(self):
        """装备者治疗记入池 → 我方攻击命中触发 池×#3 附加伤害（true 全中性口径）→ 池清零."""
        ally = member("a", path="harmony", actions=(BASIC_ZERO_E,))
        eng = lc_engine("23013", extra=(ally,))
        w = eng.state.actors["w"]
        assert w.resources.get("lc_23013_heal_pool") == 0.0, "记录池初始化（custom_resources 通道）"
        heal_and_emit(eng, 200.0, target="a")
        assert w.resources["lc_23013_heal_pool"] == pytest.approx(200.0 * 1.12), (
            "记录=实际治疗量（S1 治疗量 +12% 并入）")
        hp0 = hp(eng, "e1")
        hit(eng, "a")
        assert hp0 - hp(eng, "e1") == pytest.approx(200.0 * 1.12 * 0.36), (
            "S1 附加伤害 = 记录池×36%（true 全乘区中性）")
        assert w.resources["lc_23013_heal_pool"] == 0.0, "结算后记录池清零"

    def test_per_turn_limit_and_reset(self):
        """每回合最多结算 1 次（trigger_limit 装备侧）；回合开始重置."""
        ally = member("a", path="harmony", actions=(BASIC_ZERO_E,))
        eng = lc_engine("23013", extra=(ally,))
        w = eng.state.actors["w"]
        heal_and_emit(eng, 600.0, target="a")
        hp0 = hp(eng, "e1")
        hit(eng, "a")
        first = hp0 - hp(eng, "e1")
        assert first == pytest.approx(600.0 * 1.12 * 0.36)
        hp0 = hp(eng, "e1")
        hit(eng, "a")
        assert hp0 - hp(eng, "e1") == 0.0, "同回合第二次命中不再结算（per_turn: 1）"
        emit(eng, "on_turn_start", actor="a")
        heal_and_emit(eng, 100.0, target="a")   # 池在首结后已清零——补记 100×1.12
        hp0 = hp(eng, "e1")
        hit(eng, "a")
        assert hp0 - hp(eng, "e1") == pytest.approx(100.0 * 1.12 * 0.36), "回合开始重置后再结算"

    def test_enemy_and_wearer_heal_only_gates(self):
        """反例三闸：敌方攻击不触发；非装备者治疗不记录；命途不符全段不生效."""
        ally = member("a", path="harmony", actions=(BASIC_ZERO_E,))
        eng = lc_engine("23013", extra=(ally,))
        w = eng.state.actors["w"]
        heal_and_emit(eng, 200.0, target="a")
        hp0 = hp(eng, "e1")
        hit(eng, "e1", target="a", source_type="monster")   # 敌方攻击命中我方
        assert hp(eng, "e1") == hp0, "敌方攻击不触发结算"
        # 非装备者治疗：source=a → 不记录
        eng2 = lc_engine("23013", extra=(ally,))
        heal_and_emit(eng2, 300.0, source="a", target="w")
        assert eng2.state.actors["w"].resources["lc_23013_heal_pool"] == 0.0
        # 命途不符：治疗不记录、攻击不触发
        eng3 = lc_engine("23013", path="destruction", extra=(ally,))
        heal_and_emit(eng3, 300.0, target="w")
        assert eng3.state.actors["w"].resources.get("lc_23013_heal_pool", 0.0) == 0.0
        hp0 = hp(eng3, "e1")
        hit(eng3, "a")
        assert hp(eng3, "e1") == hp0

    def test_s5_ratio(self):
        """叠影差分：S5 #3=0.6 → 附加伤害 = 池×60%（S5 治疗量 +20% 并入记录）."""
        ally = member("a", path="harmony", actions=(BASIC_ZERO_E,))
        eng = lc_engine("23013", sup=5, extra=(ally,))
        heal_and_emit(eng, 200.0, target="a")
        hp0 = hp(eng, "e1")
        hit(eng, "a")
        assert hp0 - hp(eng, "e1") == pytest.approx(200.0 * 1.2 * 0.6)


# ---------------------------------------------------------------------------
# 23032 唯有香如故：击破特攻 +60-100% + 终结技攻击命中挂【忘忧】（易伤 10-18%，
#   装备者当前击破特攻 ≥150% 追加 8-16%——施加时快照分流）
# ---------------------------------------------------------------------------

class TestLC23032:
    def test_break_effect_and_woefree_s1(self):
        eng = lc_engine("23032", actions=(BASIC_ZERO_E, ULT_ZERO_E))
        assert stats(eng)["break_effect"] == pytest.approx(0.6)
        cast(eng, "w", "t_basic")
        assert "LC_23032_WOEFREE" not in eng.state.actors["e1"].modifiers, "普攻不挂忘忧"
        fire_ult(eng, "w")
        mod = eng.state.actors["e1"].modifiers["LC_23032_WOEFREE"]
        assert mod.stat_effects["vulnerability"] == pytest.approx(0.1), \
            "击破 0.6 < 1.5 无追加易伤"
        assert mod.duration == 2
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(1529.2 * Z * 1.1)

    def test_woefree_extra_vuln_s1(self):
        eng = lc_engine("23032", actions=(BASIC_ZERO_E, ULT_ZERO_E),
                        base={"break_effect": 1.0})
        assert stats(eng)["break_effect"] == pytest.approx(1.6)
        fire_ult(eng, "w")
        mod = eng.state.actors["e1"].modifiers["LC_23032_WOEFREE"]
        assert mod.stat_effects["vulnerability"] == pytest.approx(0.1 + 0.08)
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(1529.2 * Z * 1.18)

    def test_woefree_s5(self):
        eng = lc_engine("23032", sup=5, actions=(ULT_ZERO_E,))
        assert stats(eng)["break_effect"] == pytest.approx(1.0)
        fire_ult(eng, "w")
        assert eng.state.actors["e1"].modifiers[
            "LC_23032_WOEFREE"].stat_effects["vulnerability"] == pytest.approx(0.18)

    def test_ally_ult_no_woefree(self):
        eng = lc_engine("23032", actions=(BASIC_ZERO_E,),
                        extra=(member("a2", path="", actions=(ULT_ZERO_E,)),))
        fire_ult(eng, "a2")
        assert "LC_23032_WOEFREE" not in eng.state.actors["e1"].modifiers, \
            "队友终结技不触发装备者的忘忧"

    def test_path_mismatch(self):
        eng = lc_engine("23032", path="destruction", actions=(ULT_ZERO_E,))
        assert stats(eng)["break_effect"] == pytest.approx(0.0)
        fire_ult(eng, "w")
        assert "LC_23032_WOEFREE" not in eng.state.actors["e1"].modifiers


# ---------------------------------------------------------------------------
# 21021 等价交换：回合开始随机充能（能量百分比 <50% 的我方其他目标）
# ---------------------------------------------------------------------------
class TestLC21021:
    def test_turn_start_energy_to_low_ally(self):
        """S1：装备者回合开始 → 能量 0/100（<50%）的队友 +8；expected 模式确定化取首."""
        ally = member("a", lc=None, actions=[BASIC_ZERO_E])
        eng = lc_engine("21021", extra=(ally,))
        emit(eng, "on_turn_start", actor="w")
        assert energy(eng, "a") == pytest.approx(8.0)
        assert energy(eng, "w") == pytest.approx(0.0), "装备者自身不在候选（我方其他目标）"

    def test_above_threshold_no_gain(self):
        """队友能量 60%（≥#1=50%）→ 不充."""
        ally = member("a", lc=None, actions=[BASIC_ZERO_E])
        eng = lc_engine("21021", extra=(ally,))
        eng.state.actors["a"].current_energy = 60.0
        emit(eng, "on_turn_start", actor="w")
        assert energy(eng, "a") == pytest.approx(60.0)

    def test_s5_energy_diff(self):
        ally = member("a", lc=None, actions=[BASIC_ZERO_E])
        eng = lc_engine("21021", sup=5, extra=(ally,))
        emit(eng, "on_turn_start", actor="w")
        assert energy(eng, "a") == pytest.approx(16.0)

    def test_path_mismatch_no_effect(self):
        ally = member("a", lc=None, actions=[BASIC_ZERO_E])
        eng = lc_engine("21021", path="destruction", extra=(ally,))
        emit(eng, "on_turn_start", actor="w")
        assert energy(eng, "a") == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 22001 嘿，我在这儿：生命常驻 + 战技后治疗量
# ---------------------------------------------------------------------------
class TestLC22001:
    def test_heal_bonus_after_skill(self):
        """S1：施放战技 → 治疗量 +16% 两回合（#3 恒 2）；未放战技无."""
        eng = lc_engine("22001", actions=(BASIC, SKILL_ZERO_E))
        assert heal100(eng) == pytest.approx(100.0)
        cast(eng, "w", "t_skill")
        assert stats(eng)["heal_bonus"] == pytest.approx(0.16)
        assert heal100(eng) == pytest.approx(116.0)
        assert eng.state.actors["w"].modifiers["LC_22001_HEAL_BONUS"].duration == 2

    def test_path_mismatch_no_effect(self):
        eng = lc_engine("22001", path="destruction", actions=(BASIC, SKILL_ZERO_E))
        assert stats(eng)["hp"] == pytest.approx(3000 + 952.56)
        cast(eng, "w", "t_skill")
        assert stats(eng)["heal_bonus"] == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 23017 惊魂夜：能量恢复效率 + 终结技联动治疗 + 治疗加攻
# ---------------------------------------------------------------------------
class TestLC23017:
    def test_ally_ult_heals_lowest_and_grants_atk(self):
        """S1：队友终结技 → 装备者为生命百分比最低者（装备者 1000/4164.24）回复
        10% 生命上限 = 416.424；受疗目标（装备者）攻击叠 1 层 +2.4%."""
        ally = member("a", lc=None, actions=[BASIC_ZERO_E, ULT_ZERO_E])
        eng = lc_engine("23017", extra=(ally,))
        w = eng.state.actors["w"]
        w.current_hp = 1000.0
        fire_ult(eng, "a", "t_ult")
        assert hp(eng, "w") == pytest.approx(1000.0 + 4164.24 * 0.1)
        mod = w.modifiers["LC_23017_ATK"]
        assert mod.stacks == 1
        assert stats(eng)["atk"] == pytest.approx((1000 + 476.28) * (1 + 0.024))

    def test_heal_targets_actual_lowest(self):
        """队友残血时治疗落队友（order_by 生命百分比——非固定装备者）；受疗队友
        攻击叠层按装备者叠影参数生效（stat_exprs 以装备者为语境：队友 1 层
        atk=1000×(1+0.024)）."""
        ally = member("a", lc=None, actions=[BASIC_ZERO_E, ULT_ZERO_E])
        eng = lc_engine("23017", extra=(ally,))
        a = eng.state.actors["a"]
        a.current_hp = 500.0
        fire_ult(eng, "a", "t_ult")
        assert hp(eng, "a") == pytest.approx(500.0 + 3000.0 * 0.1)
        assert a.modifiers["LC_23017_ATK"].stacks == 1, "受疗目标=叠层目标"
        assert stats(eng, "a")["atk"] == pytest.approx(1000 * (1 + 0.024)), (
            "队友 1 层：atk_pct=1×param_3（按装备者参数计算，非携带者 stat_exprs）")
        fire_ult(eng, "a", "t_ult")
        assert a.modifiers["LC_23017_ATK"].stacks == 2
        assert stats(eng, "a")["atk"] == pytest.approx(1000 * (1 + 2 * 0.024)), (
            "队友 2 层：stack_mode replace 重挂按新层数值计算")

    def test_s5_values(self):
        ally = member("a", lc=None, actions=[BASIC_ZERO_E, ULT_ZERO_E])
        eng = lc_engine("23017", sup=5, extra=(ally,))
        assert stats(eng)["energy_regen"] == pytest.approx(1.2)
        w = eng.state.actors["w"]
        w.current_hp = 1000.0
        fire_ult(eng, "a", "t_ult")
        assert hp(eng, "w") == pytest.approx(1000.0 + 4164.24 * 0.14)
        assert stats(eng)["atk"] == pytest.approx((1000 + 476.28) * (1 + 0.04))

    def test_path_mismatch_no_effect(self):
        ally = member("a", lc=None, actions=[BASIC_ZERO_E, ULT_ZERO_E])
        eng = lc_engine("23017", path="destruction", extra=(ally,))
        w = eng.state.actors["w"]
        w.current_hp = 1000.0
        fire_ult(eng, "a", "t_ult")
        assert hp(eng, "w") == pytest.approx(1000.0)
        assert stats(eng)["energy_regen"] == pytest.approx(1.0)
