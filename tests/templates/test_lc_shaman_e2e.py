"""同谐光锥族 e2e（20 件）：白值三围 + 机制行为手算对轴 + 命途门控 + 叠影差分。

覆盖 20005/20012/20019/21004/21011/21018/21025/21032/21036/21046/21056/
22002/22005/23003/23019/23021/23026/23034/23038/23048 同谐光锥；口径常数见
`tests/_kit.py`。
"""
from __future__ import annotations

import math

import pytest

from hsr_nous.sim_schema.action import Action
from tests._kit import (Z, action, cast, emit, energy, fire_ult, hp, make_engine, mods,
                        remaining, stage, stats, team, wearer)
from tests._lc_white import FAMILIES, white
#: 装备者攻击白值派生锚（成员底攻 1000 + 光锥攻击白值）——攻击类面板/伤害期望共用取数点
ATK = {lc: 1000.0 + white(lc)[1] for lc in FAMILIES["shaman"]}


# ---------------------------------------------------------------------------
# 本族行动与对局构造
# ---------------------------------------------------------------------------

#: 显式不回能的行动变体——能量断言隔离行动回能
BASIC = action("basic", energy_gain=0)
BASIC_SP = action("basic", action_id="t_basic_sp", name="普攻·产点", energy_gain=0,
                  skill_point_gain=1)
BASIC_ICE = action("basic", action_id="t_basic_i", name="普攻·冰", energy_gain=0,
                   damage_type="ice")
SKILL = action("skill", energy_gain=0, skill_point_cost=1)
ULT = action("ultimate", toughness_dmg=20)
ULT_ALLY = action("ultimate", action_id="t_ult_a", name="终结技·辅", target_type="ally_single",
                  damage_type=None, scaling=[], toughness_dmg=0)
FUA = action("follow_up", energy_gain=0, toughness_dmg=0)
SKILL_ALLY = action("skill", action_id="t_skill_a", name="战技·辅", target_type="ally_single",
                    skill_point_cost=1, energy_gain=0, damage_type=None, scaling=[],
                    toughness_dmg=0)


def lc_engine(lc_id, *, superimposition=1, path="harmony", actions=(BASIC,), extra=(),
              initial_sp=3, stats=None):
    """本族对局引擎：inline 装备员 + 可选队友 + 单假人（fixed_av 1500）。"""
    member = wearer(lc_id, sup=superimposition, path=path, element="fire",
                    actions=actions, stats=stats)
    return make_engine(team(member, *extra), stage(), initial_sp=initial_sp)


def ally_member(aid="a", *, path="harmony", actions=(BASIC,)):
    """本族队友：火属性、同谐缺省、不带光锥。"""
    return wearer(None, actor_id=aid, path=path, element="fire", actions=actions)


#: 敌方打击（物理普攻——energy_grant 默认 0 不污染受击回能断言；单成员队恒命中装备员）
ENEMY_HIT = Action(action_id="e_hit", name="敌击", action_type="basic",
                   target_type="single", damage_type="physical",
                   scaling=[{"atk": 1.0}], toughness_dmg=0)


def enemy_hit(eng, times=1):
    """手动执行敌方普攻（单成员队恒命中装备员）。"""
    for _ in range(times):
        eng._execute_action(eng.state.actors["e1"], ENEMY_HIT)


def lc_modifiers(eng):
    """全队持有的 LC_ 前缀 modifier（命途不匹配阴性断言用）。"""
    return [m for aid in eng.state.actors for m in mods(eng, aid) if m.startswith("LC_")]


# ---------------------------------------------------------------------------
# 20005 齐颂：进战我方全体攻击 +8%（同类不重复）
# ---------------------------------------------------------------------------

class TestLC20005:
    def test_team_atk_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("20005", extra=(ally,))
        assert stats(eng)["atk"] == pytest.approx(ATK["20005"] * 1.08)   # 装备者 1317.52×1.08
        assert stats(eng, "a2")["atk"] == pytest.approx(1000 * 1.08)   # 全队光环

    def test_team_atk_s5(self):
        eng = lc_engine("20005", superimposition=5)
        assert stats(eng)["atk"] == pytest.approx(ATK["20005"] * 1.12)


# ---------------------------------------------------------------------------
# 20012 轮契：施放攻击/受击后额外回 4 能（单回合一次）
# ---------------------------------------------------------------------------

class TestLC20012:
    def test_energy_on_action_once_per_turn_s1(self):
        eng = lc_engine("20012")
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(4.0)      # S1 +4
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(4.0)      # 单回合闸：同回合不再触发
        emit(eng, "on_turn_end", actor="e1")                            # 任一目标回合结束清闸
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(8.0)      # 新回合可再触发

    def test_energy_on_being_hit_s1(self):
        eng = lc_engine("20012")
        enemy_hit(eng)
        assert energy(eng) == pytest.approx(4.0)      # 受击 +4
        enemy_hit(eng)
        assert energy(eng) == pytest.approx(4.0)      # 同回合不再触发
        emit(eng, "on_turn_end", actor="e1")
        enemy_hit(eng)
        assert energy(eng) == pytest.approx(8.0)

    def test_energy_s5(self):
        eng = lc_engine("20012", superimposition=5)
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(8.0)      # S5 +8


# ---------------------------------------------------------------------------
# 20019 调和：进战我方全体速度 +12（1 回合）
# ---------------------------------------------------------------------------

class TestLC20019:
    def test_team_spd_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("20019", extra=(ally,))
        assert stats(eng)["spd"] == pytest.approx(112.0)       # 平速 +12
        assert stats(eng, "a2")["spd"] == pytest.approx(112.0)
        m = eng.state.actors["w"].modifiers["LC_20019_MEDIATION_SPD"]
        assert m.duration == 1                                   # 持续 1 回合（#2 恒 1）

    def test_team_spd_s5(self):
        eng = lc_engine("20019", superimposition=5)
        assert stats(eng)["spd"] == pytest.approx(120.0)


# ---------------------------------------------------------------------------
# 21004 记忆中的模样：击破 +28% + 施放攻击后额外回 4 能（单回合一次）
# ---------------------------------------------------------------------------

class TestLC21004:
    def test_break_and_energy_s1(self):
        eng = lc_engine("21004")
        assert stats(eng)["break_effect"] == pytest.approx(0.28)
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(4.0)
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(4.0)      # 单回合锁
        emit(eng, "on_turn_end", actor="w")
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(8.0)

    def test_break_and_energy_s5(self):
        eng = lc_engine("21004", superimposition=5)
        assert stats(eng)["break_effect"] == pytest.approx(0.56)
        cast(eng, "w", "t_basic")
        assert energy(eng) == pytest.approx(8.0)      # S5 +8


# ---------------------------------------------------------------------------
# 21011 与行星相会：与装备者同属性的我方目标伤害 +12%
# ---------------------------------------------------------------------------

class TestLC21011:
    def _team(self):
        return (wearer(None, actor_id="a2", element="fire", actions=(BASIC,)),
                wearer(None, actor_id="a3", element="ice", actions=(BASIC_ICE,)))
    def test_element_match_s1(self):
        eng = lc_engine("21011", extra=self._team())
        assert "LC_21011_ELEM_DMG" in eng.state.actors["w"].modifiers     # 同属性装备者
        assert "LC_21011_ELEM_DMG" in eng.state.actors["a2"].modifiers    # 同属性队友
        assert "LC_21011_ELEM_DMG" not in eng.state.actors["a3"].modifiers  # 冰属性队友无
        # 装备者火普攻 = 1423.36 × 1.12 × 0.5 × 0.9 × 1.025
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(ATK["21011"] * 1.12 * Z)
        # 冰队友冰普攻不吃 = 1000 × 0.5 × 0.9 × 1.025
        before = hp(eng, "e1")
        cast(eng, "a3", "t_basic_i")
        assert before - hp(eng, "e1") == pytest.approx(1000 * 1.0 * Z)

    def test_element_match_s5(self):
        eng = lc_engine("21011", superimposition=5, extra=self._team())
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(ATK["21011"] * 1.24 * Z)


# ---------------------------------------------------------------------------
# 21018 舞！舞！舞！：装备者开大后我方全体行动提前 16%
# ---------------------------------------------------------------------------

class TestLC21018:
    def test_advance_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("21018", actions=(ULT,), extra=(ally,))
        assert remaining(eng) == pytest.approx(10000.0)
        fire_ult(eng, "w", "t_ult")
        assert remaining(eng) == pytest.approx(8400.0)          # 装备者 -16%
        assert remaining(eng, "a2") == pytest.approx(8400.0)    # 全队 -16%

    def test_advance_s5(self):
        eng = lc_engine("21018", superimposition=5, actions=(ULT,))
        fire_ult(eng, "w", "t_ult")
        assert remaining(eng) == pytest.approx(7600.0)          # S5 -24%


# ---------------------------------------------------------------------------
# 21032 镂月裁云之意：随机三选一【random_pick 原语未落地】
# ---------------------------------------------------------------------------

class TestLC21032:
    def test_pending_no_hooks_no_mods(self):
        # 随机三选一缺 random_pick 原语（05_effects §5.2 未实现）——不硬凑：
        # 无 hook 注册、无任何 modifier
        eng = lc_engine("21032")
        assert not eng._compiled_hooks
        assert not lc_modifiers(eng)
        cast(eng, "w", "t_basic")
        assert not lc_modifiers(eng)


# ---------------------------------------------------------------------------
# 21036 美梦小镇大冒险：童心——最新使用类型技能伤害 +12%（换型覆盖）
# ---------------------------------------------------------------------------

class TestLC21036:
    def test_childlike_swap_s1(self):
        eng = lc_engine("21036", actions=(BASIC, ULT))
        cast(eng, "w", "t_basic")      # 触发型行动本身不吃（on_action 结算后挂）
        assert stats(eng)["dmg_bonus"].get("basic_dmg_boost", 0.0) == pytest.approx(0.12)
        assert "LC_21036_CHILDLIKE_ULT" not in eng.state.actors["w"].modifiers
        # 童心·普攻期间：普攻 = 1423.36 × 1.12 × 0.5 × 0.9 × 1.025
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(ATK["21036"] * 1.12 * Z)
        # 换型：开大 → 童心·终结技覆盖，普攻桶摘除
        fire_ult(eng, "w", "t_ult")
        assert stats(eng)["dmg_bonus"].get("basic_dmg_boost", 0.0) == pytest.approx(0.0)
        assert stats(eng)["dmg_bonus"].get("ultimate_dmg_boost", 0.0) == pytest.approx(0.12)
        assert "LC_21036_CHILDLIKE_BASIC" not in eng.state.actors["w"].modifiers
        # 童心·终结技期间：终结技 = 1423.36 × 1.12 × 0.5 × 0.9 × 1.025
        before = hp(eng, "e1")
        fire_ult(eng, "w", "t_ult")
        assert before - hp(eng, "e1") == pytest.approx(ATK["21036"] * 1.12 * Z)

    def test_childlike_s5(self):
        eng = lc_engine("21036", superimposition=5)
        cast(eng, "w", "t_basic")
        assert stats(eng)["dmg_bonus"].get("basic_dmg_boost", 0.0) == pytest.approx(0.20)


# ---------------------------------------------------------------------------
# 21046 芳华待灼：装备者攻击 +16%；≥2 名同命途角色暴伤 +16%（任意相同命途）
# ---------------------------------------------------------------------------

class TestLC21046:
    def test_shared_path_s1(self):
        a2 = wearer(None, actor_id="a2", path="harmony", actions=(BASIC,))
        a3 = wearer(None, actor_id="a3", path="destruction", actions=(BASIC,))
        eng = lc_engine("21046", extra=(a2, a3))
        assert stats(eng)["atk"] == pytest.approx(ATK["21046"] * 1.16)      # 装备者攻击被动
        assert stats(eng)["crit_dmg"] == pytest.approx(0.5 + 0.16)     # 同谐 2 人互享
        assert stats(eng, "a2")["crit_dmg"] == pytest.approx(0.5 + 0.16)
        assert stats(eng, "a3")["crit_dmg"] == pytest.approx(0.5)      # 独命途无

    def test_no_shared_path(self):
        a2 = wearer(None, actor_id="a2", path="destruction", actions=(BASIC,))
        a3 = wearer(None, actor_id="a3", path="nihility", actions=(BASIC,))
        eng = lc_engine("21046", extra=(a2, a3))
        assert stats(eng)["atk"] == pytest.approx(ATK["21046"] * 1.16)      # 攻击被动不受编队影响
        assert stats(eng)["crit_dmg"] == pytest.approx(0.5)            # 无相同命途对
        assert stats(eng, "a2")["crit_dmg"] == pytest.approx(0.5)

    def test_shared_path_s5(self):
        a2 = wearer(None, actor_id="a2", path="harmony", actions=(BASIC,))
        eng = lc_engine("21046", superimposition=5, extra=(a2,))
        assert stats(eng)["atk"] == pytest.approx(ATK["21046"] * 1.32)
        assert stats(eng, "a2")["crit_dmg"] == pytest.approx(0.5 + 0.32)


# ---------------------------------------------------------------------------
# 21056 追逐风的时候：进战我方全体击破伤害 +16%
# ---------------------------------------------------------------------------

class TestLC21056:
    def test_break_boost_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("21056", extra=(ally,))
        assert stats(eng)["dmg_bonus"]["break_dmg_boost"] == pytest.approx(0.16)
        assert stats(eng, "a2")["dmg_bonus"]["break_dmg_boost"] == pytest.approx(0.16)

    def test_break_boost_s5(self):
        eng = lc_engine("21056", superimposition=5)
        assert stats(eng)["dmg_bonus"]["break_dmg_boost"] == pytest.approx(0.24)


# ---------------------------------------------------------------------------
# 22002 为了明日的旅途：装备者攻击 +16%；开大后增伤 +18%（1 回合）
# ---------------------------------------------------------------------------

class TestLC22002:
    def test_atk_and_ult_dmg_s1(self):
        eng = lc_engine("22002", actions=(BASIC, ULT))
        assert stats(eng)["atk"] == pytest.approx(ATK["22002"] * 1.16)
        fire_ult(eng, "w", "t_ult")       # 触发型终结技本身不吃（on_ultimate 结算后挂）
        m = eng.state.actors["w"].modifiers["LC_22002_DMG_BOOST"]
        assert m.stat_effects["all_dmg"] == pytest.approx(0.18)
        assert m.duration == 1
        # 增伤期间普攻 = 1476.28×1.16 × 1.18 × 0.5 × 0.9 × 1.025
        before = hp(eng, "e1")
        cast(eng, "w", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(ATK["22002"] * 1.16 * 1.18 * Z)

    def test_ult_dmg_s5(self):
        eng = lc_engine("22002", superimposition=5, actions=(BASIC, ULT))
        assert stats(eng)["atk"] == pytest.approx(ATK["22002"] * 1.32)
        fire_ult(eng, "w", "t_ult")
        m = eng.state.actors["w"].modifiers["LC_22002_DMG_BOOST"]
        assert m.stat_effects["all_dmg"] == pytest.approx(0.30)


# ---------------------------------------------------------------------------
# 22005 永远的迷境饭：装备者攻击 +16%；战技后攻击 +8%/层（至多 3 层）
# ---------------------------------------------------------------------------

class TestLC22005:
    def test_skill_stacks_s1(self):
        eng = lc_engine("22005", actions=(SKILL,))
        assert stats(eng)["atk"] == pytest.approx(ATK["22005"] * 1.16)          # 0 层
        cast(eng, "w", "t_skill")
        assert stats(eng)["atk"] == pytest.approx(ATK["22005"] * (1.16 + 0.08))  # 1 层
        cast(eng, "w", "t_skill")
        assert stats(eng)["atk"] == pytest.approx(ATK["22005"] * (1.16 + 0.16))  # 2 层
        cast(eng, "w", "t_skill")
        assert stats(eng)["atk"] == pytest.approx(ATK["22005"] * (1.16 + 0.24))  # 3 层
        m = eng.state.actors["w"].modifiers["LC_22005_SKILL_ATK"]
        assert m.stacks == 3
        cast(eng, "w", "t_skill")
        assert stats(eng)["atk"] == pytest.approx(ATK["22005"] * (1.16 + 0.24))  # 上限 3 层

    def test_skill_stacks_s5(self):
        eng = lc_engine("22005", superimposition=5, actions=(SKILL,))
        for _ in range(3):
            cast(eng, "w", "t_skill")
        assert stats(eng)["atk"] == pytest.approx(ATK["22005"] * (1.32 + 0.48))  # S5 每层 +0.16


# ---------------------------------------------------------------------------
# 23003 但战斗还未结束：ERR +10%；对友开大每 2 次产 1 点；战技后下个行动队友增伤 30%
# ---------------------------------------------------------------------------

class TestLC23003:
    def test_energy_regen_s1(self):
        eng = lc_engine("23003")
        assert stats(eng)["energy_regen"] == pytest.approx(1.10)

    def test_sp_every_two_ally_ults_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("23003", actions=(ULT_ALLY,), extra=(ally,))
        fire_ult(eng, "w", "t_ult_a", target="a2")
        assert eng.state.skill_points == 3                      # 第 1 次不产
        assert eng.state.actors["w"].modifiers["LC_23003_ULT_COUNT"].stacks == 1
        fire_ult(eng, "w", "t_ult_a", target="a2")
        assert eng.state.skill_points == 4                      # 第 2 次产 1 点
        assert "LC_23003_ULT_COUNT" not in eng.state.actors["w"].modifiers
        fire_ult(eng, "w", "t_ult_a", target="a2")
        assert eng.state.skill_points == 4                      # 第 3 次重新计数
        fire_ult(eng, "w", "t_ult_a", target="a2")
        assert eng.state.skill_points == 5                      # 第 4 次再产

    def test_enemy_target_ult_not_counted(self):
        eng = lc_engine("23003", actions=(ULT,))
        fire_ult(eng, "w", "t_ult")                                               # 对敌开大不触发「对我方目标」
        assert "LC_23003_ULT_COUNT" not in eng.state.actors["w"].modifiers
        assert eng.state.skill_points == 3

    def test_skill_next_ally_dmg_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("23003", actions=(SKILL,), extra=(ally,))
        cast(eng, "w", "t_skill")
        assert "LC_23003_SKILL_MARK" in eng.state.actors["w"].modifiers
        emit(eng, "on_turn_start", actor="a2")                                   # 下一个行动的队友
        m = eng.state.actors["a2"].modifiers["LC_23003_DMG_BOOST"]
        assert m.stat_effects["all_dmg"] == pytest.approx(0.30)
        assert m.duration == 1
        assert "LC_23003_SKILL_MARK" not in eng.state.actors["w"].modifiers
        # 增伤期间队友普攻 = 1000 × 1.30 × 0.5 × 0.9 × 1.025
        before = hp(eng, "e1")
        cast(eng, "a2", "t_basic")
        assert before - hp(eng, "e1") == pytest.approx(1000 * 1.30 * Z)

    def test_skill_mark_not_consumed_by_self_turn(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("23003", actions=(SKILL,), extra=(ally,))
        cast(eng, "w", "t_skill")
        emit(eng, "on_turn_start", actor="w")                                    # 装备者自身回合不消耗
        assert "LC_23003_SKILL_MARK" in eng.state.actors["w"].modifiers
        assert "LC_23003_DMG_BOOST" not in eng.state.actors["w"].modifiers

    def test_skill_next_ally_dmg_s5(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("23003", superimposition=5, actions=(SKILL,), extra=(ally,))
        cast(eng, "w", "t_skill")
        emit(eng, "on_turn_start", actor="a2")
        m = eng.state.actors["a2"].modifiers["LC_23003_DMG_BOOST"]
        assert m.stat_effects["all_dmg"] == pytest.approx(0.50)
        assert stats(eng)["energy_regen"] == pytest.approx(1.18)


# ---------------------------------------------------------------------------
# 23019 镜中故我：击破 +60%；开大全队增伤 24%（3 回合）+击破≥150% 产点；
# 每波次开始全队回 10 能（ERR 豁免）
# ---------------------------------------------------------------------------

class TestLC23019:
    def test_break_and_first_wave_energy_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,),
                      stats={"atk": 1000, "spd": 100, "hp": 3000, "max_energy": 100,
                             "energy_regen": 1.5})
        eng = lc_engine("23019", extra=(ally,))
        assert stats(eng)["break_effect"] == pytest.approx(0.60)
        assert energy(eng) == pytest.approx(10.0)              # 首波（战斗开始）+10
        assert energy(eng, "a2") == pytest.approx(10.0)        # ERR 1.5 也不乘——具名豁免
        emit(eng, "on_wave_start", wave_index=1)
        assert energy(eng) == pytest.approx(20.0)              # 转波次再 +10

    def test_ult_team_dmg_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("23019", actions=(ULT,), extra=(ally,))
        fire_ult(eng, "w", "t_ult")
        for aid in ("w", "a2"):
            m = eng.state.actors[aid].modifiers["LC_23019_TEAM_DMG"]
            assert m.stat_effects["all_dmg"] == pytest.approx(0.24)
            assert m.duration == 3
        assert eng.state.skill_points == 3, "击破 0.60 < 150%：不产点"

    def test_ult_sp_at_break_threshold(self):
        # 面板击破 = 自带 0.90 + 光锥 0.60 = 1.50 ≥ 150% → 开大产 1 点
        eng = lc_engine("23019", actions=(ULT,),
                        stats={"atk": 1000, "spd": 100, "hp": 3000,
                               "max_energy": 100, "break_effect": 0.9})
        assert stats(eng)["break_effect"] == pytest.approx(1.5)
        fire_ult(eng, "w", "t_ult")
        assert eng.state.skill_points == 4
        # 面板击破 1.40 < 150% → 不产
        eng = lc_engine("23019", actions=(ULT,),
                        stats={"atk": 1000, "spd": 100, "hp": 3000,
                               "max_energy": 100, "break_effect": 0.8})
        fire_ult(eng, "w", "t_ult")
        assert eng.state.skill_points == 3

    def test_s5(self):
        eng = lc_engine("23019", superimposition=5, actions=(ULT,))
        assert stats(eng)["break_effect"] == pytest.approx(1.00)
        fire_ult(eng, "w", "t_ult")
        m = eng.state.actors["w"].modifiers["LC_23019_TEAM_DMG"]
        assert m.stat_effects["all_dmg"] == pytest.approx(0.40)


# ---------------------------------------------------------------------------
# 23021 游戏尘寰：装备者暴伤 +32%；假面期间队友暴击 +10%/暴伤 +28%（不含装备者）；
# 每恢复 1 战技点 1 层彩焰，满 4 层转化假面 4 回合
# ---------------------------------------------------------------------------

class TestLC23021:
    def test_mask_team_crit_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("23021", extra=(ally,))
        assert stats(eng)["crit_dmg"] == pytest.approx(0.5 + 0.32)   # 装备者只吃被动
        assert stats(eng)["crit_rate"] == pytest.approx(0.05)        # 不吃假面光环
        assert stats(eng, "a2")["crit_rate"] == pytest.approx(0.05 + 0.10)
        assert stats(eng, "a2")["crit_dmg"] == pytest.approx(0.5 + 0.28)
        m = eng.state.actors["w"].modifiers["LC_23021_MASK"]
        assert m.duration == 3                                         # 进战假面 3 回合

    def test_radiant_flame_to_mask_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC_SP,))
        eng = lc_engine("23021", extra=(ally,), initial_sp=0)
        cast(eng, "a2", "t_basic_sp")
        assert eng.state.skill_points == 1
        assert eng.state.actors["w"].modifiers["LC_23021_RADIANT_FLAME"].stacks == 1
        cast(eng, "a2", "t_basic_sp")
        cast(eng, "a2", "t_basic_sp")
        assert eng.state.actors["w"].modifiers["LC_23021_RADIANT_FLAME"].stacks == 3
        cast(eng, "a2", "t_basic_sp")                                 # 第 4 层→转化
        assert eng.state.skill_points == 4
        assert "LC_23021_RADIANT_FLAME" not in eng.state.actors["w"].modifiers
        m = eng.state.actors["w"].modifiers["LC_23021_MASK"]
        assert m.duration == 4                                         # 转化假面 4 回合
        assert stats(eng, "a2")["crit_rate"] == pytest.approx(0.15)   # 光环随假面存续

    def test_s5(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("23021", superimposition=5, extra=(ally,))
        assert stats(eng)["crit_dmg"] == pytest.approx(0.5 + 0.60)
        assert stats(eng, "a2")["crit_rate"] == pytest.approx(0.05 + 0.14)
        assert stats(eng, "a2")["crit_dmg"] == pytest.approx(0.5 + 0.56)


# ---------------------------------------------------------------------------
# 23038 如果时间是一朵花：装备者暴伤 +36%；进战回 21 能+谕示（全队暴伤 +48%，
# 2 回合）；追加攻击后回 12 能+谕示
# ---------------------------------------------------------------------------

class TestLC23038:
    def test_battle_start_s1(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("23038", extra=(ally,))
        assert energy(eng) == pytest.approx(21.0)                     # 进战 +21
        assert stats(eng)["crit_dmg"] == pytest.approx(0.5 + 0.36 + 0.48)  # 被动+谕示
        assert stats(eng, "a2")["crit_dmg"] == pytest.approx(0.5 + 0.48)   # 全队谕示
        m = eng.state.actors["w"].modifiers["LC_23038_PRESAGE"]
        assert m.duration == 2

    def test_follow_up_s1(self):
        eng = lc_engine("23038", actions=(FUA,))
        cast(eng, "w", "t_fua")
        assert energy(eng) == pytest.approx(21.0 + 12.0)              # 追加 +12
        assert "LC_23038_PRESAGE" in eng.state.actors["w"].modifiers   # 谕示续杯
        cast(eng, "w", "t_fua")
        assert energy(eng) == pytest.approx(21.0 + 24.0)              # 每次追加都回

    def test_s5(self):
        ally = wearer(None, actor_id="a2", actions=(BASIC,))
        eng = lc_engine("23038", superimposition=5, extra=(ally,))
        assert stats(eng)["crit_dmg"] == pytest.approx(0.5 + 0.60 + 0.96)
        assert stats(eng, "a2")["crit_dmg"] == pytest.approx(0.5 + 0.96)


# ---------------------------------------------------------------------------
# 21025 过往未来：战技闩 → 下一个行动的我方其他目标增伤
# ---------------------------------------------------------------------------
class TestLC21025:
    def test_next_ally_dmg(self):
        """S1：战技上闩 → 队友回合开始获得 +16% 增伤（1 回合）并销闩."""
        eng = lc_engine("21025", actions=(BASIC, SKILL), extra=(ally_member(),))
        cast(eng, "w", "t_skill")
        assert "LC_21025_NEXT_ALLY_LATCH" in eng.state.actors["w"].modifiers
        emit(eng, "on_turn_start", actor="a")
        assert "LC_21025_NEXT_ALLY_DMG" in eng.state.actors["a"].modifiers
        assert math.isclose(stats(eng, "a")["dmg_bonus"]["all"], 0.16, rel_tol=1e-9)
        assert "LC_21025_NEXT_ALLY_LATCH" not in eng.state.actors["w"].modifiers, "授出销闩"
        assert eng.state.actors["a"].modifiers["LC_21025_NEXT_ALLY_DMG"].duration == 1

    def test_enemy_and_self_turn_no_consume(self):
        """敌方/装备者自身回合开始不销闩（下一个行动的我方其他目标）."""
        eng = lc_engine("21025", actions=(BASIC, SKILL), extra=(ally_member(),))
        cast(eng, "w", "t_skill")
        emit(eng, "on_turn_start", actor="e1")
        emit(eng, "on_turn_start", actor="w")
        assert "LC_21025_NEXT_ALLY_LATCH" in eng.state.actors["w"].modifiers
        assert "LC_21025_NEXT_ALLY_DMG" not in eng.state.actors["a"].modifiers

    def test_s5_dmg_diff(self):
        eng = lc_engine("21025", superimposition=5, actions=(BASIC, SKILL), extra=(ally_member(),))
        cast(eng, "w", "t_skill")
        emit(eng, "on_turn_start", actor="a")
        assert math.isclose(stats(eng, "a")["dmg_bonus"]["all"], 0.32, rel_tol=1e-9)

    def test_path_mismatch_no_effect(self):
        eng = lc_engine("21025", path="destruction", actions=(BASIC, SKILL), extra=(ally_member(),))
        cast(eng, "w", "t_skill")
        assert "LC_21025_NEXT_ALLY_LATCH" not in eng.state.actors["w"].modifiers


# ---------------------------------------------------------------------------
# 23026 夜色流光溢彩：歌咏叠层回能 + 终结技转华彩
# ---------------------------------------------------------------------------
class TestLC23026:
    def test_cantillation_stacks_err(self):
        """S1：我方角色攻击 ×3 → 3 层歌咏，能量恢复效率 1+0.03×3=1.09；队友攻击同计."""
        eng = lc_engine("23026", extra=(ally_member(),))
        cast(eng, "w", "t_basic")
        cast(eng, "a", "t_basic")
        cast(eng, "w", "t_basic")
        assert eng.state.actors["w"].modifiers["LC_23026_CANTILLATION"].stacks == 3
        assert math.isclose(stats(eng)["energy_regen"], 1 + 0.03 * 3, rel_tol=1e-9)

    def test_support_action_no_stack(self):
        """对我方施放的支援型行动（主目标非敌方）不叠歌咏——「每次攻击」."""
        eng = lc_engine("23026", actions=(BASIC, SKILL_ALLY), extra=(ally_member(),))
        cast(eng, "w", "t_skill_a", target="a")
        assert "LC_23026_CANTILLATION" not in eng.state.actors["w"].modifiers

    def test_ult_converts_to_cadenza(self):
        """S1：终结技 → 摘歌咏；华彩：装备者攻击 +48%、全队增伤 +24%（1 回合）."""
        eng = lc_engine("23026", actions=(BASIC, ULT), extra=(ally_member(),))
        cast(eng, "w", "t_basic")
        cast(eng, "w", "t_basic")
        fire_ult(eng, "w", "t_ult")
        assert "LC_23026_CANTILLATION" not in eng.state.actors["w"].modifiers
        assert math.isclose(stats(eng)["atk"], ATK["23026"] * 1.48, rel_tol=1e-9)
        assert math.isclose(stats(eng)["dmg_bonus"]["all"], 0.24, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["dmg_bonus"]["all"], 0.24, rel_tol=1e-9), (
            "华彩全队增伤含队友")
        assert eng.state.actors["w"].modifiers["LC_23026_CADENZA_DMG"].duration == 1

    def test_s5_values(self):
        eng = lc_engine("23026", superimposition=5, actions=(BASIC, ULT))
        cast(eng, "w", "t_basic")
        assert math.isclose(stats(eng)["energy_regen"], 1 + 0.05, rel_tol=1e-9)
        fire_ult(eng, "w", "t_ult")
        assert math.isclose(stats(eng)["atk"], ATK["23026"] * 1.96, rel_tol=1e-9)
        assert math.isclose(stats(eng)["dmg_bonus"]["all"], 0.4, rel_tol=1e-9)

    def test_path_mismatch_no_effect(self):
        eng = lc_engine("23026", path="destruction", actions=(BASIC, ULT))
        cast(eng, "w", "t_basic")
        assert "LC_23026_CANTILLATION" not in eng.state.actors["w"].modifiers
        fire_ult(eng, "w", "t_ult")
        assert "LC_23026_CADENZA_ATK" not in eng.state.actors["w"].modifiers


# ---------------------------------------------------------------------------
# 23034 回到大地的飞行：对我方单体放技 → 回能/圣咏/计点开大
# ---------------------------------------------------------------------------
class TestLC23034:
    def test_skill_on_ally_energy_hymn(self):
        """S1：战技对我方单体 → 装备者回能 +6、目标圣咏 1 层（all_dmg +15%）、计点 1."""
        eng = lc_engine("23034", actions=(BASIC, SKILL_ALLY), extra=(ally_member(),))
        cast(eng, "w", "t_skill_a", target="a")
        assert energy(eng, "w") == 6.0
        a_mods = eng.state.actors["a"].modifiers
        assert a_mods["LC_23034_HYMN"].stacks == 1
        assert math.isclose(stats(eng, "a")["dmg_bonus"]["all"], 0.15, rel_tol=1e-9)
        assert a_mods["LC_23034_HYMN"].duration == 3, "#4 恒 3 回合"

    def test_hymn_stacks_cap_and_sp_gain(self):
        """圣咏叠 2 层 +30%（cap 3）；两次对我方单体放技 → 恢复 1 战技点."""
        eng = lc_engine("23034", actions=(BASIC, SKILL_ALLY), extra=(ally_member(),), initial_sp=3)
        cast(eng, "w", "t_skill_a", target="a")
        cast(eng, "w", "t_skill_a", target="a")
        assert eng.state.actors["a"].modifiers["LC_23034_HYMN"].stacks == 2
        assert math.isclose(stats(eng, "a")["dmg_bonus"]["all"], 0.30, rel_tol=1e-9)
        assert eng.state.skill_points == 3 - 2 + 1, "#5 恒 2 次→1 点（计数器满转化）"

    def test_ult_on_ally_also_triggers(self):
        eng = lc_engine("23034", actions=(BASIC, ULT_ALLY), extra=(ally_member(),))
        fire_ult(eng, "w", "t_ult_a", target="a")
        assert energy(eng, "w") == 5.0 + 6.0, "终结技回 5 + 光锥 +6（S1）"
        assert eng.state.actors["a"].modifiers["LC_23034_HYMN"].stacks == 1

    def test_s5_energy_and_hymn(self):
        eng = lc_engine("23034", superimposition=5, actions=(BASIC, SKILL_ALLY), extra=(ally_member(),))
        cast(eng, "w", "t_skill_a", target="a")
        assert energy(eng, "w") == 8.0
        assert math.isclose(stats(eng, "a")["dmg_bonus"]["all"], 0.24, rel_tol=1e-9)

    def test_path_mismatch_no_effect(self):
        eng = lc_engine("23034", path="destruction", actions=(BASIC, SKILL_ALLY), extra=(ally_member(),))
        cast(eng, "w", "t_skill_a", target="a")
        assert energy(eng, "w") == 0.0
        assert "LC_23034_HYMN" not in eng.state.actors["a"].modifiers


# ---------------------------------------------------------------------------
# 23048 金血铭刻的时代：攻击常驻 + 终结技回点 + 对我方单体战技增伤
# ---------------------------------------------------------------------------
class TestLC23048:
    def test_ult_sp_gain(self):
        """终结技 → 恢复 1 战技点（#3 恒 1）."""
        eng = lc_engine("23048", actions=(BASIC, ULT), initial_sp=3)
        cast(eng, "w", "t_basic")
        sp0 = eng.state.skill_points
        fire_ult(eng, "w", "t_ult")
        assert eng.state.skill_points == sp0 + 1

    def test_skill_dmg_on_ally(self):
        """S1：对我方单体放战技 → 目标战技伤害 +54%（3 回合）."""
        eng = lc_engine("23048", actions=(BASIC, SKILL_ALLY), extra=(ally_member(),))
        cast(eng, "w", "t_skill_a", target="a")
        mod = eng.state.actors["a"].modifiers["LC_23048_SKILL_DMG"]
        assert mod.duration == 3
        assert math.isclose(stats(eng, "a")["dmg_bonus"]["skill_dmg_boost"], 0.54,
                            rel_tol=1e-9)

    def test_s5_values(self):
        eng = lc_engine("23048", superimposition=5, actions=(BASIC, SKILL_ALLY), extra=(ally_member(),))
        assert math.isclose(stats(eng)["atk"], ATK["23048"] * 2.28, rel_tol=1e-9)
        cast(eng, "w", "t_skill_a", target="a")
        assert math.isclose(stats(eng, "a")["dmg_bonus"]["skill_dmg_boost"], 1.08,
                            rel_tol=1e-9)

    def test_path_mismatch_no_effect(self):
        eng = lc_engine("23048", path="destruction", actions=(BASIC, SKILL_ALLY), extra=(ally_member(),))
        assert math.isclose(stats(eng)["atk"], ATK["23048"], rel_tol=1e-9)
        cast(eng, "w", "t_skill_a", target="a")
        assert "LC_23048_SKILL_DMG" not in eng.state.actors["a"].modifiers
