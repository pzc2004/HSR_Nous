"""毁灭光锥族 e2e（23 件）：白值三围 + 机制行为手算对轴 + 命途门控 + 叠影差分。

覆盖 3★/4★/5★ 全族，含队友受击/耗血、低血目标、击破、终结技能量上限等分支。
对局口径与常数见 `tests/_kit.py`，本族对局配置见 `duel`。
"""
from __future__ import annotations

import math

from tests._kit import (BASIC, FUA, SKILL, Z, action, actor, cast, emit, fire_ult,
                        make_engine, mods, stats, team, wearer)


def duel(lc_id, *, superimposition=1, path="destruction", hp=3000,
         max_energy=100, with_ally=False):
    """本族对局：装备员（终结技 150% ATK、能耗 = 能量上限）+ 可选 harmony 队友，单假人。"""
    attacks = [BASIC, SKILL,
               action("ultimate", scaling=[{"atk": 1.5}], energy_cost=max_energy),
               FUA]
    members = [wearer(lc_id, sup=superimposition, path=path, name="装备员",
                      actions=attacks, stats={"hp": hp, "max_energy": max_energy})]
    if with_ally:
        members.append(wearer(
            None, actor_id="ally", name="队友", path="harmony",
            actions=[action("basic", action_id="a_basic", name="普攻", damage_type="ice")],
            stats={"spd": 90}))
    return make_engine(team(*members))


def hit(eng, target, source="e1", amount=100.0):
    """受击事实（after_being_hit 收尾事件直发）."""
    emit(eng, "after_being_hit", target=target, source=source, amount=amount,
         action_type="basic", damage_type="physical")


def hp_down(eng, target, amount, *, reason="hit", source="e1"):
    """HP 降低事实（on_hp_decrease 直发）."""
    emit(eng, "on_hp_decrease", target=target, source=source, amount=amount, reason=reason)


def hp_up(eng, target, amount, *, source="ally"):
    """HP 回复事实（on_hp_increase 直发）."""
    emit(eng, "on_hp_increase", target=target, source=source, amount=amount,
         excess=0.0, reason="heal")


def white_atk(lc_id):
    """装备员白值攻击总账 = member 1000 + 光锥白值 atk（锚表第 1 列，官方正确值现算）."""
    return 1000.0 + white(lc_id)[1]


def white_hp(lc_id):
    """装备员白值生命总账 = member 3000 + 光锥白值 hp（锚表第 0 列）."""
    return 3000.0 + white(lc_id)[0]


def crit_zone(crit_rate, crit_dmg):
    return 1 + min(1, crit_rate) * crit_dmg


# ---------------------------------------------------------------------------
from tests._lc_white import white
# 3★
# ---------------------------------------------------------------------------

class TestLC20002天倾:
    """普攻/战技类型桶增伤（dmg_basic/skill_dmg_boost）；终结技不吃."""

    def test_mechanism_s1(self):
        eng = duel("20002")
        assert "LC_20002_DMG" in mods(eng, "w")
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("20002") * 1.2 * Z, rel_tol=1e-9)
        assert math.isclose(cast(eng, "w", "t_skill"), white_atk("20002") * 1.2 * Z, rel_tol=1e-9)
        assert math.isclose(fire_ult(eng, "w"), white_atk("20002") * 1.5 * 1.0 * Z, rel_tol=1e-9), "终结技无类型桶"

    def test_superimposition_s5(self):
        eng = duel("20002", superimposition=5)
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("20002") * 1.4 * Z, rel_tol=1e-9), "S5=0.40"

    def test_path_gate(self):
        eng = duel("20002", path="hunt")
        assert "LC_20002_DMG" not in mods(eng, "w")
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("20002") * 1.0 * Z, rel_tol=1e-9)


class TestLC20009乐圮:
    """目标 HP%>50% scoped 增伤（target_hp_ratio 命中域载荷 + scoped all_dmg；
    命中域计入、面板不读）."""

    def test_high_hp_target_boosted(self):
        """S1：目标 HP% 1.0 > #1=0.5 → 增伤 +20%（命中侧）."""
        eng = duel("20009")
        assert math.isclose(stats(eng, "w")["dmg_bonus"].get("all", 0.0), 0.0, abs_tol=1e-12), \
            "scoped 件不进面板"
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("20009") * 1.2 * Z, rel_tol=1e-9)

    def test_low_hp_target_not_boosted(self):
        """目标 HP% 0.4 ≤ 0.5 → 不生效（命中域另一侧，裸伤）."""
        eng = duel("20009")
        eng.state.actors["e1"].current_hp *= 0.4
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("20009") * 1.0 * Z, rel_tol=1e-9)

    def test_path_gate(self):
        eng = duel("20009", path="hunt")
        assert "LC_20009_DMG_HIGH_HP" not in mods(eng, "w")
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("20009") * 1.0 * Z, rel_tol=1e-9)


class TestLC20016俱殁:
    """HP<80% 条件光环暴击率（enable_if 现场重估）."""

    def test_hp_threshold_toggle(self):
        eng = duel("20016")
        st = actor(eng, "w")
        assert "LC_20016_MUTUAL_DEMISE_CRIT" in st.modifiers, "件常驻挂载（门控非挂摘）"
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05), "满血档不生效"
        st.current_hp = st.current_hp * 0.5
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05 + 0.12, rel_tol=1e-9), "半血档 +12%"
        assert math.isclose(cast(eng, "w", "t_basic"),
                            white_atk("20016") * 0.5 * 0.9 * crit_zone(0.17, 0.5), rel_tol=1e-9)

    def test_path_gate(self):
        eng = duel("20016", path="hunt")
        st = actor(eng, "w")
        assert "LC_20016_MUTUAL_DEMISE_CRIT" not in st.modifiers
        st.current_hp = st.current_hp * 0.5
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05)


# ---------------------------------------------------------------------------
# 4★
# ---------------------------------------------------------------------------

class TestLC21005鼹鼠党:
    """三类行动分别叠一层淘气值（各 max_stack 1，同类重复不复叠），每层 atk_pct."""

    def test_three_stacks_respectively(self):
        eng = duel("21005")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21005"), rel_tol=1e-9), "开局无层"
        cast(eng, "w", "t_basic")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21005") * 1.12, rel_tol=1e-9), "普攻一层"
        cast(eng, "w", "t_skill")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21005") * 1.24, rel_tol=1e-9), "战技再一层"
        fire_ult(eng, "w")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21005") * 1.36, rel_tol=1e-9), "终结技第三层"
        cast(eng, "w", "t_basic")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21005") * 1.36, rel_tol=1e-9), "同类行动不复叠"

    def test_path_gate(self):
        eng = duel("21005", path="hunt")
        cast(eng, "w", "t_basic")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21005"), rel_tol=1e-9)
        assert not [m for m in mods(eng, "w") if m.startswith("LC_21005")]


class TestLC21012秘密誓心:
    """常驻全增伤 + HP% 比较额外段（target_hp_ratio ∩ hp_of/max_hp_of 跨 actor 比较
    + scoped all_dmg）."""

    def test_constant_all_dmg(self):
        """S1：目标/装备者均满血（1.0 ≥ 1.0）→ 常驻 0.2 + 额外 0.2 双段同池 = ×1.4
        （逐发对轴——目标掉血即跌破装备者比率翻转，两发间补满隔离边界）."""
        eng = duel("21012")
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("21012") * 1.4 * Z, rel_tol=1e-9)
        eng.state.actors["e1"].current_hp = 1e9   # 补满隔离：目标掉血后比率 < 满血装备者
        assert math.isclose(cast(eng, "w", "t_skill"), white_atk("21012") * 1.4 * Z, rel_tol=1e-9)

    def test_extra_segment_hp_gate(self):
        """目标 HP% 0.3 < 装备者 1.0 → 额外段不生效，只常驻 ×1.2（命中域两侧）."""
        eng = duel("21012")
        eng.state.actors["e1"].current_hp *= 0.3
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("21012") * 1.2 * Z, rel_tol=1e-9)

    def test_extra_segment_s5(self):
        """S5：双段各 +40% → ×1.8."""
        eng = duel("21012", superimposition=5)
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("21012") * 1.8 * Z, rel_tol=1e-9)

    def test_path_gate(self):
        eng = duel("21012", path="hunt")
        assert "LC_21012_DMG_BONUS" not in mods(eng, "w")
        assert "LC_21012_DMG_EXTRA" not in mods(eng, "w")
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("21012") * 1.0 * Z, rel_tol=1e-9)


class TestLC21019在蓝天下:
    """常驻 atk_pct + 击杀暴击 3 回合."""

    def test_constant_and_on_kill(self):
        eng = duel("21019")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21019") * 1.16, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05), "未击杀无暴击档"
        eng.state.actors["e1"].current_hp = 1.0   # 压血喂击杀
        cast(eng, "w", "t_basic")
        assert not eng.state.actors["e1"].alive, "击杀成立"
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05 + 0.12, rel_tol=1e-9)
        assert mods(eng, "w")["LC_21019_CRITRATE_ON_KILL"].duration == 3, "持续 3 回合"

    def test_path_gate(self):
        eng = duel("21019", path="hunt")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21019"), rel_tol=1e-9), "常驻段被命途闸"
        eng.state.actors["e1"].current_hp = 1.0
        cast(eng, "w", "t_basic")
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05)


class TestLC21026散步时间:
    """常驻 atk_pct；灼烧/裂伤增伤段（dot_kind 精确集合：仅灼烧/裂伤两支触发）."""

    def test_constant_atk_pct(self):
        eng = duel("21026")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21026") * 1.10, rel_tol=1e-9)

    def test_path_gate(self):
        eng = duel("21026", path="hunt")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21026"), rel_tol=1e-9)

    def _dot(self, eng, elem, name, source="x"):
        from hsr_nous.sim.state import Modifier
        e1 = eng.state.actors["e1"]
        eng._apply_modifier(e1, Modifier(
            modifier_id=f"T_DOT_{elem}", name=name, modifier_type="dot",
            duration=2, dot_element=elem, dot_ratio=1.0, source_id=source))
        return e1

    def test_burn_target_boosted(self):
        """灼烧目标增伤 #2（S1 0.16——dot_kind 精确集合一支）."""
        eng = duel("21026")
        self._dot(eng, "fire", "灼烧")
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("21026") * 1.1 * Z * 1.16, rel_tol=1e-9)

    def test_bleed_target_boosted(self):
        """裂伤目标增伤（dot_kind 双值另一支）."""
        eng = duel("21026")
        self._dot(eng, "physical", "裂伤")
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("21026") * 1.1 * Z * 1.16, rel_tol=1e-9)

    def test_dot_kind_set_counterexamples(self):
        """反例：无 dot 不增伤；触电/风化（集合外两类）不增伤——dot_kind 精确集合."""
        eng = duel("21026")
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("21026") * 1.1 * Z, rel_tol=1e-9), (
            "无 dot 不增伤")
        for elem, name in (("thunder", "触电"), ("wind", "风化")):
            eng2 = duel("21026")
            self._dot(eng2, elem, name)
            assert math.isclose(cast(eng2, "w", "t_basic"), white_atk("21026") * 1.1 * Z, rel_tol=1e-9), (
                f"{name}不在灼烧/裂伤集合 → 不增伤")


class TestLC21033无处可逃:
    """常驻 atk_pct + 击杀按攻击力回血."""

    def test_on_kill_heal(self):
        eng = duel("21033")
        st = actor(eng, "w")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("21033") * 1.24, rel_tol=1e-9)
        st.current_hp = 2000.0
        eng.state.actors["e1"].current_hp = 1.0
        cast(eng, "w", "t_basic")
        assert not eng.state.actors["e1"].alive
        assert math.isclose(st.current_hp, 2000.0 + white_atk("21033") * 1.24 * 0.12, rel_tol=1e-9), (
            "回复 = 有效攻击力 ×12%（heal flat 槽，无治疗加成源）")

    def test_path_gate(self):
        eng = duel("21033", path="hunt")
        st = actor(eng, "w")
        st.current_hp = 2000.0
        eng.state.actors["e1"].current_hp = 1.0
        cast(eng, "w", "t_basic")
        assert math.isclose(st.current_hp, 2000.0), "命途不匹配击杀不回血"


class TestLC21038在火的远处:
    """单次受击/耗血 >25% 生命上限 → 回血 15% + 增伤 2 回合；3 回合冷却."""

    def test_hit_branch_and_cooldown(self):
        eng = duel("21038")
        st = actor(eng, "w")
        st.current_hp = 500.0   # 假定位损后血线（事件只载事实，扣血手动对齐）
        hp_down(eng, "w", 1100.0)   # > 4058.4×0.25 = 1014.6 阈值（4058.4 = 3000 + 光锥白值生命）
        assert math.isclose(st.current_hp, 500.0 + white_hp("21038") * 0.15, rel_tol=1e-9), "立即回血 15%"
        assert "LC_21038_DMG_BOOST" in st.modifiers
        assert "LC_21038_CD" in st.modifiers, "触发锁在场"
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("21038") * 1.25 * Z, rel_tol=1e-9), "增伤 25%"
        hp_now = st.current_hp
        hp_down(eng, "w", 1200.0)   # 冷却期内再大损也不触发
        assert math.isclose(st.current_hp, hp_now), "CD 锁不重触发（不再回血）"
        assert st.modifiers["LC_21038_DMG_BOOST"].duration == 2, "增伤件未被重挂刷新"

    def test_drain_branch_and_below_threshold(self):
        eng = duel("21038")
        st = actor(eng, "w")
        hp_down(eng, "w", 500.0)    # 未达阈值
        assert "LC_21038_DMG_BOOST" not in st.modifiers
        st.current_hp = 500.0
        hp_down(eng, "w", 1100.0, reason="drain", source="w")   # 自身耗血支（>1014.6 阈值）
        assert math.isclose(st.current_hp, 500.0 + white_hp("21038") * 0.15, rel_tol=1e-9)

    def test_path_gate(self):
        eng = duel("21038", path="hunt")
        hp_down(eng, "w", 1200.0)
        assert "LC_21038_DMG_BOOST" not in mods(eng, "w")


class TestLC21042铭记于心:
    """常驻击破特攻 + 终结技暴击 2 回合."""

    def test_break_effect_and_ult_crit(self):
        eng = duel("21042")
        assert math.isclose(stats(eng, "w")["break_effect"], 0.28, rel_tol=1e-9)
        fire_ult(eng, "w")
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05 + 0.15, rel_tol=1e-9)
        assert mods(eng, "w")["LC_21042_CRIT_RATE_MOD"].duration == 2

    def test_path_gate(self):
        eng = duel("21042", path="hunt")
        assert math.isclose(stats(eng, "w")["break_effect"], 0.0), "常驻段被命途闸"
        fire_ult(eng, "w")
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05)


class TestLC21058往日的血:
    """常驻暴击率 + 战技/终结技类型桶增伤；普攻不吃."""

    def test_mechanism(self):
        eng = duel("21058")
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.17, rel_tol=1e-9)
        cz = crit_zone(0.17, 0.5)
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("21058") * 1.0 * 0.5 * 0.9 * cz, rel_tol=1e-9), (
            "普攻无类型桶")
        assert math.isclose(cast(eng, "w", "t_skill"), white_atk("21058") * 1.24 * 0.5 * 0.9 * cz, rel_tol=1e-9)
        assert math.isclose(fire_ult(eng, "w"), white_atk("21058") * 1.5 * 1.24 * 0.5 * 0.9 * cz, rel_tol=1e-9)

    def test_path_gate(self):
        eng = duel("21058", path="hunt")
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05)
        assert math.isclose(cast(eng, "w", "t_skill"), white_atk("21058") * 1.0 * Z, rel_tol=1e-9)


class TestLC22003忍事录:
    """常驻 hp_pct + 损血/回血触发暴伤 2 回合，每回合一次（owner_turn_start 锚锁）."""

    def test_hp_pct_and_trigger_lock(self):
        eng = duel("22003")
        st = actor(eng, "w")
        assert math.isclose(stats(eng, "w")["hp"], white_hp("22003") * 1.12, rel_tol=1e-9)
        hp_down(eng, "w", 1.0)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5 + 0.18, rel_tol=1e-9)
        assert "LC_22003_CD_LOCK" in st.modifiers
        st.modifiers["LC_22003_CRIT_DMG"].duration = 1   # 人为压旧——锁期内重触发会刷新回 2
        hp_down(eng, "w", 1.0)
        assert st.modifiers["LC_22003_CRIT_DMG"].duration == 1, "锁期内不重触发（未刷新时长）"

    def test_heal_branch_and_overflow_guard(self):
        eng = duel("22003")
        hp_up(eng, "w", 0.0)     # 满血溢出奶（amount=0）不算「回复生命值」
        assert "LC_22003_CRIT_DMG" not in mods(eng, "w")
        hp_up(eng, "w", 50.0)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5 + 0.18, rel_tol=1e-9)

    def test_path_gate(self):
        eng = duel("22003", path="hunt")
        assert math.isclose(stats(eng, "w")["hp"], white_hp("22003"), rel_tol=1e-9)
        hp_down(eng, "w", 1.0)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5)


# ---------------------------------------------------------------------------
# 5★
# ---------------------------------------------------------------------------

class TestLC23002无可取代:
    """常驻 atk_pct + 受击/击杀：按攻击力回血 + 增伤至下回合结束（每回合一次）."""

    def test_being_hit_branch(self):
        eng = duel("23002")
        st = actor(eng, "w")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("23002") * 1.24, rel_tol=1e-9)
        st.current_hp = 2000.0
        hit(eng, "w")
        assert math.isclose(st.current_hp, 2000.0 + white_atk("23002") * 1.24 * 0.08, rel_tol=1e-9), (
            "回复 = 有效攻击力 ×8%")
        assert "LC_23002_DMG_BUFF" in st.modifiers
        assert "LC_23002_TRIGGER_LOCK" in st.modifiers
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("23002") * 1.24 * 1.24 * Z, rel_tol=1e-9)
        hp_now = st.current_hp
        hit(eng, "w")
        assert math.isclose(st.current_hp, hp_now), "每回合一次锁"

    def test_on_kill_branch(self):
        eng = duel("23002")
        st = actor(eng, "w")
        st.current_hp = 2000.0
        eng.state.actors["e1"].current_hp = 1.0
        cast(eng, "w", "t_basic")
        assert not eng.state.actors["e1"].alive
        assert math.isclose(st.current_hp, 2000.0 + white_atk("23002") * 1.24 * 0.08, rel_tol=1e-9)
        assert "LC_23002_DMG_BUFF" in st.modifiers

    def test_path_gate(self):
        eng = duel("23002", path="hunt")
        st = actor(eng, "w")
        st.current_hp = 2000.0
        hit(eng, "w")
        assert math.isclose(st.current_hp, 2000.0)
        assert "LC_23002_DMG_BUFF" not in st.modifiers


class TestLC23009彼岸:
    """常驻暴击+生命；受击/耗血增伤，施放攻击后解除."""

    def test_hit_then_attack_releases(self):
        eng = duel("23009")
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.23, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["hp"], white_hp("23009") * 1.18, rel_tol=1e-9)
        hit(eng, "w")
        assert "LC_23009_UNREACHABLE_DMG" in mods(eng, "w")
        assert math.isclose(cast(eng, "w", "t_basic"),
                            white_atk("23009") * 1.24 * 0.5 * 0.9 * crit_zone(0.23, 0.5), rel_tol=1e-9)
        assert "LC_23009_UNREACHABLE_DMG" not in mods(eng, "w"), "攻击后解除"

    def test_drain_branch_and_hit_reason_guard(self):
        eng = duel("23009")
        hp_down(eng, "w", 100.0, reason="hit")   # 受击的 hp_decrease 不重复承载（after_being_hit 支）
        assert "LC_23009_UNREACHABLE_DMG" not in mods(eng, "w")
        hp_down(eng, "w", 100.0, reason="drain", source="w")
        assert "LC_23009_UNREACHABLE_DMG" in mods(eng, "w")

    def test_path_gate(self):
        eng = duel("23009", path="hunt")
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05)
        hit(eng, "w")
        assert "LC_23009_UNREACHABLE_DMG" not in mods(eng, "w")


class TestLC23014此身为剑:
    """队友受击/耗血叠月蚀（上限 3），每层增伤下次攻击；满层额外无视防御；攻击后解除."""

    def test_stacks_and_release(self):
        eng = duel("23014", with_ally=True)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5 + 0.2, rel_tol=1e-9)
        hit(eng, "ally")
        assert mods(eng, "w")["LC_23014_ECLIPSE"].stacks == 1
        assert math.isclose(cast(eng, "w", "t_basic"),
                            white_atk("23014") * 1.14 * 0.5 * 0.9 * crit_zone(0.05, 0.7), rel_tol=1e-9)
        assert "LC_23014_ECLIPSE" not in mods(eng, "w"), "攻击后解除"

    def test_full_stacks_def_pen(self):
        eng = duel("23014", with_ally=True)
        for _ in range(3):
            hit(eng, "ally")
        assert mods(eng, "w")["LC_23014_ECLIPSE"].stacks == 3
        assert math.isclose(stats(eng, "w")["def_pen"], 0.12, rel_tol=1e-9), "满层无视防御闸开"
        def_multi = 1000 / (1000 * 0.88 + 1000)
        assert math.isclose(cast(eng, "w", "t_basic"),
                            white_atk("23014") * (1 + 3 * 0.14) * def_multi * 0.9 * crit_zone(0.05, 0.7),
                            rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["def_pen"], 0.0), "攻击后月蚀摘→闸自动关"

    def test_wearer_hit_no_stack_and_cap(self):
        eng = duel("23014", with_ally=True)
        hit(eng, "w")
        assert "LC_23014_ECLIPSE" not in mods(eng, "w"), "装备者自身受击不叠"
        for _ in range(4):
            hit(eng, "ally")
        assert mods(eng, "w")["LC_23014_ECLIPSE"].stacks == 3, "3 层封顶"

    def test_ally_drain_branch(self):
        eng = duel("23014", with_ally=True)
        hp_down(eng, "ally", 100.0, reason="drain", source="ally")
        assert mods(eng, "w")["LC_23014_ECLIPSE"].stacks == 1, "队友耗血叠层"

    def test_path_gate(self):
        eng = duel("23014", path="hunt", with_ally=True)
        hit(eng, "ally")
        assert "LC_23014_ECLIPSE" not in mods(eng, "w")


class TestLC23015比阳光更明亮:
    """常驻暴击 + 普攻叠龙吟（上限 2，持续 2 回合）：每层 atk_pct + energy_regen."""

    def test_dragons_call_stacking(self):
        eng = duel("23015")
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.23, rel_tol=1e-9)
        cz = crit_zone(0.23, 0.5)
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("23015") * 0.5 * 0.9 * cz, rel_tol=1e-9), (
            "首击无层（on_action 事后叠）")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("23015") * 1.18, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.06, rel_tol=1e-9), (
            "面板 ERR = 基础 1.0 + 0.06（总倍率口径，mechanics 05 §5.3）")
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("23015") * 1.18 * 0.5 * 0.9 * cz, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["atk"], white_atk("23015") * 1.36, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.12, rel_tol=1e-9)
        cast(eng, "w", "t_basic")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("23015") * 1.36, rel_tol=1e-9), "2 层封顶"

    def test_path_gate(self):
        eng = duel("23015", path="hunt")
        cast(eng, "w", "t_basic")
        assert "LC_23015_DRAGONS_CALL" not in mods(eng, "w")


class TestLC23025梦归何处:
    """常驻击破特攻；击破伤害 → 溃败（减速面板件 + 击破易伤 scoped 件）2 回合."""

    def test_break_effect_and_routed(self):
        eng = duel("23025")
        assert math.isclose(stats(eng, "w")["break_effect"], 0.6, rel_tol=1e-9)
        e1 = eng.state.actors["e1"]
        e1.toughness = 5.0
        hp0 = e1.current_hp
        dealt = cast(eng, "w", "t_basic")
        assert e1.broken, "击破成立"
        assert math.isclose(stats(eng, "e1")["spd"], 80.0, rel_tol=1e-9), "减速 20%（白值口径）"
        assert math.isclose(stats(eng, "e1")["vulnerability"], 0.0), (
            "scoped 易伤不进面板（hit_condition 命中域件）")
        assert e1.modifiers["LC_23025_ROUTED_SPD"].duration == 2
        assert "LC_23025_ROUTED_VULN" in e1.modifiers
        # 击破伤害手算：火 scaling 2.0×(0.5+100/40)×3767.5533×BE1.6×防 0.5×抗 1.0×易伤 1.24
        # （on_break 发射在 break_damage 结算前——首破即吃到溃败易伤口径）；
        # 击破那击本身结算时目标尚未击破（先伤害后削韧——_execute_action 序），base_universal=0.9
        break_dmg = 3767.5533 * 2.0 * 3.0 * 1.6 * 0.5 * 1.24
        basic_dmg = white_atk("23025") * Z
        assert math.isclose(dealt, basic_dmg + break_dmg, rel_tol=1e-9), (
            "普攻伤害 + 击破伤害（含溃败易伤 ×1.24）")
        assert hp0 - e1.current_hp == dealt

    def test_path_gate(self):
        eng = duel("23025", path="hunt")
        assert math.isclose(stats(eng, "w")["break_effect"], 0.0)
        e1 = eng.state.actors["e1"]
        e1.toughness = 5.0
        cast(eng, "w", "t_basic")
        assert "LC_23025_ROUTED_VULN" not in e1.modifiers


class TestLC23030落日时起舞:
    """常驻暴伤 + 嘲讽 +500%（aggro_boost 池）；终结技叠火舞（上限 2）追加攻击增伤."""

    def test_panel_and_firedance(self):
        eng = duel("23030")
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5 + 0.36, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["taunt_eff"], 100.0 * 6.0, rel_tol=1e-9), (
            "inline 白板基础嘲讽 100×(1+5)——mechanics 10 +500% 登记口径")
        cz = crit_zone(0.05, 0.86)
        fire_ult(eng, "w")
        assert mods(eng, "w")["LC_23030_FIREDANCE"].stacks == 1
        assert math.isclose(cast(eng, "w", "t_fua"), white_atk("23030") * 1.36 * 0.5 * 0.9 * cz, rel_tol=1e-9)
        fire_ult(eng, "w")
        assert mods(eng, "w")["LC_23030_FIREDANCE"].stacks == 2
        assert math.isclose(cast(eng, "w", "t_fua"), white_atk("23030") * 1.72 * 0.5 * 0.9 * cz, rel_tol=1e-9)
        fire_ult(eng, "w")
        assert mods(eng, "w")["LC_23030_FIREDANCE"].stacks == 2, "2 层封顶"
        eng.state.actors["e1"].broken = False   # 前三连削韧已破——复位旗标隔离「火舞不吃普攻」断言
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("23030") * 1.0 * 0.5 * 0.9 * cz, rel_tol=1e-9), (
            "火舞只命中追加攻击桶")

    def test_path_gate(self):
        eng = duel("23030", path="hunt")
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5)
        assert math.isclose(stats(eng, "w")["taunt_eff"], 100.0, rel_tol=1e-9), (
            "命途不匹配无嘲讽加成（白板基础 100）")
        fire_ult(eng, "w")
        assert "LC_23030_FIREDANCE" not in mods(eng, "w")


class TestLC23039血火燃烧:
    """常驻生命+受疗；战技/终结技耗血 6%（floor 1）且该次攻击增伤（hit_condition 类型闸）."""

    def test_skill_drain_and_scoped_boost(self):
        eng = duel("23039")
        st = actor(eng, "w")
        assert math.isclose(stats(eng, "w")["hp"], white_hp("23039") * 1.18, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["incoming_heal"], 0.2, rel_tol=1e-9)
        hp0 = st.current_hp
        assert math.isclose(cast(eng, "w", "t_skill"), white_atk("23039") * 1.3 * Z, rel_tol=1e-9)
        assert math.isclose(hp0 - st.current_hp, white_hp("23039") * 1.18 * 0.06, rel_tol=1e-9), (
            "耗血 = 有效生命上限 ×6%")
        hp1 = st.current_hp
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("23039") * 1.0 * Z, rel_tol=1e-9), (
            "普攻不吃 hit_condition 闸")
        assert math.isclose(st.current_hp, hp1), "普攻不耗血"

    def test_extra_boost_threshold(self):
        eng = duel("23039", hp=6000)   # (6000+1276.08)×1.18×0.06 = 515.1 > 500 → 附加段挂载
        assert "LC_23039_DMG_BONUS" in mods(eng, "w")
        assert math.isclose(cast(eng, "w", "t_skill"), white_atk("23039") * 1.6 * Z, rel_tol=1e-9), (
            "主 30% + 附加 30%（hit_condition 双件同闸加算）")

    def test_drain_floor_one(self):
        eng = duel("23039")
        st = actor(eng, "w")
        st.current_hp = 100.0
        cast(eng, "w", "t_skill")
        assert math.isclose(st.current_hp, 1.0), "当前生命不足最多降至 1 点"

    def test_path_gate(self):
        eng = duel("23039", path="hunt")
        st = actor(eng, "w")
        assert math.isclose(stats(eng, "w")["hp"], white_hp("23039"), rel_tol=1e-9)
        hp0 = st.current_hp
        assert math.isclose(cast(eng, "w", "t_skill"), white_atk("23039") * 1.0 * Z, rel_tol=1e-9)
        assert math.isclose(st.current_hp, hp0), "命途不匹配不耗血"


class TestLC23044黎明燃烧:
    """基础速度 + 无视防御常驻；终结技得烈阳（下回合开始移除）增伤."""

    def test_spd_def_pen_and_blazing_sun(self):
        eng = duel("23044")
        assert math.isclose(stats(eng, "w")["spd"], 112.0, rel_tol=1e-9)
        def_multi = 1000 / (1000 * 0.82 + 1000)
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("23044") * def_multi * 0.9 * 1.025, rel_tol=1e-9)
        fire_ult(eng, "w")
        assert "LC_23044_BLAZING_SUN" in mods(eng, "w")
        assert math.isclose(cast(eng, "w", "t_basic"),
                            white_atk("23044") * 1.6 * def_multi * 0.9 * 1.025, rel_tol=1e-9), "烈阳增伤 60%"
        eng._modifiers._tick_modifiers(actor(eng, "w"), "owner_turn_start")   # 回合开始走字
        assert "LC_23044_BLAZING_SUN" not in mods(eng, "w"), "回合开始时移除"
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("23044") * def_multi * 0.9 * 1.025, rel_tol=1e-9)

    def test_path_gate(self):
        eng = duel("23044", path="hunt")
        assert math.isclose(stats(eng, "w")["spd"], 100.0)
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("23044") * 0.5 * 0.9 * 1.025, rel_tol=1e-9)
        fire_ult(eng, "w")
        assert "LC_23044_BLAZING_SUN" not in mods(eng, "w")


class TestLC23045加冕:
    """常驻暴伤；终结技加攻（其一）+ 能量上限≥300 闸：固定回能 10%（ERR 豁免）+ 加攻（其二）."""

    def test_low_max_energy_branch(self):
        eng = duel("23045")   # max_energy 100 < 300
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5 + 0.36, rel_tol=1e-9)
        fire_ult(eng, "w")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("23045") * 1.4, rel_tol=1e-9), "只有其一"
        assert "LC_23045_ATK_SECOND" not in mods(eng, "w")
        assert math.isclose(actor(eng, "w").current_energy, 5.0), "无固定回能支（仅终结技释放本身回 5）"

    def test_high_max_energy_branch(self):
        eng = duel("23045", max_energy=300)
        fire_ult(eng, "w")
        assert math.isclose(actor(eng, "w").current_energy, 300 * 0.1 + 5.0, rel_tol=1e-9), (
            "固定恢复能量上限 10%（§5.3 具名豁免，不吃 ERR）+ 终结技释放本身回 5")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("23045") * 1.8, rel_tol=1e-9), "其一 40% + 其二 40%"

    def test_path_gate(self):
        eng = duel("23045", path="hunt", max_energy=300)
        fire_ult(eng, "w")
        assert "LC_23045_ATK_FIRST" not in mods(eng, "w")
        assert math.isclose(actor(eng, "w").current_energy, 5.0)


class TestLC23062所见即我:
    """常驻攻击+能量恢复效率；终结技增伤按能量上限烘焙（0.2%/点封顶 72%）；王之娱乐全队暴伤."""

    def test_panel_ult_boost_and_kings_entertainment(self):
        eng = duel("23062", with_ally=True)
        assert math.isclose(stats(eng, "w")["atk"], white_atk("23062") * 1.18, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.1, rel_tol=1e-9), "基础 1.0 + 0.1"
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5 + 0.24, rel_tol=1e-9), "进战即持王之娱乐"
        assert math.isclose(stats(eng, "ally")["crit_dmg"], 0.5 + 0.24, rel_tol=1e-9), (
            "effect_scope: team 全队辐射")
        cz = crit_zone(0.05, 0.74)
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("23062") * 1.18 * 0.5 * 0.9 * cz, rel_tol=1e-9), (
            "普攻不吃终结技桶")
        assert math.isclose(fire_ult(eng, "w"),
                            white_atk("23062") * 1.18 * 1.5 * 1.2 * 0.5 * 0.9 * cz, rel_tol=1e-9), (
            "min(100×0.2%, 72%) = +20% 终结技伤害")
        assert mods(eng, "w")["LC_23062_KINGS_ENTERTAINMENT"].duration == 3

    def test_superimposition_s5(self):
        eng = duel("23062", superimposition=5)
        cz = crit_zone(0.05, 0.98)   # 暴伤 0.5 + S5 王之娱乐 0.48
        assert math.isclose(fire_ult(eng, "w"),
                            white_atk("23062") * 1.3 * 1.5 * 1.4 * 0.5 * 0.9 * cz, rel_tol=1e-9), (
            "S5：攻击 30%、min(100×0.4%, 144%) = +40%")

    def test_path_gate(self):
        eng = duel("23062", path="hunt", with_ally=True)
        assert math.isclose(stats(eng, "w")["atk"], white_atk("23062"), rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5)
        assert math.isclose(stats(eng, "ally")["crit_dmg"], 0.5), "光环同闸"
        assert math.isclose(fire_ult(eng, "w"), white_atk("23062") * 1.5 * 1.0 * Z, rel_tol=1e-9)


class TestLC24000星神陨落:
    """施放攻击叠攻击层（上限 4，战斗常驻）；击破弱点后增伤 2 回合."""

    def test_attack_stacks_cap4(self):
        eng = duel("24000")
        assert math.isclose(cast(eng, "w", "t_basic"), white_atk("24000") * 1.0 * Z, rel_tol=1e-9), "首击无层"
        for expect_pct in (1.08, 1.16, 1.24, 1.32):
            assert math.isclose(stats(eng, "w")["atk"], white_atk("24000") * expect_pct, rel_tol=1e-9)
            cast(eng, "w", "t_basic")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("24000") * 1.32, rel_tol=1e-9), "4 层封顶"
        cast(eng, "w", "t_fua")
        assert math.isclose(stats(eng, "w")["atk"], white_atk("24000") * 1.32, rel_tol=1e-9), (
            "追加计入「施放攻击」（社区口径；已 4 层封顶不变）")

    def test_break_dmg_bonus(self):
        eng = duel("24000")
        e1 = eng.state.actors["e1"]
        e1.toughness = 5.0
        cast(eng, "w", "t_basic")   # 击破 + 第 1 层
        assert mods(eng, "w")["LC_24000_DMG_BONUS"].duration == 2
        assert math.isclose(cast(eng, "w", "t_basic"),
                            white_atk("24000") * 1.08 * 1.12 * 0.5 * 1.0 * 1.025, rel_tol=1e-9), (
            "1 层攻击 + 击破增伤 12%；目标已击破 base_universal=1.0（不再 0.9）")

    def test_path_gate(self):
        eng = duel("24000", path="hunt")
        cast(eng, "w", "t_basic")
        assert "LC_24000_ATK_STACK" not in mods(eng, "w")
        e1 = eng.state.actors["e1"]
        e1.toughness = 5.0
        cast(eng, "w", "t_basic")
        assert "LC_24000_DMG_BONUS" not in mods(eng, "w")
