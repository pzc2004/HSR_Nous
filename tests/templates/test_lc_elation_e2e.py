"""欢愉（Elation）光锥族 e2e：白值三围 + 机制行为手算对轴 + 叠影 S1/S5 差分。

覆盖十件光锥：阿哈时刻欢愉度、笑点门槛与欢愉技叠层、上上签与波次回能、
能量恢复效率、易伤、终结技/战技对队友增益、战技点上限与推流、笑点获取。
本族官方文本无装备者命途要求，path 不匹配照常触发。
"""
from __future__ import annotations

import math

from tests._kit import (action, cast, dummy, emit, fire_ult, make_engine, mods,
                        stage, stats, team, wearer)

def basic():
    """本族普攻（回 1 点战技点、20 能量）。"""
    return action("basic", skill_point_gain=1, energy_gain=20)


def elation_skill():
    """本族欢愉技（回 5 能量）。"""
    return action("elation_skill", energy_gain=5)


def member(lc_id=None, *, sup=1, path=None, actor_id="w", actions=None, max_energy=100):
    """本族 inline 成员（缺省普攻带回能/战技点）。"""
    return wearer(lc_id, sup=sup, path=path, actor_id=actor_id,
                  actions=actions if actions is not None else [basic()],
                  stats={"max_energy": max_energy})


def battle(*members, sp=3):
    """本族引擎：成员 + 双假人关卡，指定初始战技点。"""
    return make_engine(team(*members), stage(dummy(1), dummy(2)), initial_sp=sp)


# ---------------------------------------------------------------------------
# 20023 嗤笑（3★）：阿哈时刻发动 → 欢愉度提高，持续到时刻结束
# ---------------------------------------------------------------------------
class TestLC20023:
    def test_aha_window_elation(self):
        """S1：阿哈时刻开始 → 欢愉度 +16%；结束 → 归零；重开再挂（max_stack 1 幂等）."""
        eng = battle(member("20023"))
        assert math.isclose(stats(eng, "w")["elation"], 0.0, rel_tol=1e-9), "时刻外无加成"
        emit(eng, "aha_instant_start", consumed=5.0, extra=0, actors=["w"])
        assert math.isclose(stats(eng, "w")["elation"], 0.16, rel_tol=1e-9), "时刻内 +16%"
        assert math.isclose(mods(eng, "w")["LC_20023_ELATION_UP"].stacks, 1.0)
        emit(eng, "aha_instant_end", consumed=5.0, extra=0, actors=["w"])
        assert math.isclose(stats(eng, "w")["elation"], 0.0, rel_tol=1e-9), "时刻结束即摘"
        emit(eng, "aha_instant_start", consumed=5.0, extra=0, actors=["w"])
        assert math.isclose(stats(eng, "w")["elation"], 0.16, rel_tol=1e-9), "重开再挂"
        assert math.isclose(mods(eng, "w")["LC_20023_ELATION_UP"].stacks, 1.0)

    def test_s5_elation_diff(self):
        """S5（#1=0.32）：时刻内欢愉度 +32%."""
        eng = battle(member("20023", sup=5))
        emit(eng, "aha_instant_start", consumed=5.0, extra=0, actors=["w"])
        assert math.isclose(stats(eng, "w")["elation"], 0.32, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 20024 残泪（3★）：笑点 ≥10 → 暴击伤害提高
# ---------------------------------------------------------------------------
class TestLC20024:
    def test_punchline_threshold_toggle(self):
        """S1：笑点 0/9 → 暴伤 0.5 不加；10/15 → 0.5+0.2=0.7（enable_if 面板读取即重估）."""
        eng = battle(member("20024"))
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5, rel_tol=1e-9), "0 笑点不加"
        eng.state.punchline = 9.0
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5, rel_tol=1e-9), "9 笑点不加"
        eng.state.punchline = 10.0
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.7, rel_tol=1e-9), "10 笑点门槛达标"
        eng.state.punchline = 15.0
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.7, rel_tol=1e-9), "门槛以上维持"
        eng.state.punchline = 3.0
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5, rel_tol=1e-9), "回落即失效"

    def test_s5_crit_diff(self):
        """S5（#2=0.4）：达标暴伤 0.9."""
        eng = battle(member("20024", sup=5))
        eng.state.punchline = 10.0
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.9, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 21065 今日好手气（4★）：暴击率常驻 + 欢愉技叠层欢愉度（至多 2 层）
# ---------------------------------------------------------------------------
class TestLC21065:
    def test_elation_skill_stacks_cap2(self):
        """S1：暴击率 0.05+0.12=0.17；欢愉技×3 → 层数 1/2/2（钳 #3=2）、欢愉度
        0.12/0.24/0.24（数值件 replace 烘焙=参数×现场层数）."""
        eng = battle(member("21065", actions=[basic(), elation_skill()]))
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.17, rel_tol=1e-9), "暴击率常驻"
        cast(eng, "w", "t_elation")
        assert math.isclose(mods(eng, "w")["LC_21065_LUCKY_STACK"].stacks, 1.0)
        assert math.isclose(stats(eng, "w")["elation"], 0.12, rel_tol=1e-9)
        cast(eng, "w", "t_elation")
        assert math.isclose(mods(eng, "w")["LC_21065_LUCKY_STACK"].stacks, 2.0)
        assert math.isclose(stats(eng, "w")["elation"], 0.24, rel_tol=1e-9)
        cast(eng, "w", "t_elation")
        assert math.isclose(mods(eng, "w")["LC_21065_LUCKY_STACK"].stacks, 2.0), "钳 2 层"
        assert math.isclose(stats(eng, "w")["elation"], 0.24, rel_tol=1e-9), "叠层封顶"

    def test_basic_no_stack(self):
        """普攻非欢愉技——不叠层."""
        eng = battle(member("21065", actions=[basic(), elation_skill()]))
        cast(eng, "w", "t_basic")
        assert "LC_21065_LUCKY_STACK" not in mods(eng, "w")

    def test_s5_stacks_diff(self):
        """S5（#1=0.2 / #2=0.2）：暴击率 0.25；两层欢愉度 0.4."""
        eng = battle(member("21065", sup=5, actions=[basic(), elation_skill()]))
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.25, rel_tol=1e-9)
        cast(eng, "w", "t_elation")
        cast(eng, "w", "t_elation")
        assert math.isclose(stats(eng, "w")["elation"], 0.4, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 23054 当她决定看见（5★）：速度常驻 + 上上签（进战/对我方终结技）+ 波次回能
# ---------------------------------------------------------------------------
class TestLC23054:
    def test_battle_start_great_fortune(self):
        """S1：spd 118；进战上上签——全队暴击率 +10%/暴伤 +30%（光环辐射队友）、
        装备者自身能量恢复效率 +12%（队友不吃）×3 回合."""
        eng = battle(member("23054"), member(None, actor_id="a"))
        assert math.isclose(stats(eng, "w")["spd"], 118.0, rel_tol=1e-9), "速度常驻 #1"
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.15, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.8, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["crit_rate"], 0.15, rel_tol=1e-9), "团队暴击率光环"
        assert math.isclose(stats(eng, "a")["crit_dmg"], 0.8, rel_tol=1e-9), "团队暴伤光环"
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.12, rel_tol=1e-9), "自身 ERR"
        assert math.isclose(stats(eng, "a")["energy_regen"], 1.0, rel_tol=1e-9), "ERR 不辐射"
        assert math.isclose(mods(eng, "w")["LC_23054_GREAT_FORTUNE"].duration, 3.0)

    def ult_members(self, sup=1):
        actions = [basic(),
                   {"action_id": "w_ult_ally", "name": "对我方终结技", "action_type": "ultimate",
                    "target_type": "ally_single", "energy_cost": 100},
                   {"action_id": "w_ult_foe", "name": "对敌终结技", "action_type": "ultimate",
                    "target_type": "single", "damage_type": "fire",
                    "scaling": [{"atk": 1.0}], "energy_cost": 100, "toughness_dmg": 30}]
        return [member("23054", sup=sup, actions=actions), member(None, actor_id="a")]

    def test_ult_on_ally_regrant(self):
        """对我方目标施放终结技 → 上上签重发（摘除后重挂；stacks 恒 1 不叠层）."""
        eng = battle(*self.ult_members())
        w = eng.state.actors["w"]
        eng._remove_modifier(w, "LC_23054_GREAT_FORTUNE")
        eng._remove_modifier(w, "LC_23054_GREAT_FORTUNE_ERR")
        fire_ult(eng, "w", "w_ult_ally", energy=100, target="a")
        assert math.isclose(stats(eng, "a")["crit_rate"], 0.15, rel_tol=1e-9), "重发团队光环"
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.12, rel_tol=1e-9), "重发自身 ERR"
        assert math.isclose(mods(eng, "w")["LC_23054_GREAT_FORTUNE"].stacks, 1.0)

    def test_ult_on_enemy_no_regrant(self):
        """对敌方施放终结技 ≠ 对我方——不重发（只认我方目标）."""
        eng = battle(*self.ult_members())
        w = eng.state.actors["w"]
        eng._remove_modifier(w, "LC_23054_GREAT_FORTUNE")
        eng._remove_modifier(w, "LC_23054_GREAT_FORTUNE_ERR")
        fire_ult(eng, "w", "w_ult_foe", energy=100)
        assert "LC_23054_GREAT_FORTUNE" not in mods(eng, "w")

    def test_wave_start_energy(self):
        """波次开始 → 回 15 能（统一管线乘 ERR：15×1.12=16.8；「固定」是否豁免 ERR 待实测）."""
        eng = battle(member("23054"))
        st = eng.state.actors["w"]
        assert math.isclose(st.current_energy, 0.0)
        emit(eng, "on_wave_start", wave_index=1)
        assert math.isclose(st.current_energy, 15.0 * 1.12, rel_tol=1e-9)

    def test_s5_full_diff(self):
        """S5（#1=0.3 / #2=0.14 / #3=0.6 / #5=0.2）：spd 130、暴击率 0.19、暴伤 1.1、ERR 1.2."""
        eng = battle(member("23054", sup=5), member(None, actor_id="a"))
        assert math.isclose(stats(eng, "w")["spd"], 130.0, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["crit_rate"], 0.19, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["crit_dmg"], 1.1, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.2, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 23058 邂逅于下一个花季（5★）：暴伤常驻 + 能量恢复效率（含超出档）+ 欢愉技易伤
# ---------------------------------------------------------------------------
class TestLC23058:
    def test_crit_dmg_and_err_base(self):
        """S1：暴伤 0.5+0.6=1.1；能量上限 100（≤120 无超出）→ ERR 1.1."""
        eng = battle(member("23058"))
        assert math.isclose(stats(eng, "w")["crit_dmg"], 1.1, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.1, rel_tol=1e-9), "无超出档"

    def test_err_excess_tier(self):
        """能量上限 160：超出 40 → ERR=1+0.1+40/10×0.003=1.112（能量上限取 $self.max_energy）；
        普攻回 20×1.112=22.24."""
        eng = battle(member("23058", max_energy=160))
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.112, rel_tol=1e-9)
        st = eng.state.actors["w"]
        cast(eng, "w", "t_basic")
        assert math.isclose(st.current_energy, 20 * 1.112, rel_tol=1e-9)

    def test_elation_skill_vulnerability(self):
        """S1：欢愉技 → 敌方全体承伤 +15%×2 回合（两假人同挂）；重放不叠层；
        普攻伤害对轴：atk 1635.04 × 防御区 0.5 × 未击破 0.9 × 期望暴击 1.055 × 易伤 1.15."""
        eng = battle(member("23058", actions=[basic(), elation_skill()]))
        e1, e2 = eng.state.actors["e1"], eng.state.actors["e2"]
        atk, cz = 1000 + 635.04, 1 + 0.05 * 1.1
        hp1 = e1.current_hp
        cast(eng, "w", "t_basic")
        assert math.isclose(hp1 - e1.current_hp, atk * 0.5 * 0.9 * cz, rel_tol=1e-9), "施放前无易伤"
        cast(eng, "w", "t_elation")
        assert math.isclose(stats(eng, "e1")["vulnerability"], 0.15, rel_tol=1e-9)
        assert math.isclose(stats(eng, "e2")["vulnerability"], 0.15, rel_tol=1e-9), "敌方全体"
        assert math.isclose(mods(eng, "e1")["LC_23058_VULNERABILITY"].duration, 2.0)
        cast(eng, "w", "t_elation")
        assert math.isclose(stats(eng, "e1")["vulnerability"], 0.15, rel_tol=1e-9), (
            "同类效果无法叠加（replace 整换）")
        hp1 = e1.current_hp
        cast(eng, "w", "t_basic")
        assert math.isclose(hp1 - e1.current_hp, atk * 0.5 * 0.9 * cz * 1.15, rel_tol=1e-9)

    def test_s5_vulnerability_diff(self):
        """S5（#1=1.2 / #2=0.3）：暴伤 1.7；承伤 +30%."""
        eng = battle(member("23058", sup=5, actions=[basic(), elation_skill()]))
        assert math.isclose(stats(eng, "w")["crit_dmg"], 1.7, rel_tol=1e-9)
        cast(eng, "w", "t_elation")
        assert math.isclose(stats(eng, "e1")["vulnerability"], 0.3, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 本族光锥无命途门槛：官方文本无装备者命途要求——path 不匹配照常触发（代表两件）
# ---------------------------------------------------------------------------
class TestElationNoPathGate:
    def test_21065_on_non_elation_path(self):
        """21065 挂 path='destruction' 装备员：暴击率常驻与欢愉技叠层照触发——文本无
        「装备者命途为欢愉时」条件."""
        eng = battle(member("21065", path="destruction",
                            actions=[basic(), elation_skill()]))
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.17, rel_tol=1e-9)
        cast(eng, "w", "t_elation")
        assert math.isclose(stats(eng, "w")["elation"], 0.12, rel_tol=1e-9)

    def test_23058_on_non_elation_path(self):
        """23058 挂 path='destruction'：欢愉技易伤照触发."""
        eng = battle(member("23058", path="destruction",
                            actions=[basic(), elation_skill()]))
        cast(eng, "w", "t_elation")
        assert math.isclose(stats(eng, "e1")["vulnerability"], 0.15, rel_tol=1e-9)


SKILL_ALLY = {"action_id": "t_skill_a", "name": "战技·辅", "action_type": "skill",
              "target_type": "ally_single", "skill_point_cost": 1, "energy_gain": 0}
ULT_ALLY = {"action_id": "t_ult_a", "name": "终结技·辅", "action_type": "ultimate",
            "target_type": "ally_single", "energy_cost": 100, "energy_gain": 0}
ULT_SELF = {"action_id": "t_ult_self", "name": "终结技·己", "action_type": "ultimate",
            "target_type": "self", "energy_cost": 100, "energy_gain": 0}


# ---------------------------------------------------------------------------
# 21064 菇菇嘎嘎历险记（4★）：欢愉度常驻 + 欢愉技挂欢愉承伤（scoped）
# ---------------------------------------------------------------------------
class TestLC21064:
    def test_elation_base(self):
        eng = battle(member("21064"))
        assert math.isclose(stats(eng, "w")["elation"], 0.12, rel_tol=1e-9)

    def test_elation_skill_scoped_vuln(self):
        """S1：欢愉技 → 两假人挂欢愉承伤件（2 回合）；面板承伤 0（scoped 不进层）；
        欢愉伤害路由实算 ×1.06（hit_condition 'elation_damage' 命中域）."""
        eng = battle(member("21064", actions=[basic(), elation_skill()]))
        e1, e2 = eng.state.actors["e1"], eng.state.actors["e2"]
        w = eng.state.actors["w"]
        r0 = eng.pipeline.settle_damage("elation", w, e1, element="fire",
                                        params={"ability_multiplier": 1.0, "punchline_source": 1.0})
        cast(eng, "w", "t_elation")
        assert "LC_21064_ELATION_VULN" in mods(eng, "e1")
        assert "LC_21064_ELATION_VULN" in mods(eng, "e2")
        assert mods(eng, "e1")["LC_21064_ELATION_VULN"].duration == 2
        assert math.isclose(stats(eng, "e1")["vulnerability"], 0.0, abs_tol=1e-12), (
            "scoped 件不进面板承伤层")
        r1 = eng.pipeline.settle_damage("elation", w, e1, element="fire",
                                        params={"ability_multiplier": 1.0, "punchline_source": 1.0})
        assert math.isclose(r1.value, r0.value * 1.06, rel_tol=1e-9), "欢愉伤害 +6%（S1）"

    def test_s5_vuln_diff(self):
        eng = battle(member("21064", sup=5, actions=[basic(), elation_skill()]))
        assert math.isclose(stats(eng, "w")["elation"], 0.2, rel_tol=1e-9)
        w, e1 = eng.state.actors["w"], eng.state.actors["e1"]
        r0 = eng.pipeline.settle_damage("elation", w, e1, element="fire",
                                        params={"ability_multiplier": 1.0, "punchline_source": 1.0})
        cast(eng, "w", "t_elation")
        r1 = eng.pipeline.settle_damage("elation", w, e1, element="fire",
                                        params={"ability_multiplier": 1.0, "punchline_source": 1.0})
        assert math.isclose(r1.value, r0.value * 1.10, rel_tol=1e-9), "欢愉伤害 +10%（S5）"


# ---------------------------------------------------------------------------
# 22007 未来，有我们一起（4★）：暴伤常驻 + 终结技后全队欢愉度
# ---------------------------------------------------------------------------
class TestLC22007:
    def test_crit_dmg_base(self):
        eng = battle(member("22007"))
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5 + 0.12, rel_tol=1e-9)

    def test_ult_team_elation(self):
        """S1：终结技 → 全队欢愉度 +8%×1 回合（含队友——effect_scope team 光环）."""
        ally = member(None, actor_id="a")
        eng = battle(member("22007", actions=[basic(), ULT_SELF]), ally)
        fire_ult(eng, "w", "t_ult_self", energy=100)
        assert math.isclose(stats(eng, "w")["elation"], 0.08, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["elation"], 0.08, rel_tol=1e-9)
        assert mods(eng, "w")["LC_22007_TEAM_ELATION"].duration == 1

    def test_s5_elation_diff(self):
        eng = battle(member("22007", sup=5, actions=[basic(), ULT_SELF]))
        fire_ult(eng, "w", "t_ult_self", energy=100)
        assert math.isclose(stats(eng, "w")["elation"], 0.12, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 23053 花花世界迷人眼（5★）：暴伤常驻 + 欢愉命途计数战技点上限；
# 耗点无视防御 + 同回合我方耗点 ≥4 获【推流】（全队欢愉度）
# ---------------------------------------------------------------------------
class TestLC23053:
    def test_crit_dmg_base(self):
        eng = battle(member("23053"))
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5 + 0.48, rel_tol=1e-9)

    def test_sp_max_by_elation_count(self):
        """S1：1 名欢愉命途 → 上限 5+1=6；4 名 → 5+min(4,3)=8（#2=1、#3=3）."""
        eng = battle(member("23053", path="elation"))
        assert eng.state.sp_max_override == 6
        members = [member("23053", path="elation"), *[
            member(None, actor_id=f"a{i}", path="elation") for i in range(3)]]
        eng4 = battle(*members)
        assert eng4.state.sp_max_override == 8

    def test_scoped_def_no_stacks(self):
        """耗点无视防御：未耗点=0 层 → 无穿透（计数件按当前层数逐次命中求值）."""
        eng = battle(member("23053", path="elation", actions=[basic()]))
        assert math.isclose(stats(eng, "w")["def_pen"], 0.0, abs_tol=1e-12)

    def test_stream_promo_trigger(self):
        """同一回合我方累计耗点 ≥#7(=4) → 装备者获【推流】（全队欢愉度 #4=0.2，
        effect_scope team 光环）；3 点不触发（反例）."""
        ally = member(None, actor_id="a", path="elation",
                       actions=[{"action_id": "a_skill", "name": "战技", "action_type": "skill",
                                 "target_type": "single", "damage_type": "fire",
                                 "scaling": [{"atk": 1.0}], "toughness_dmg": 10,
                                 "skill_point_cost": 1}])
        wearer = member("23053", path="elation",
                         actions=[{"action_id": "w_skill", "name": "战技", "action_type": "skill",
                                   "target_type": "single", "damage_type": "fire",
                                   "scaling": [{"atk": 1.0}], "toughness_dmg": 10,
                                   "skill_point_cost": 1}])
        eng = battle(wearer, ally, sp=5)
        w_mods = lambda: mods(eng, "w")
        cast(eng, "a", "a_skill"); cast(eng, "w", "w_skill"); cast(eng, "a", "a_skill")
        assert w_mods()["LC_23053_PROMO_TALLY"].stacks == 3
        assert "LC_23053_STREAM_PROMO" not in w_mods(), "3 < 4 未达阈值（反例）"
        cast(eng, "w", "w_skill")
        assert "LC_23053_STREAM_PROMO" in w_mods(), "同窗累计 4 → 推流"
        assert math.isclose(stats(eng, "w")["elation"], 0.2, rel_tol=1e-9), "装备者欢愉度 +20%"
        assert math.isclose(stats(eng, "a")["elation"], 0.2, rel_tol=1e-9), "全队欢愉度 +20%（光环）"

    def test_stream_promo_turn_window_reset(self):
        """推流回合窗：任意回合开始清空耗点计数（「同一回合」单回合窗——跨窗 3+2 不累计）；
        推流获得后常驻（官方未写明时长，获得即常驻）."""
        ally = member(None, actor_id="a", path="elation",
                       actions=[{"action_id": "a_skill", "name": "战技", "action_type": "skill",
                                 "target_type": "single", "damage_type": "fire",
                                 "scaling": [{"atk": 1.0}], "toughness_dmg": 10,
                                 "skill_point_cost": 1}])
        eng = battle(member("23053", path="elation"), ally, sp=5)
        cast(eng, "a", "a_skill"); cast(eng, "a", "a_skill"); cast(eng, "a", "a_skill")
        emit(eng, "on_turn_start", actor="a")
        assert "LC_23053_PROMO_TALLY" not in mods(eng, "w"), "回合开始记账清零"
        cast(eng, "a", "a_skill"); cast(eng, "a", "a_skill")
        assert "LC_23053_STREAM_PROMO" not in mods(eng, "w"), (
            "跨窗 3+2 不累计（前一窗 3 已清，本窗 2 < 4）")


# ---------------------------------------------------------------------------
# 23057 欢迎来到银河城（5★）：速度常驻 + 对自身终结技得笑点（普攻×3 重置）
# ---------------------------------------------------------------------------
class TestLC23057:
    def test_spd_pct(self):
        assert math.isclose(stats(battle(member("23057")), "w")["spd"], 118.0,
                            rel_tol=1e-9)

    def test_self_ult_punchline_once_then_reset(self):
        """S1：对自身终结技 → 笑点 +20 并上闩；闩在再放不获；普攻 ×3 重置后再放 +20."""
        eng = battle(member("23057", actions=[basic(), ULT_SELF]))
        fire_ult(eng, "w", "t_ult_self", energy=100)
        assert math.isclose(eng.state.punchline, 20.0, rel_tol=1e-9)
        fire_ult(eng, "w", "t_ult_self", energy=100)
        assert math.isclose(eng.state.punchline, 20.0, rel_tol=1e-9), "闩在不再获（限 1 次）"
        for _ in range(3):
            cast(eng, "w", "t_basic")
        assert "LC_23057_USED" not in mods(eng, "w"), "普攻×3 重置"
        fire_ult(eng, "w", "t_ult_self", energy=100)
        assert math.isclose(eng.state.punchline, 40.0, rel_tol=1e-9)

    def test_s5_punchline_diff(self):
        eng = battle(member("23057", sup=5, actions=[basic(), ULT_SELF]))
        fire_ult(eng, "w", "t_ult_self", energy=100)
        assert math.isclose(eng.state.punchline, 40.0, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 24006 欢愉满溢祝福（5★）：攻击常驻 + 对我方单体放技挂目标欢愉度
# ---------------------------------------------------------------------------
class TestLC24006:
    def test_ally_skill_target_elation(self):
        """S1：对我方单体放战技 → 目标欢愉度 +12%×2 回合."""
        ally = member(None, actor_id="a")
        eng = battle(member("24006", actions=[basic(), SKILL_ALLY]), ally)
        cast(eng, "w", "t_skill_a", target="a")
        assert math.isclose(stats(eng, "a")["elation"], 0.12, rel_tol=1e-9)
        assert mods(eng, "a")["LC_24006_TARGET_ELATION"].duration == 2

    def test_ally_ult_also_triggers(self):
        ally = member(None, actor_id="a")
        eng = battle(member("24006", actions=[basic(), ULT_ALLY]), ally)
        fire_ult(eng, "w", "t_ult_a", energy=100, target="a")
        assert math.isclose(stats(eng, "a")["elation"], 0.12, rel_tol=1e-9)

    def test_enemy_target_no_trigger(self):
        """对敌放技不挂（我方单体限定）."""
        eng = battle(member("24006", actions=[basic(), SKILL_ALLY]))
        cast(eng, "w", "t_basic")
        assert "LC_24006_TARGET_ELATION" not in mods(eng, "e1")

    def test_s5_values(self):
        ally = member(None, actor_id="a")
        eng = battle(member("24006", sup=5, actions=[basic(), SKILL_ALLY]), ally)
        assert math.isclose(stats(eng, "w")["atk"], (1000 + 529.2) * 1.4, rel_tol=1e-9)
        cast(eng, "w", "t_skill_a", target="a")
        assert math.isclose(stats(eng, "a")["elation"], 0.24, rel_tol=1e-9)
