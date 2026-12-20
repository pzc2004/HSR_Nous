"""智识（Erudition）光锥族 e2e：白值三围 + 机制行为手算对轴 + 叠影差分。

本族逐件覆盖白值并入面板、机制数值与期望伤害手算对轴、S1/S5 绑定参数与行为差分；
口径见 `tests/_kit.py`。官方叠影文本均无「装备者命途为智识」条件句，故不设命途门控分例
（模板 path: Mage 仅为声明字段）。
"""
from __future__ import annotations

import math

import pytest

from tests._kit import (POLICY_SKILL_FIRST, action, aim, cast, dummy, emit, energy,
                        expected_damage, fire_ult, hp, make_engine, remaining, stage,
                        stats, team, wearer)

# ---------------------------------------------------------------------------
# 本族封装：智识装备员、假人组、23061 队形、助战施放
# ---------------------------------------------------------------------------

#: 本族行动（套件标准行动 + 不回能/战技点/削韧覆盖）
BASIC = action("basic", energy_gain=0, skill_point_cost=-1)
SKILL = action("skill", energy_gain=0, skill_point_cost=1)
ULT = action("ultimate", energy_gain=0)
FUA = action("follow_up", toughness_dmg=0, energy_gain=0)
ASSIST = action("assist", energy_gain=0)


def build(lc_id, *, superimposition=1, actions=(BASIC,), max_energy=100):
    """本族装备员（智识命途，单成员队）。"""
    return team(wearer(lc_id, sup=superimposition, path="erudition", actions=actions,
                       stats={"max_energy": max_energy}, name="装备员"))


def sandbags(count=1, hp=1e9, max_toughness=100):
    """count 个全弱点假人（可调血量/韧性）。"""
    return stage(*(dummy(i, hp=hp, max_toughness=max_toughness)
                   for i in range(1, count + 1)))


def team_engine(*aids, sp=20):
    """23061 队形：装备员 + 指定队友（全员智识战技行动），SP 上限与当前值设为 sp。"""
    members = [wearer("23061", sup=1, path="erudition", actions=(SKILL,), name="装备员")]
    members += [wearer(None, actor_id=aid, path="erudition", actions=(SKILL,),
                       name=f"队友{aid}") for aid in aids]
    eng = make_engine(team(*members, policy=POLICY_SKILL_FIRST), initial_sp=3)
    eng.state.sp_max_override = sp
    eng.state.skill_points = sp
    return eng


def fire_assist(eng, owner="w", aid="t_assist", target="e1"):
    """手动施放助战（eng.fire_assist 同漏斗）；返回目标掉血。"""
    st = eng.state.actors[owner]
    a = next(x for x in eng.actions_by_actor[owner] if x.action_id == aid)
    tgt = aim(eng, target)
    hp0 = tgt.current_hp
    assert eng.fire_assist(st, a) is True
    return hp0 - tgt.current_hp

#: 叠影差分对轴（首绑定参数 S1/S5 官方 params 行值；21045/21060/23010/23018/23033/23037/23061
#: 生成器语义命名 crit_rate/crit_dmg/break_effect 与 $self 面板键同名死参——fixture 已更名 param_1）
PARAM_S1_S5 = {
    "20006": ("param_1", 0.28, 0.56), "20013": ("param_1", 8.0, 12.0),
    "20020": ("param_1", 0.24, 0.48), "21006": ("param_1", 0.24, 0.48),
    "21013": ("param_1", 0.32, 0.64), "21020": ("atk_pct", 0.16, 0.32),
    "21027": ("param_1", 0.12, 0.24), "21034": ("param_1", 0.002, 0.004),
    "21040": ("atk_pct", 0.16, 0.24), "21045": ("param_1", 0.28, 0.56),
    "21060": ("param_1", 0.12, 0.2), "23000": ("param_1", 0.3, 0.5),
    "23010": ("param_1", 0.36, 0.6), "23018": ("param_1", 0.36, 0.6),
    "23033": ("param_1", 0.6, 1.0), "23037": ("param_1", 0.12, 0.2),
    "23028": ("param_1", 0.16, 0.28), "23041": ("param_2", 0.12, 0.24),
    "22004": ("atk_pct", 0.08, 0.16), "23060": ("param_7", 0.32, 0.48),
    "23061": ("param_1", 0.18, 0.3), "24004": ("atk_pct", 0.08, 0.12),
}


class TestWhiteStatsAndSuperimposition:
    @pytest.mark.parametrize("lc_id", sorted(PARAM_S1_S5))
    def test_superimposition_binding(self, lc_id):
        """叠影查表取档：S1/S5 绑定参数 = 官方 params 第 1/5 行."""
        name, v1, v5 = PARAM_S1_S5[lc_id]
        eng1 = make_engine(build(lc_id, superimposition=1))
        eng5 = make_engine(build(lc_id, superimposition=5))
        assert math.isclose(eng1._binding_params["w"][name], v1), f"{lc_id} S1"
        assert math.isclose(eng5._binding_params["w"][name], v5), f"{lc_id} S5"


# ---------------------------------------------------------------------------
# 20006 智库：终结技伤害 +28%（S1）
# ---------------------------------------------------------------------------

class TestLC20006:
    def test_ult_dmg_boost_panel_and_damage(self):
        eng = make_engine(build("20006", actions=(ULT,)))
        assert stats(eng)["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.28)
        before = hp(eng, "e1")
        fire_ult(eng, "w")
        atk = 1000 + 370.44
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.28))

    def test_basic_unaffected(self):
        eng = make_engine(build("20006", actions=(BASIC,)))
        atk = 1000 + 370.44
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.0)), "普攻不吃终结技桶"

    def test_s5_boost(self):
        eng = make_engine(build("20006", superimposition=5, actions=(ULT,)))
        assert stats(eng)["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.56)


# ---------------------------------------------------------------------------
# 20013 灵钥：施放战技后额外回 8 能（S1），单回合内不可重复触发
# ---------------------------------------------------------------------------

class TestLC20013:
    def test_skill_energy_once_per_turn(self):
        eng = make_engine(build("20013", actions=(SKILL,)))
        cast(eng, "w", "t_skill")
        assert energy(eng) == pytest.approx(8.0), "战技后额外 +8 能（行动本身 energy_gain 0 隔离）"
        cast(eng, "w", "t_skill")
        assert energy(eng) == pytest.approx(8.0), "限流锁：单回合内不再触发"
        emit(eng, "on_turn_end", actor="w")
        cast(eng, "w", "t_skill")
        assert energy(eng) == pytest.approx(16.0), "装备者回合结束摘锁 → 下回合可再触发"

    def test_other_actor_turn_end_keeps_lock(self):
        eng = make_engine(build("20013", actions=(SKILL,)))
        cast(eng, "w", "t_skill")
        emit(eng, "on_turn_end", actor="e1")
        cast(eng, "w", "t_skill")
        assert energy(eng) == pytest.approx(8.0), "非装备者回合结束不摘锁（$event.actor 过滤）"

    def test_s5_energy(self):
        eng = make_engine(build("20013", superimposition=5, actions=(SKILL,)))
        cast(eng, "w", "t_skill")
        assert energy(eng) == pytest.approx(12.0)


# ---------------------------------------------------------------------------
# 20020 睿见：施放终结技时攻击力 +24%（S1）持续 2 回合
# ---------------------------------------------------------------------------

class TestLC20020:
    def test_atk_boost_after_ult(self):
        eng = make_engine(build("20020", actions=(ULT,)))
        atk0 = 1000 + 370.44
        assert stats(eng)["atk"] == pytest.approx(atk0)
        fire_ult(eng, "w")
        assert stats(eng)["atk"] == pytest.approx(atk0 * 1.24)
        assert eng.state.actors["w"].modifiers["LC_20020_SAGACITY_ATK"].duration == 2

    def test_s5_atk_boost(self):
        eng = make_engine(build("20020", superimposition=5, actions=(ULT,)))
        fire_ult(eng, "w")
        assert stats(eng)["atk"] == pytest.approx((1000 + 370.44) * 1.48)


# ---------------------------------------------------------------------------
# 21006 「我」的诞生：追加攻击伤害 +24%（S1）；低血额外段待实测（头注）
# ---------------------------------------------------------------------------

class TestLC21006:
    def test_follow_up_boost_and_damage(self):
        eng = make_engine(build("21006", actions=(FUA,)))
        assert stats(eng)["dmg_bonus"]["follow_up_dmg_boost"] == pytest.approx(0.24)
        atk = 1000 + 476.28
        before = hp(eng, "e1")
        cast(eng, "w", "t_fua")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.24))

    def test_basic_unaffected(self):
        eng = make_engine(build("21006", actions=(BASIC,)))
        atk = 1000 + 476.28
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.0)), "普攻不吃追加桶"

    def test_s5_boost(self):
        eng = make_engine(build("21006", superimposition=5, actions=(FUA,)))
        assert stats(eng)["dmg_bonus"]["follow_up_dmg_boost"] == pytest.approx(0.48)

    def test_low_hp_extra_boost(self):
        """低血段：目标 HP% 0.4 ≤ #2=0.5 → 追加额外 +#3=0.24
        （S1 合计 0.48——scoped 命中域计入，面板恒 0.24）."""
        eng = make_engine(build("21006", actions=(FUA,)))
        eng.state.actors["e1"].current_hp *= 0.4
        atk = 1000 + 476.28
        before = hp(eng, "e1")
        cast(eng, "w", "t_fua")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.48))
        assert stats(eng)["dmg_bonus"]["follow_up_dmg_boost"] == pytest.approx(0.24), \
            "scoped 额外段不进面板"

    def test_hp_above_half_no_extra(self):
        """目标 HP% 0.6 > 0.5 → 额外段不生效（命中域两侧，只基础 0.24）."""
        eng = make_engine(build("21006", actions=(FUA,)))
        eng.state.actors["e1"].current_hp *= 0.6
        atk = 1000 + 476.28
        before = hp(eng, "e1")
        cast(eng, "w", "t_fua")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.24))

    def test_low_hp_basic_no_extra(self):
        """普攻非追加 → 低血目标也不吃额外段（追加类型限定）."""
        eng = make_engine(build("21006", actions=(BASIC,)))
        eng.state.actors["e1"].current_hp *= 0.4
        atk = 1000 + 476.28
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.0))


# ---------------------------------------------------------------------------
# 21013 别让世界静下来：进战回 20 能 + 终结技伤害 +32%（S1）
# ---------------------------------------------------------------------------

class TestLC21013:
    def test_battle_start_energy_and_boost(self):
        eng = make_engine(build("21013", actions=(ULT,)))
        assert energy(eng) == pytest.approx(20.0), "进战立即恢复 20 能（initial_energy_ratio 0）"
        assert stats(eng)["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.32)
        atk = 1000 + 476.28
        before = hp(eng, "e1")
        fire_ult(eng, "w")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.32))

    def test_s5(self):
        eng = make_engine(build("21013", superimposition=5, actions=(ULT,)))
        assert energy(eng) == pytest.approx(32.0)
        assert stats(eng)["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.64)


# ---------------------------------------------------------------------------
# 21020 天才们的休憩：攻击 +16%（S1）常驻；消灭敌方后暴伤 +24% 持续 3 回合
# ---------------------------------------------------------------------------

class TestLC21020:
    def test_permanent_atk(self):
        eng = make_engine(build("21020"))
        assert stats(eng)["atk"] == pytest.approx((1000 + 476.28) * 1.16)

    def test_crit_dmg_on_kill(self):
        eng = make_engine(build("21020"), sandbags(hp=500))   # 一击必杀（普攻期望 ≈771 > 500）
        assert stats(eng)["crit_dmg"] == pytest.approx(0.5)
        cast(eng, "w", "t_basic")
        assert not eng.state.actors["e1"].alive, "击杀前提"
        assert stats(eng)["crit_dmg"] == pytest.approx(0.5 + 0.24)
        m = eng.state.actors["w"].modifiers["LC_21020_CRIT_DMG"]
        assert m.duration == 3 and m.dispellable is False

    def test_s5(self):
        eng = make_engine(build("21020", superimposition=5))
        assert stats(eng)["atk"] == pytest.approx((1000 + 476.28) * 1.32)


# ---------------------------------------------------------------------------
# 21027 早餐的仪式感：增伤 +12%（S1）常驻；每消灭 1 敌攻击 +4%（最多 3 层）
# ---------------------------------------------------------------------------

class TestLC21027:
    def test_permanent_all_dmg(self):
        eng = make_engine(build("21027"))
        assert stats(eng)["dmg_bonus"]["all"] == pytest.approx(0.12)

    def test_kill_stacks_to_cap(self):
        eng = make_engine(build("21027"), sandbags(hp=400, count=4))   # 普攻期望 ≈745 > 400，逐个点杀
        atk0 = 1000 + 476.28
        for i, want in enumerate((0.04, 0.08, 0.12, 0.12), start=1):
            cast(eng, "w", "t_basic", f"e{i}")
            assert stats(eng)["atk"] == pytest.approx(atk0 * (1 + want)), (
                f"第 {i} 杀后攻击 +{want:.0%}（cap 3 层）")
        m = eng.state.actors["w"].modifiers["LC_21027_BF_ATK_STACK"]
        assert m.stacks == 3, "max_stack 3 钳住第 4 杀"

    def test_s5(self):
        eng = make_engine(build("21027", superimposition=5))
        assert stats(eng)["dmg_bonus"]["all"] == pytest.approx(0.24)


# ---------------------------------------------------------------------------
# 21034 今日亦是和平的一日：按能量上限增伤 每点 0.2%（S1）最多计入 160
# ---------------------------------------------------------------------------

class TestLC21034:
    def test_all_dmg_by_energy_cap(self):
        eng = make_engine(build("21034"))   # max_energy 100 → 100×0.002 = 0.20
        assert stats(eng)["dmg_bonus"]["all"] == pytest.approx(0.2)
        atk = 1000 + 529.2
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.2))

    def test_energy_cap_clamp(self):
        eng = make_engine(build("21034", max_energy=200))   # min(200,160)=160 → 160×0.002 = 0.32
        assert stats(eng)["dmg_bonus"]["all"] == pytest.approx(0.32)

    def test_s5(self):
        eng = make_engine(build("21034", superimposition=5))
        assert stats(eng)["dmg_bonus"]["all"] == pytest.approx(0.4)


# ---------------------------------------------------------------------------
# 21040 银河沦陷日：攻击 +16%（S1）常驻；弱点计数暴伤段待实测（头注）
# ---------------------------------------------------------------------------

class TestLC21040:
    def test_permanent_atk(self):
        eng = make_engine(build("21040"))
        assert stats(eng)["atk"] == pytest.approx((1000 + 476.28) * 1.16)

    def test_s5(self):
        eng = make_engine(build("21040", superimposition=5))
        assert stats(eng)["atk"] == pytest.approx((1000 + 476.28) * 1.24)

    def test_crit_dmg_segment_pending(self):
        """暴伤段待实现：has_weakness 已接线，但攻击级目标集按谓词计数
        （count_where 集合迭代原语）未实现；AoE 命中 2 个均含火弱点目标
        仍**不**挂暴伤件（不硬凑）."""
        aoe = {"action_id": "t_aoe", "name": "群攻", "action_type": "skill",
               "target_type": "aoe", "damage_type": "fire",
               "scaling": [{"atk": 1.0}], "toughness_dmg": 20}
        eng = make_engine(build("21040", actions=(aoe,)), sandbags(count=2))
        cast(eng, "w", "t_aoe")                      # 命中 2 个均含火弱点目标（全弱点假人）
        assert set(eng.state.actors["w"].modifiers) == {"LC_21040_ATK_BOOST"}, (
            "暴伤段未实现——除常驻攻击件外无任何机制件")
        assert stats(eng)["crit_dmg"] == pytest.approx(0.5), "无暴伤段增益"


# ---------------------------------------------------------------------------
# 21045 谐乐静默之后：击破特攻 +28%（S1）常驻；终结技后速度 +8% 持续 2 回合
# ---------------------------------------------------------------------------

class TestLC21045:
    def test_permanent_break_effect(self):
        eng = make_engine(build("21045"))
        assert stats(eng)["break_effect"] == pytest.approx(0.28)

    def test_spd_after_ult(self):
        eng = make_engine(build("21045", actions=(ULT,)))
        assert stats(eng)["spd"] == pytest.approx(100.0)
        fire_ult(eng, "w")
        assert stats(eng)["spd"] == pytest.approx(108.0)
        assert eng.state.actors["w"].modifiers["LC_21045_SPD_UP_AFTER_ULT"].duration == 2

    def test_s5(self):
        eng = make_engine(build("21045", superimposition=5, actions=(ULT,)))
        assert stats(eng)["break_effect"] == pytest.approx(0.56)
        fire_ult(eng, "w")
        assert stats(eng)["spd"] == pytest.approx(116.0)


# ---------------------------------------------------------------------------
# 21060 氤氲麦香的梦：暴击率 +12%（S1）；终结技/追加攻击伤害 +24%
# ---------------------------------------------------------------------------

class TestLC21060:
    def test_panel_and_fua_damage(self):
        eng = make_engine(build("21060", actions=(FUA,)))
        eff = stats(eng)
        assert eff["crit_rate"] == pytest.approx(0.17)
        assert eff["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.24)
        assert eff["dmg_bonus"]["follow_up_dmg_boost"] == pytest.approx(0.24)
        atk = 1000 + 529.2
        before = hp(eng, "e1")
        cast(eng, "w", "t_fua")
        assert before - hp(eng, "e1") == pytest.approx(
            expected_damage(atk, 0.24, crit_rate=0.17))

    def test_s5(self):
        eng = make_engine(build("21060", superimposition=5, actions=(ULT,)))
        eff = stats(eng)
        assert eff["crit_rate"] == pytest.approx(0.25)
        assert eff["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.4)


# ---------------------------------------------------------------------------
# 23000 银河铁道之夜：每敌攻击 +9%（S1，最多 5 层）；击破后增伤 +30% 持续 1 回合
# ---------------------------------------------------------------------------

class TestLC23000:
    def test_atk_per_enemy_live(self):
        """stat_exprs 活读敌数：2 敌 → +18%，杀 1 敌后立即回落 +9%（烘焙快照做不到）."""
        eng = make_engine(build("23000"), sandbags(count=2, hp=400))
        atk0 = 1000 + 582.12
        assert stats(eng)["atk"] == pytest.approx(atk0 * (1 + 0.09 * 2))
        cast(eng, "w", "t_basic", "e1")   # 点杀 e1（期望 ≈767 > 400）
        assert stats(eng)["atk"] == pytest.approx(atk0 * (1 + 0.09 * 1))

    def test_all_dmg_on_break(self):
        eng = make_engine(build("23000"), sandbags(max_toughness=10))   # 普攻削韧 10 → 一击即破
        cast(eng, "w", "t_basic")
        assert eng.state.actors["e1"].broken, "击破前提"
        assert stats(eng)["dmg_bonus"]["all"] == pytest.approx(0.3)
        m = eng.state.actors["w"].modifiers["LC_23000_DMG_ON_BREAK"]
        assert m.duration == 1
        atk = (1000 + 582.12) * 1.09   # 1 敌 → +9%
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(
            expected_damage(atk, 0.3, broken=True)), "击破后增伤 30% + 已击破无 0.9 虚弱"

    def test_s5(self):
        eng = make_engine(build("23000", superimposition=5))
        assert stats(eng)["atk"] == pytest.approx((1000 + 582.12) * 1.15)


# ---------------------------------------------------------------------------
# 23010 拂晓之前：暴伤 +36%（S1）/ 战技终结技 +18% 常驻；【梦身】消耗式追加 +48%
# ---------------------------------------------------------------------------

class TestLC23010:
    def test_permanent_panel(self):
        eng = make_engine(build("23010", actions=(SKILL,)))
        eff = stats(eng)
        assert eff["crit_dmg"] == pytest.approx(0.86)
        assert eff["dmg_bonus"]["skill_dmg_boost"] == pytest.approx(0.18)
        assert eff["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.18)
        assert eff["dmg_bonus"].get("follow_up_dmg_boost", 0.0) == pytest.approx(0.0), (
            "无梦身 → enable_if 关 → 追加桶 0")

    def test_somnus_cycle(self):
        """战技得梦身 → 追加当次吃 +48%（结算时梦身仍在挂）→ 结算后消耗 → 下次追加不加."""
        eng = make_engine(build("23010", actions=(SKILL, FUA)))
        atk = 1000 + 582.12
        cast(eng, "w", "t_skill")
        assert "LC_23010_SOMNUS" in eng.state.actors["w"].modifiers
        assert stats(eng)["dmg_bonus"]["follow_up_dmg_boost"] == pytest.approx(0.48)
        before = hp(eng, "e1")
        cast(eng, "w", "t_fua")
        assert before - hp(eng, "e1") == pytest.approx(
            expected_damage(atk, 0.48, crit_dmg=0.86)), "触发当次追加吃梦身增伤"
        assert "LC_23010_SOMNUS" not in eng.state.actors["w"].modifiers, "追加后消耗梦身"
        before = hp(eng, "e1")
        cast(eng, "w", "t_fua")
        assert before - hp(eng, "e1") == pytest.approx(
            expected_damage(atk, 0.0, crit_dmg=0.86)), "无梦身追加不加成"

    def test_ult_grants_somnus(self):
        eng = make_engine(build("23010", actions=(ULT,)))
        fire_ult(eng, "w")
        assert "LC_23010_SOMNUS" in eng.state.actors["w"].modifiers, (
            "on_action 终结技同发——施放终结技亦得梦身")

    def test_s5(self):
        eng = make_engine(build("23010", superimposition=5))
        eff = stats(eng)
        assert eff["crit_dmg"] == pytest.approx(1.1)
        assert eff["dmg_bonus"]["skill_dmg_boost"] == pytest.approx(0.3)


# ---------------------------------------------------------------------------
# 23018 片刻，留在眼底：暴伤 +36%（S1）；终结技伤害按能量上限 每点 0.36% 最多 180
# ---------------------------------------------------------------------------

class TestLC23018:
    def test_panel_and_ult_damage(self):
        eng = make_engine(build("23018", actions=(ULT,)))   # max_energy 100 → 100×0.0036 = 0.36
        eff = stats(eng)
        assert eff["crit_dmg"] == pytest.approx(0.86)
        assert eff["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.36)
        atk = 1000 + 582.12
        before = hp(eng, "e1")
        fire_ult(eng, "w")
        assert before - hp(eng, "e1") == pytest.approx(
            expected_damage(atk, 0.36, crit_dmg=0.86))

    def test_energy_cap_clamp(self):
        eng = make_engine(build("23018", actions=(ULT,), max_energy=200))   # min(200,180)=180 → 0.648
        assert stats(eng)["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.648)

    def test_s5(self):
        eng = make_engine(build("23018", superimposition=5, actions=(ULT,)))
        assert stats(eng)["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.6)


# ---------------------------------------------------------------------------
# 23033 忍法帖•缭乱破魔：击破 +60%（S1）；进战回 30 能；【雷遁】2 普攻后提前 50%
# ---------------------------------------------------------------------------

class TestLC23033:
    def test_battle_start(self):
        eng = make_engine(build("23033"))
        assert stats(eng)["break_effect"] == pytest.approx(0.6)
        assert energy(eng) == pytest.approx(30.0)

    def test_raiton_two_basics_advance(self):
        eng = make_engine(build("23033", actions=(BASIC, ULT)))
        fire_ult(eng, "w")
        m = eng.state.actors["w"].modifiers["LC_23033_RAITON"]
        assert m.stacks == 2, "开大得雷遁 2 层计数（施放 2 次普攻）"
        assert remaining(eng) == pytest.approx(10000.0)
        cast(eng, "w", "t_basic")
        m = eng.state.actors["w"].modifiers["LC_23033_RAITON"]
        assert m.stacks == 1 and remaining(eng) == pytest.approx(10000.0), (
            "第 1 次普攻只减层不拉条")
        cast(eng, "w", "t_basic")
        assert "LC_23033_RAITON" not in eng.state.actors["w"].modifiers, "第 2 次普攻后移除雷遁"
        assert remaining(eng) == pytest.approx(5000.0), "行动提前 50% = 剩余距离 -5000"

    def test_raiton_reset_on_second_ult(self):
        eng = make_engine(build("23033", actions=(BASIC, ULT)))
        fire_ult(eng, "w")
        cast(eng, "w", "t_basic")          # 2 → 1
        fire_ult(eng, "w")                      # 重置 → 2
        assert eng.state.actors["w"].modifiers["LC_23033_RAITON"].stacks == 2

    def test_s5(self):
        eng = make_engine(build("23033", superimposition=5, actions=(BASIC, ULT)))
        assert stats(eng)["break_effect"] == pytest.approx(1.0)
        assert energy(eng) == pytest.approx(40.0)
        fire_ult(eng, "w")
        cast(eng, "w", "t_basic")
        cast(eng, "w", "t_basic")
        assert remaining(eng) == pytest.approx(3000.0), "S5 提前 70% = -7000"


# ---------------------------------------------------------------------------
# 23037 向着不可追问处：暴击率 +12%（S1）；开大后战技/终结技 +60% 3 回合；
# 终结技耗能 ≥140 回 1 战技点（模型 = 能量上限 ≥140）
# ---------------------------------------------------------------------------

class TestLC23037:
    def test_permanent_crit(self):
        eng = make_engine(build("23037"))
        assert stats(eng)["crit_rate"] == pytest.approx(0.17)

    def test_dmg_buff_after_ult(self):
        eng = make_engine(build("23037", actions=(SKILL, ULT)))
        fire_ult(eng, "w")
        eff = stats(eng)
        assert eff["dmg_bonus"]["skill_dmg_boost"] == pytest.approx(0.6)
        assert eff["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.6)
        assert eng.state.actors["w"].modifiers["LC_23037_SKILL_ULT_DMGBUFF"].duration == 3
        atk = 1000 + 635.04
        before = hp(eng, "e1")
        cast(eng, "w", "t_skill")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.6, crit_rate=0.17)), (
            "开大后战技吃 +60%")
        assert eng.state.skill_points == pytest.approx(2.0), (
            "能量上限 100 < 140 → 不回战技点（3 - 战技耗 1 = 2）")

    def test_sp_refund_at_140_cap(self):
        eng = make_engine(build("23037", actions=({**ULT, "energy_cost": 140},), max_energy=140))
        fire_ult(eng, "w")
        assert eng.state.skill_points == pytest.approx(4.0), "能量上限 140 ≥ 140 → 回 1 点"

    def test_s5(self):
        eng = make_engine(build("23037", superimposition=5, actions=(ULT,)))
        assert stats(eng)["crit_rate"] == pytest.approx(0.25)
        fire_ult(eng, "w")
        assert stats(eng)["dmg_bonus"]["skill_dmg_boost"] == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# 23041 生命当付之一炬：装备者回合开始回 10 能；受装备者攻击的敌方降防 12%（S1）2 回合
# ---------------------------------------------------------------------------

class TestLC23041:
    def test_turn_start_energy_owner_only(self):
        eng = make_engine(build("23041"))
        emit(eng, "on_turn_start", actor="e1")
        assert energy(eng) == pytest.approx(0.0), "非装备者回合开始不回能（$event.actor 过滤）"
        emit(eng, "on_turn_start", actor="w")
        assert energy(eng) == pytest.approx(10.0)

    def test_def_down_on_hit(self):
        eng = make_engine(build("23041"))
        atk = 1000 + 582.12
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.0)), (
            "首击不自带降防（after_being_hit 后置）")
        debuff = eng.state.actors["e1"].modifiers["LC_23041_DEF_DOWN"]
        assert debuff.duration == 2 and debuff.modifier_type == "debuff"
        assert stats(eng, "e1")["def_"] == pytest.approx(1000 * (1 - 0.12)), (
            "降防 = def_pct 负值——假人 1000 → 880")
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.0, tgt_def=880.0)), (
            "次击吃降防防御区")
        assert len([m for m in eng.state.actors["e1"].modifiers
                    if m == "LC_23041_DEF_DOWN"]) == 1, "同类效果无法叠加（replace 重挂）"

    def test_s5_def_down(self):
        eng = make_engine(build("23041", superimposition=5))
        cast(eng, "w", "t_basic")
        assert stats(eng, "e1")["def_"] == pytest.approx(1000 * (1 - 0.24))

    def test_weakness_dmg_segment_pending(self):
        """弱点段待实现：has_weakness 已接线，但「装备者添加的」弱点来源归属检索
        （weakness_add × source_id 双键谓词）无通道；即使目标携带装备者植入的弱点
        （最强情形），增伤段仍**不**生效（不硬凑）."""
        from hsr_nous.sim.state import Modifier
        eng = make_engine(build("23041"))
        e1 = eng.state.actors["e1"]
        eng._apply_modifier(e1, Modifier(
            modifier_id="T_IMPLANT", name="弱点植入", modifier_type="debuff",
            duration=2, source_id="w", weakness_add=["fire"]))
        atk = 1000 + 582.12
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.0)), (
            "弱点段未实现——装备者植入弱点目标也不吃 #3 增伤")
        assert not set(eng.state.actors["w"].modifiers), "装备者侧无增伤机制件"


# ---------------------------------------------------------------------------
# 23060 当一颗星照亮夜空：无视防御 32%（S1）；助战技回 6 能 +【启航】叠层
# （每层助战技 +20%；3 层时每层终结技 +20%）
# ---------------------------------------------------------------------------

class TestLC23060:
    def test_def_pen_and_assist_cycle(self):
        eng = make_engine(build("23060", actions=(ASSIST, ULT)))
        atk = 1000 + 635.04
        eff = stats(eng)
        assert eff["def_pen"] == pytest.approx(0.32)
        assert eff["dmg_bonus"].get("assist_dmg_boost", 0.0) == pytest.approx(0.0)
        assert eff["dmg_bonus"].get("ultimate_dmg_boost", 0.0) == pytest.approx(0.0), (
            "启航 0 层 → 终结技读层件 enable_if 关")
        # 第 1 助战：启航后置获得 → 当次不吃；回 6 能
        before = hp(eng, "e1")
        fire_assist(eng)
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.0, def_pen=0.32)), (
            "无视防御 32% → 防御区 1/(2-0.32)；启航当次不吃")
        assert energy(eng) == pytest.approx(6.0)
        assert eng.state.actors["w"].modifiers["LC_23060_QIHANG"].stacks == 1
        assert stats(eng)["dmg_bonus"]["assist_dmg_boost"] == pytest.approx(0.2)
        # 第 2 助战：1 层在挂 → 当次 +20%
        before = hp(eng, "e1")
        fire_assist(eng)
        assert before - hp(eng, "e1") == pytest.approx(expected_damage(atk, 0.2, def_pen=0.32))
        assert energy(eng) == pytest.approx(12.0)
        # 第 3 助战 → 3 层：助战 +60%、终结技读层件开（每层 +20% → 60%）
        fire_assist(eng)
        eff = stats(eng)
        assert eng.state.actors["w"].modifiers["LC_23060_QIHANG"].stacks == 3
        assert eff["dmg_bonus"]["assist_dmg_boost"] == pytest.approx(0.6)
        assert eff["dmg_bonus"]["ultimate_dmg_boost"] == pytest.approx(0.6)
        # 第 4 助战：层数钳 3、回能照发
        fire_assist(eng)
        assert eng.state.actors["w"].modifiers["LC_23060_QIHANG"].stacks == 3
        assert energy(eng) == pytest.approx(24.0)

    def test_s5(self):
        eng = make_engine(build("23060", superimposition=5, actions=(ASSIST,)))
        assert stats(eng)["def_pen"] == pytest.approx(0.48)
        fire_assist(eng)
        assert stats(eng)["dmg_bonus"]["assist_dmg_boost"] == pytest.approx(0.4)


# ---------------------------------------------------------------------------
# 23061 星火悄然闪耀：暴击率 +18%（S1）+【闪耀王冠】（按 on_skill_point_change
# 载荷 consumer 逐角色×回合耗点记账）
# ---------------------------------------------------------------------------

class TestLC23061:
    def test_permanent_crit(self):
        eng = make_engine(build("23061"))
        assert stats(eng)["crit_rate"] == pytest.approx(0.23)

    def test_s5(self):
        eng = make_engine(build("23061", superimposition=5))
        assert stats(eng)["crit_rate"] == pytest.approx(0.35)

    def test_crown_per_consumer_tally(self):
        """「任意角色自身同一回合累计耗点 ≥4」按角色分账（队友 2+2 同窗不合计）；
        单角色累计 4 → 装备者获王冠双件（战技增伤 0.72 自身 +
        全队无视防御 0.2 光环），持续 3 回合."""
        eng = team_engine("a", "b")
        w = eng.state.actors["w"]
        for aid, n in (("a", 2), ("b", 2)):
            for _ in range(n):
                cast(eng, aid, "t_skill")
        assert "LC_23061_CROWN" not in w.modifiers, "2+2 分账同窗不合计（官方「自身同一回合」）"
        assert eng.state.actors["a"].modifiers["LC_23061_TALLY"].stacks == 2
        assert eng.state.actors["b"].modifiers["LC_23061_TALLY"].stacks == 2
        for _ in range(2):
            cast(eng, "a", "t_skill")
        assert eng.state.actors["a"].modifiers["LC_23061_TALLY"].stacks == 4
        assert "LC_23061_CROWN" in w.modifiers, "单角色累计 4 → 王冠"
        assert w.modifiers["LC_23061_CROWN"].duration == 3
        eff_w, eff_a = stats(eng), stats(eng, "a")
        assert eff_w["dmg_bonus"]["skill_dmg_boost"] == pytest.approx(0.72), "装备者战技增伤"
        assert "skill_dmg_boost" not in eff_a["dmg_bonus"] or \
            eff_a["dmg_bonus"].get("skill_dmg_boost", 0.0) == 0.0, "战技增伤仅装备者"
        assert eff_w["def_pen"] == pytest.approx(0.2) and eff_a["def_pen"] == pytest.approx(0.2), (
            "全队无视防御 0.2（光环含装备者自身）")

    def test_crown_turn_window_reset(self):
        """回合窗：回合开始摘该行动者记账件——累计窗=自身同一回合；王冠件持续."""
        eng = team_engine("a")
        w = eng.state.actors["w"]
        for _ in range(4):
            cast(eng, "a", "t_skill")
        assert "LC_23061_CROWN" in w.modifiers
        emit(eng, "on_turn_start", actor="a")
        assert "LC_23061_TALLY" not in eng.state.actors["a"].modifiers, "回合开始记账清零"
        assert "LC_23061_CROWN" in w.modifiers, "王冠持续 3 回合不受记账重置影响"

    def test_sp_gain_no_tally_no_crown(self):
        """反例：产点（before < after）不记账不授予——耗点才计（consumer 增益恒空）."""
        eng = team_engine("a")
        w = eng.state.actors["w"]
        eng._adjust_skill_points(2, reason="hook")   # 钩产点 2
        assert "LC_23061_TALLY" not in w.modifiers
        assert "LC_23061_CROWN" not in w.modifiers
        for _ in range(3):
            cast(eng, "a", "t_skill")
        assert "LC_23061_CROWN" not in w.modifiers, "3 < 4 未达阈值"



# ---------------------------------------------------------------------------
# 24004 不息的演算：攻击 +8%（S1）常驻；击中叠层/≥3 名增速段待实测（头注——
# 攻击级命中计数通道缺，1314 翡翠同案）
# ---------------------------------------------------------------------------

class TestLC24004:
    def test_permanent_atk(self):
        eng = make_engine(build("24004"))
        assert stats(eng)["atk"] == pytest.approx((1000 + 529.2) * 1.08)

    def test_s5(self):
        eng = make_engine(build("24004", superimposition=5))
        assert stats(eng)["atk"] == pytest.approx((1000 + 529.2) * 1.12)


# ---------------------------------------------------------------------------
# 22004 宇宙大生意：攻击常驻（弱点计数增伤待实现）
# ---------------------------------------------------------------------------
class TestLC22004:
    def test_atk_pct_panel(self):
        eng = make_engine(build("22004"))
        assert stats(eng)["atk"] == pytest.approx((1000 + 476.28) * 1.08)

    def test_atk_pct_s5(self):
        eng = make_engine(build("22004", superimposition=5))
        assert stats(eng)["atk"] == pytest.approx((1000 + 476.28) * 1.16)

    def test_weakness_count_dmg_pending(self):
        """「每拥有1个不同属性弱点增伤」待实现（无弱点计数通道）."""
        eng = make_engine(build("22004"))
        assert stats(eng)["dmg_bonus"].get("all", 0.0) == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 23028 偏偏希望无价：暴击常驻 + 暴伤档追击增伤（含 scoped 无视防御）
# ---------------------------------------------------------------------------
class TestLC23028:
    def test_crit_rate_panel(self):
        eng = make_engine(build("23028"))
        assert stats(eng)["crit_rate"] == pytest.approx(0.05 + 0.16)

    def test_fua_boost_below_threshold(self):
        """暴伤 0.5 < #2=1.2 → 0 档（条件光环算术钳 0）."""
        eng = make_engine(build("23028", actions=(FUA,)))
        assert stats(eng)["dmg_bonus"].get("follow_up_dmg_boost", 0.0) == pytest.approx(0.0)

    def test_fua_boost_full_tier(self):
        """暴伤 2.0 → (2.0−1.2)//0.2=4 档（钳顶 #5=4）→ 追击增伤 +48%（S1）；
        伤害对轴：atk×1.48×区（含追加穿透 #6=0.2——同光锥机制复合）."""
        eng = make_engine(build("23028", actions=(FUA,)))
        eng.state.actors["w"].actor.stats.crit_dmg = 2.0
        assert stats(eng)["dmg_bonus"]["follow_up_dmg_boost"] == pytest.approx(0.48)
        before = hp(eng, "e1")
        cast(eng, "w", "t_fua")
        atk = 1000 + 582.12
        assert before - hp(eng, "e1") == pytest.approx(
            expected_damage(atk, 0.48, crit_rate=0.05 + 0.16, crit_dmg=2.0, def_pen=0.2))

    def test_fua_boost_partial_tier_s5(self):
        """S5（#4=0.2）：暴伤 1.7 → (1.7−1.2)//0.2=2 档 → +40%；暴击率 +28%."""
        eng = make_engine(build("23028", superimposition=5, actions=(FUA,)))
        eng.state.actors["w"].actor.stats.crit_dmg = 1.7
        assert stats(eng)["dmg_bonus"]["follow_up_dmg_boost"] == pytest.approx(0.4)
        assert stats(eng)["crit_rate"] == pytest.approx(0.05 + 0.28)

    def test_scoped_def_pen_ult_fua(self):
        """「终结技或追加攻击无视防御 #6」：进战挂窗 →
        终结技/追加 def 区按 #6=0.2（S1）穿透（scoped——面板恒 0）."""
        eng = make_engine(build("23028", actions=(BASIC, ULT, FUA)))
        assert stats(eng)["def_pen"] == pytest.approx(0.0), "scoped 件不进面板"
        atk = 1000 + 582.12
        before = hp(eng, "e1")
        cast(eng, "w", "t_fua")
        assert before - hp(eng, "e1") == pytest.approx(
            expected_damage(atk, 0.0, def_pen=0.2, crit_rate=0.05 + 0.16))
        before = hp(eng, "e1")
        fire_ult(eng, "w")
        assert before - hp(eng, "e1") == pytest.approx(
            expected_damage(atk, 0.0, def_pen=0.2, crit_rate=0.05 + 0.16))

    def test_scoped_def_pen_basic_unaffected(self):
        """普攻非终结技/追加 → def 区 0.5 不变（命中域两侧）；普攻后重挂刷窗."""
        eng = make_engine(build("23028", actions=(BASIC,)))
        atk = 1000 + 582.12
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(
            expected_damage(atk, 0.0, crit_rate=0.05 + 0.16))
        assert "LC_23028_ULT_FUA_DEF_PEN" in eng.state.actors["w"].modifiers

    def test_scoped_def_pen_s5(self):
        """S5：#6=0.36（追加穿透对轴）."""
        eng = make_engine(build("23028", superimposition=5, actions=(FUA,)))
        atk = 1000 + 582.12
        before = hp(eng, "e1")
        cast(eng, "w", "t_fua")
        assert before - hp(eng, "e1") == pytest.approx(
            expected_damage(atk, 0.0, def_pen=0.36, crit_rate=0.05 + 0.28))
