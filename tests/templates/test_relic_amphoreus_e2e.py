"""翁法罗斯遗器族（123/124/125/126/127/130）e2e：staging→机制库验收批.

六套验收 fixture（data/library/relics/）→ 编译 → 2pc/4pc 面板与行为断言
（手算对轴）；修正条目见各 fixture 头注。

口径常数：inline 装备员 atk 1000 / spd 100 / hp 3000 / crit 0.05/0.5；
景元 1204 atk 698.544 / spd 99 / hp 1164.24 / crit 0.05/0.5（行迹平铺空表——面板=白值）、
神君 1204_lord hp 1164.24 / spd 60 / crit 0.05/0.5（inheritance none 烘焙白值）。
假人 def 1000 → 防御区 0.5、全弱点 → 抗性 1.0、未击破 0.9、期望暴击区 1+cr×cd。
忆灵依赖件（123/124/127）用景元+神君（开战自动在场）承载；面板直读
`tests._kit.stats`（条件光环 enable_if 面板读取即重估——忆灵上下场即时翻转）。
"""
from __future__ import annotations

import math

from tests._kit import (action, cast, emit, fire_ult, hero, make_engine, mods,
                        relic_slots, stats, team, wearer)

JY_ATK = 698.544
JY_SPD = 99.0
JY_HP = 1164.24


def _jy_engine(set_id, pieces, *, allies=()):
    """景元（忆灵=神君开战在场）+ 可选 inline 队友."""
    return make_engine(team(hero("1204", relics=relic_slots(set_id, pieces)), *allies))


def _heal(eng, src_id, tgt_id, amount=500.0):
    """真治疗管线 + on_hp_increase 发射（与引擎 hook 侧治疗同一事件契约）."""
    src, tgt = eng.state.actors[src_id], eng.state.actors[tgt_id]
    result = eng.pipeline.heal(src, tgt, amount)
    actual = float(result.node.get("actualAmount", 0.0))
    excess = max(0.0, float(result.value) - actual)
    emit(eng, "on_hp_increase", amount=actual, excess=excess, source=src_id,
         reason="heal", target=tgt_id, action_id="")


# ---------------------------------------------------------------------------
# 123 凯歌祝捷的英豪（景元+神君承载忆灵）
# ---------------------------------------------------------------------------
class TestSet123:
    def test_2pc_only(self):
        """2 件：atk +12%（698.544×1.12）；无 4pc——忆灵攻击不挂暴伤、速度不变."""
        eng = _jy_engine("123", 2)
        assert math.isclose(stats(eng, "1204")["atk"], JY_ATK * 1.12, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204")["spd"], JY_SPD, rel_tol=1e-9), "2 件无速度件"
        cast(eng, "1204_lord", "120404")
        assert "SET_123_CRITDMG" not in mods(eng, "1204"), "2 件不触发 4pc"
        assert math.isclose(stats(eng, "1204")["crit_dmg"], 0.5, rel_tol=1e-9)

    def test_4pc_spd_toggle_with_memosprite(self):
        """4 件：忆灵在场 spd 99×1.06=104.94；忆灵离场回落 99（enable_if 面板即重估）."""
        eng = _jy_engine("123", 4)
        assert math.isclose(stats(eng, "1204")["atk"], JY_ATK * 1.12, rel_tol=1e-9), "2pc 同发"
        assert math.isclose(stats(eng, "1204")["spd"], JY_SPD * 1.06, rel_tol=1e-9), "忆灵在场 +6%"
        eng.dismiss_summon_actor("1204_lord")
        assert math.isclose(stats(eng, "1204")["spd"], JY_SPD, rel_tol=1e-9), "忆灵离场即失效"

    def test_4pc_critdmg_on_memosprite_attack(self):
        """4 件：忆灵攻击 → 装备者/忆灵各 +30% 暴伤（0.5+0.3=0.8），duration 2；
        再攻击刷新不叠层（max_stack 1——仍 0.8）；装备者自己行动不触发."""
        eng = _jy_engine("123", 4)
        cast(eng, "1204", "120401")
        assert "SET_123_CRITDMG" not in mods(eng, "1204"), "装备者普攻非忆灵攻击"
        cast(eng, "1204_lord", "120404")
        assert math.isclose(stats(eng, "1204")["crit_dmg"], 0.8, rel_tol=1e-9), "装备者 +30%"
        assert math.isclose(stats(eng, "1204_lord")["crit_dmg"], 0.8, rel_tol=1e-9), "忆灵 +30%"
        assert math.isclose(mods(eng, "1204")["SET_123_CRITDMG"].duration, 2.0), "持续 2 回合"
        cast(eng, "1204_lord", "120404")
        assert math.isclose(stats(eng, "1204")["crit_dmg"], 0.8, rel_tol=1e-9), "刷新不叠层"

    def test_4pc_other_summoner_memosprite_no_trigger(self):
        """多忆师编队误挂反例（2026-10-12 通道③必钉）：队友风堇的小伊卡行动 →
        装备者 4pc **不**发（summoner_of 归属≠1204；旧近似 has_summon 会误挂）."""
        eng = _jy_engine("123", 4, allies=[hero("1409")])
        cast(eng, "1409", "140902")                     # 小伊卡入场
        cast(eng, "1409_ika", "1140901")                # 队友忆灵攻击
        assert "SET_123_CRITDMG" not in mods(eng, "1204"), "队友忆灵行动不误挂"
        assert math.isclose(stats(eng, "1204")["crit_dmg"], 0.5, rel_tol=1e-9)
        cast(eng, "1204_lord", "120404")                # 己属忆灵攻击照发
        assert "SET_123_CRITDMG" in mods(eng, "1204"), "己属忆灵攻击照发"


# ---------------------------------------------------------------------------
# 124 哀歌覆国的诗人
# ---------------------------------------------------------------------------
class TestSet124:
    def test_2pc_only(self):
        """2 件：量子伤 +10%；无 4pc——速度不降（99）、暴击率不变、忆灵无档."""
        eng = _jy_engine("124", 2)
        assert math.isclose(stats(eng, "1204")["dmg_bonus"]["quantum"], 0.1, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204")["spd"], JY_SPD, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204")["crit_rate"], 0.05, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204_lord")["crit_rate"], 0.05, rel_tol=1e-9)

    def test_4pc_low_tier_with_memosprite(self):
        """4 件（景元 spd 99）：-8% → 91.08 < 95 → 极低速档 +32%（0.05+0.32=0.37）；
        忆灵同档（actor_enter 镜像钩）；量子伤 +10% 同发."""
        eng = _jy_engine("124", 4)
        assert math.isclose(stats(eng, "1204")["spd"], JY_SPD * 0.92, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204")["crit_rate"], 0.37, rel_tol=1e-9), "极低速档"
        assert math.isclose(stats(eng, "1204_lord")["crit_rate"], 0.37, rel_tol=1e-9), (
            "「该效果同时对装备者的忆灵生效」")
        assert math.isclose(stats(eng, "1204")["dmg_bonus"]["quantum"], 0.1, rel_tol=1e-9)

    def test_4pc_mid_tier(self):
        """4 件（inline spd 108）：108×0.92=99.36 ∈ [95,110) → 低速档 +20%（0.25）."""
        eng = make_engine(team(wearer(relics=relic_slots("124", 4), stats={"spd": 108})))
        assert math.isclose(stats(eng, "w")["spd"], 108 * 0.92, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.25, rel_tol=1e-9), "低速档"
        assert "SET_124_CRIT_TIER_LOW" not in mods(eng, "w"), "双档互斥"

    def test_4pc_other_summoner_memosprite_no_tier(self):
        """多忆师编队误挂反例（2026-10-12 通道③必钉）：队友风堇的小伊卡入场 →
        124 双档镜像**不**挂它（summoner_of 归属≠1204；旧近似会误挂极低速档）."""
        eng = _jy_engine("124", 4, allies=[hero("1409")])
        cast(eng, "1409", "140902")                     # 小伊卡入场
        ika_mods = mods(eng, "1409_ika")
        assert "SET_124_CRIT_TIER_LOW" not in ika_mods, "队友忆灵不挂档位"
        assert "SET_124_CRIT_TIER_MID" not in ika_mods
        assert math.isclose(stats(eng, "1204_lord")["crit_rate"], 0.37, rel_tol=1e-9), (
            "己属忆灵照挂（开战在场已镜）")


# ---------------------------------------------------------------------------
# 125 烈阳惊雷的女武神
# ---------------------------------------------------------------------------
class TestSet125:
    def test_2pc_only(self):
        """2 件：spd +6%（106）；治疗他人不触发甘霖."""
        eng = make_engine(team(wearer(relics=relic_slots("125", 2)),
                               wearer(None, actor_id="a")))
        assert math.isclose(stats(eng, "w")["spd"], 106.0, rel_tol=1e-9)
        _heal(eng, "w", "a")
        assert "SET_125_RAIN" not in mods(eng, "w"), "2 件不触发 4pc"

    def test_4pc_trigger_and_panel(self):
        """4 件：装备者治疗他人 → 甘霖（spd 100×1.12=112）+ 全队暴伤 +15%
        （装备者/队友各 0.65）+ 触发锁；duration 2/2/1."""
        eng = make_engine(team(wearer(relics=relic_slots("125", 4)),
                               wearer(None, actor_id="a")))
        assert math.isclose(stats(eng, "w")["spd"], 106.0, rel_tol=1e-9), "触发前只 2pc"
        _heal(eng, "w", "a")
        w, a = mods(eng, "w"), mods(eng, "a")
        assert {"SET_125_RAIN", "SET_125_RAIN_TEAM", "SET_125_RAIN_LOCK"} <= set(w)
        assert math.isclose(w["SET_125_RAIN"].duration, 2.0)
        assert math.isclose(w["SET_125_RAIN_LOCK"].duration, 1.0), "每回合最多触发1次=锁"
        assert math.isclose(stats(eng, "w")["spd"], 112.0, rel_tol=1e-9), "甘霖 +6%"
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.65, rel_tol=1e-9), "全队含装备者"
        assert math.isclose(stats(eng, "a")["crit_dmg"], 0.65, rel_tol=1e-9), "光环辐射队友"

    def test_4pc_lock_blocks_retrigger(self):
        """4 件：锁期内再治疗不重复触发（stacks 仍 1、速度不二次叠加——修正②）."""
        eng = make_engine(team(wearer(relics=relic_slots("125", 4)),
                               wearer(None, actor_id="a")))
        _heal(eng, "w", "a")
        _heal(eng, "w", "a")
        assert math.isclose(mods(eng, "w")["SET_125_RAIN"].stacks, 1.0), "锁阻断重复触发"
        assert math.isclose(stats(eng, "w")["spd"], 112.0, rel_tol=1e-9), "不叠 12%"
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.65, rel_tol=1e-9), "不叠 30%"

    def test_4pc_wrong_source_or_target(self):
        """4 件：治疗装备者自己（target=self）不发；队友互奶（source 非装备者）不发."""
        eng = make_engine(team(wearer(relics=relic_slots("125", 4)),
                               wearer(None, actor_id="a")))
        _heal(eng, "w", "w")
        assert "SET_125_RAIN" not in mods(eng, "w"), "治疗自身不发（以外目标）"
        _heal(eng, "a", "a")
        assert "SET_125_RAIN" not in mods(eng, "w"), "非装备者来源不发"

    def test_4pc_other_summoner_memosprite_heal_no_trigger(self):
        """多忆师编队误挂反例（2026-10-12 通道③必钉）：队友风堇的小伊卡提供治疗 →
        装备者 4pc **不**发（summoner_of 归属≠w；旧近似 在场召唤物+has_summon 会误发）."""
        eng = make_engine(team(wearer(relics=relic_slots("125", 4)), hero("1409")))
        cast(eng, "1409", "140902")                     # 小伊卡入场
        _heal(eng, "1409_ika", "1409")                   # 队友忆灵治疗他人
        assert "SET_125_RAIN" not in mods(eng, "w"), "队友忆灵治疗不误发"
        _heal(eng, "w", "1409")                          # 装备者治疗照发
        assert "SET_125_RAIN" in mods(eng, "w"), "装备者治疗照发"


# ---------------------------------------------------------------------------
# 126 恶海逐波的船长
# ---------------------------------------------------------------------------
def _126_engine(pieces):
    ally_actions = [
        action("basic", action_id="a_basic"),
        {"action_id": "a_buff", "name": "增益", "action_type": "skill",
         "target_type": "ally_single", "skill_point_cost": 1}]
    lead_actions = [
        action("basic", action_id="w_basic"),
        action("ultimate", action_id="w_ult", toughness_dmg=20)]
    return make_engine(team(
        wearer(relics=relic_slots("126", pieces), actions=lead_actions),
        wearer(None, actor_id="a", actions=ally_actions)))


class TestSet126:
    def test_2pc_only(self):
        """2 件：暴伤 +16%（0.66）；成为队友技能目标不叠助力."""
        eng = _126_engine(2)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.66, rel_tol=1e-9)
        cast(eng, "a", "a_buff", target="w")
        assert "SET_126_HELP_STACK" not in mods(eng, "w"), "2 件不触发 4pc"

    def test_4pc_help_stacks_cap(self):
        """4 件：队友三指 → 1/2/2 层（cap 2——修正②）；装备者自身行动/敌方目标不叠."""
        eng = _126_engine(4)
        cast(eng, "a", "a_buff", target="w")
        assert math.isclose(mods(eng, "w")["SET_126_HELP_STACK"].stacks, 1.0)
        cast(eng, "w", "w_basic")
        assert math.isclose(mods(eng, "w")["SET_126_HELP_STACK"].stacks, 1.0), "自身行动不叠"
        cast(eng, "a", "a_buff", target="w")
        cast(eng, "a", "a_buff", target="w")
        assert math.isclose(mods(eng, "w")["SET_126_HELP_STACK"].stacks, 2.0), "最多叠加 2 层"

    def test_4pc_ultimate_consume_and_atk(self):
        """4 件：2 层助力 + 终结技 → 消耗助力、atk +48%（1000×1.48=1480）duration 1；
        终结技自身不吃（挂点在伤害结算后——待实测）：1000×1.0×0.5×0.9×1.033=464.85；
        后续普攻吃：1480×0.5×0.9×1.033=687.258."""
        eng = _126_engine(4)
        cast(eng, "a", "a_buff", target="w")
        cast(eng, "a", "a_buff", target="w")
        cz = 1 + 0.05 * 0.66            # 期望暴击区（2pc 暴伤 0.66）
        assert math.isclose(fire_ult(eng, "w", "w_ult"),
                            1000 * 1.0 * 0.5 * 0.9 * cz, rel_tol=1e-9), (
            "触发终结技自身不吃 48%（on_ultimate 发射序——待实测）")
        assert "SET_126_HELP_STACK" not in mods(eng, "w"), "消耗所有助力"
        assert math.isclose(mods(eng, "w")["SET_126_ATK_BOOST"].duration, 1.0)
        assert math.isclose(stats(eng, "w")["atk"], 1480.0, rel_tol=1e-9), "攻击 +48%"
        assert math.isclose(cast(eng, "w", "w_basic"),
                            1480 * 1.0 * 0.5 * 0.9 * cz, rel_tol=1e-9)

    def test_4pc_ultimate_without_full_stacks(self):
        """4 件：1 层助力放大 → 不消耗、不加攻."""
        eng = _126_engine(4)
        cast(eng, "a", "a_buff", target="w")
        fire_ult(eng, "w", "w_ult")
        assert math.isclose(mods(eng, "w")["SET_126_HELP_STACK"].stacks, 1.0), "不足 2 层不消耗"
        assert "SET_126_ATK_BOOST" not in mods(eng, "w")


# ---------------------------------------------------------------------------
# 127 再创天地的救世主（景元+神君承载忆灵）
# ---------------------------------------------------------------------------
class TestSet127:
    def test_2pc_only(self):
        """2 件：暴击率 +8%（0.13）；施放普攻不挂 4pc 件."""
        eng = _jy_engine("127", 2, allies=[wearer(None, actor_id="a")])
        assert math.isclose(stats(eng, "1204")["crit_rate"], 0.13, rel_tol=1e-9)
        cast(eng, "1204", "120401")
        assert "SET_127_SELF_HP" not in mods(eng, "1204"), "2 件不触发 4pc"
        assert math.isclose(stats(eng, "1204")["hp"], JY_HP, rel_tol=1e-9)

    def test_4pc_basic_trigger(self):
        """4 件：普攻（忆灵在场）→ 装备者/忆灵生命 +24%（1164.24×1.24=1443.6576）、
        我方全体增伤 +15%（装备者/忆灵/队友 dmg_bonus.all 各 0.15）."""
        eng = _jy_engine("127", 4, allies=[wearer(None, actor_id="a")])
        cast(eng, "1204", "120401")
        assert math.isclose(stats(eng, "1204")["hp"], JY_HP * 1.24, rel_tol=1e-9), "装备者 +24%"
        assert math.isclose(stats(eng, "1204_lord")["hp"], JY_HP * 1.24, rel_tol=1e-9), (
            "「及其忆灵」生命上限（修正③）")
        for aid in ("1204", "1204_lord", "a"):
            assert math.isclose(stats(eng, aid)["dmg_bonus"]["all"], 0.15, rel_tol=1e-9), (
                f"我方全体增伤（{aid}）")

    def test_4pc_refresh_not_stack(self):
        """4 件：再战技 = 摘除+重挂（刷新）——生命仍 ×1.24 不翻倍（修正② A→B 声明序）."""
        eng = _jy_engine("127", 4)
        cast(eng, "1204", "120401")
        cast(eng, "1204", "120402")
        assert math.isclose(stats(eng, "1204")["hp"], JY_HP * 1.24, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204")["dmg_bonus"]["all"], 0.15, rel_tol=1e-9)

    def test_4pc_expires_without_memosprite(self):
        """4 件：忆灵离场后施放普攻 → 旧件纯摘除（「持续至下次施放后」到期语义——
        staging 单钩滞留 bug 修正②）：生命/增伤回落."""
        eng = _jy_engine("127", 4, allies=[wearer(None, actor_id="a")])
        cast(eng, "1204", "120401")
        eng.dismiss_summon_actor("1204_lord")
        cast(eng, "1204", "120401")
        assert "SET_127_SELF_HP" not in mods(eng, "1204"), "忆灵缺席=到期摘除"
        assert "SET_127_TEAM_DMG" not in mods(eng, "1204")
        assert math.isclose(stats(eng, "1204")["hp"], JY_HP, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["dmg_bonus"].get("all", 0.0), 0.0, rel_tol=1e-9)

    def test_4pc_other_summoner_memosprite_excluded(self):
        """多忆师编队误挂反例（2026-10-12 通道③必钉）：队友风堇的小伊卡在场时装备者
        施放普攻 → 忆灵生命件只挂 1204_lord、**不**挂小伊卡（目标代数
        $it.summoner_id == $self.actor_id 归属收口；旧近似全场召唤物同挂）."""
        eng = _jy_engine("127", 4, allies=[hero("1409")])
        cast(eng, "1409", "140902")                     # 小伊卡入场
        cast(eng, "1204", "120401")                     # 装备者普攻（双忆灵在场）
        assert "SET_127_MEMO_HP" in mods(eng, "1204_lord"), "己属忆灵照挂"
        assert "SET_127_MEMO_HP" not in mods(eng, "1409_ika"), "队友忆灵不同挂"
        assert math.isclose(stats(eng, "1204_lord")["hp"], JY_HP * 1.24, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 130 应天涉远的卜者
# ---------------------------------------------------------------------------
def _130_engine(pieces, spd=100):
    lead_actions = [
        action("basic", action_id="w_basic"),
        action("elation_skill", action_id="w_ela", energy_gain=0)]
    return make_engine(team(
        wearer(relics=relic_slots("130", pieces), stats={"spd": spd}, actions=lead_actions),
        wearer(None, actor_id="a")))


class TestSet130:
    def test_2pc_only(self):
        """2 件：spd +6%（106）；无档位；施放欢愉技不发全体欢愉度."""
        eng = _130_engine(2)
        assert math.isclose(stats(eng, "w")["spd"], 106.0, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05, rel_tol=1e-9)
        cast(eng, "w", "w_ela")
        assert math.isclose(stats(eng, "w")["elation"], 0.0, rel_tol=1e-9), "2 件不触发 4pc"

    def test_4pc_below_threshold(self):
        """4 件（spd 100）：100×1.06=106 < 120 → 无档（crit 0.05）."""
        eng = _130_engine(4, spd=100)
        assert math.isclose(stats(eng, "w")["spd"], 106.0, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05, rel_tol=1e-9)

    def test_4pc_tier1(self):
        """4 件（spd 114）：114×1.06=120.84 ≥ 120 → 一档 +10%（0.15）；档位判定含 2pc."""
        eng = _130_engine(4, spd=114)
        assert math.isclose(stats(eng, "w")["spd"], 114 * 1.06, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.15, rel_tol=1e-9), "速度阈值一档"
        assert "SET_130_CRIT_TIER_T2" not in mods(eng, "w"), "双档互斥"

    def test_4pc_tier2(self):
        """4 件（spd 151）：151×1.06=160.06 ≥ 160 → 二档 +18%（0.23）."""
        eng = _130_engine(4, spd=151)
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.23, rel_tol=1e-9), "速度阈值二档"

    def test_4pc_first_elation_skill_team_elation(self):
        """4 件：首次欢愉技 → 我方全体欢愉度 +10%（装备者/队友 elation 各 0.1）+ 首次闩；
        再放不重复（闩阻断 + max_stack 1 幂等）."""
        eng = _130_engine(4, spd=100)
        cast(eng, "w", "w_ela")
        assert math.isclose(stats(eng, "w")["elation"], 0.1, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["elation"], 0.1, rel_tol=1e-9), "我方全体"
        assert "SET_130_FIRST_LOCK" in mods(eng, "w"), "每场战斗首次闩"
        cast(eng, "w", "w_ela")
        assert math.isclose(stats(eng, "w")["elation"], 0.1, rel_tol=1e-9), "无法叠加"
