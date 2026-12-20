"""位面饰品遗器族（314-328）e2e：staging→机制库验收批.

15 套验收 fixture（data/library/relics/）→ 编译 → 2pc 面板与行为断言
（手算对轴）；修正条目见各 fixture 头注。本族全是位面饰品——**只有 2pc、无 4pc**
（官方 desc 单条 + properties 单组，4pc 槽恒空）：「2 件/4 件分例」= 2 件触发 2pc、
4 件无增量（面板/行为与 2 件全等）。

口径常数：inline 装备员 atk 1000 / spd 100 / hp 3000 / max_energy 100 / crit 0.05/0.5；
景元 1204 atk 698.544 / spd 99 / hp 1164.24 / crit 0.05/0.5（行迹平铺空表——面板=白值）、
神君 1204_lord hp 1164.24 / spd 60 / crit 0.05/0.5（开战自动在场，忆灵承载——
amphoreus 族同通道）。假人 def 1000 → 防御区 0.5、全弱点 → 抗性 1.0、未击破 0.9、
期望暴击区 1+cr×cd。面板直读 `tests._kit.stats`（条件光环面板读取即重估）。
"""
from __future__ import annotations

import math

from hsr_nous.sim.state import Modifier
from tests._kit import (action, cast, dummy, emit, hero, make_engine, mods,
                        relic_engine, relic_slots, stage, stats, team, wearer)

JY_ATK = 698.544
JY_SPD = 99.0
JY_HP = 1164.24


def _jy_engine(set_id, pieces, *, allies=()):
    """景元（神君开战在场=忆灵承载）+ 可选 inline 队友."""
    return make_engine(team(hero("1204", relics=relic_slots(set_id, pieces)), *allies))


def _fua_engine(set_id, pieces, *, st=None):
    """装备员 + 队友（同带普攻与追加攻击，id w_*/a_*）."""
    lead = wearer(relics=relic_slots(set_id, pieces), actions=[
        action("basic", action_id="w_basic"),
        action("follow_up", action_id="w_fua", name="追加攻击")])
    mate = wearer(None, actor_id="a", actions=[
        action("basic", action_id="a_basic"),
        action("follow_up", action_id="a_fua", name="追加攻击")])
    return make_engine(team(lead, mate), st)


def _companion(actor_id, set_id=None, pieces=0):
    """挂开拓同行分组的 inline 成员（kit.wearer 不直收 groups——补键）."""
    m = wearer(relics=relic_slots(set_id, pieces) if set_id else None, actor_id=actor_id)
    m["groups"] = ["trailblaze_companions"]
    return m


# ---------------------------------------------------------------------------
# 314 出云显世与高天神国
# ---------------------------------------------------------------------------
class TestSet314:
    def test_2pc_same_path_teammate(self):
        """2 件（同命途队友在队）：atk 1000×1.12=1120；暴击率 0.05+0.12=0.17
        （count_team(path_of($self)) ≥ 2——装备者+另一名同命途）."""
        eng = make_engine(team(
            wearer(relics=relic_slots("314", 2), path="destruction"),
            wearer(None, actor_id="a", path="destruction")))
        assert math.isclose(stats(eng, "w")["atk"], 1120.0, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.17, rel_tol=1e-9), "同命途队友 ≥1"
        assert "SET_314_CRITRATE" in mods(eng, "w")

    def test_2pc_no_same_path(self):
        """2 件（队友命途不同 / 单飞）：暴击率不变 0.05——条件件不挂."""
        eng = make_engine(team(
            wearer(relics=relic_slots("314", 2), path="destruction"),
            wearer(None, actor_id="a", path="harmony")))
        assert math.isclose(stats(eng, "w")["atk"], 1120.0, rel_tol=1e-9), "atk 件无条件"
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.05, rel_tol=1e-9)
        assert "SET_314_CRITRATE" not in mods(eng, "w")
        eng2 = make_engine(team(wearer(relics=relic_slots("314", 2), path="destruction")))
        assert math.isclose(stats(eng2, "w")["crit_rate"], 0.05, rel_tol=1e-9), "单飞不计自身"

    def test_4pc_no_increment(self):
        """4 件：位面饰品无 4pc——面板与 2 件全等."""
        eng = make_engine(team(
            wearer(relics=relic_slots("314", 4), path="destruction"),
            wearer(None, actor_id="a", path="destruction")))
        assert math.isclose(stats(eng, "w")["atk"], 1120.0, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.17, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 315 奔狼的都蓝王朝
# ---------------------------------------------------------------------------
class TestSet315:
    def test_2pc_merit_stacking(self):
        """2 件：我方角色（含队友）追击逐次叠【功勋】1..5 层——每层追击增伤 5%
        （dmg_bonus.follow_up_dmg_boost 0.05×层数），5 层额外暴伤 +25%（0.75）."""
        eng = _fua_engine("315", 2)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5, rel_tol=1e-9), "无追击无件"
        cast(eng, "a", "a_fua")
        assert math.isclose(mods(eng, "w")["SET_315_MERIT"].stacks, 1.0), "队友追击也叠"
        assert math.isclose(stats(eng, "w")["dmg_bonus"]["follow_up_dmg_boost"], 0.05, rel_tol=1e-9)
        cast(eng, "w", "w_fua")
        cast(eng, "a", "a_fua")
        assert math.isclose(mods(eng, "w")["SET_315_MERIT"].stacks, 3.0)
        assert math.isclose(stats(eng, "w")["dmg_bonus"]["follow_up_dmg_boost"], 0.15, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5, rel_tol=1e-9), "未满 5 层无暴伤"
        cast(eng, "a", "a_fua")
        cast(eng, "a", "a_fua")
        assert math.isclose(mods(eng, "w")["SET_315_MERIT"].stacks, 5.0)
        assert math.isclose(stats(eng, "w")["dmg_bonus"]["follow_up_dmg_boost"], 0.25, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.75, rel_tol=1e-9), "叠满 +25%"
        cast(eng, "a", "a_fua")
        assert math.isclose(mods(eng, "w")["SET_315_MERIT"].stacks, 5.0), "5 层封顶"

    def test_2pc_merit_damage_axis(self):
        """2 件满层追击伤害手算：1000×1.0×1.25（类型桶）×0.5（防）×1.0（抗）×0.9（未破）
        ×1.0375（期望暴击 1+0.05×0.75）= 583.59375."""
        eng = _fua_engine("315", 2)
        for _ in range(5):
            cast(eng, "a", "a_fua")
        fua = next(a for a in eng.actions_by_actor["w"] if a.action_id == "w_fua")
        dmg = eng.pipeline.settle_damage("direct", eng.state.actors["w"], eng.state.actors["e1"], action=fua)
        assert math.isclose(dmg.value, 1000 * 1.25 * 0.5 * 1.0375 * 0.9, rel_tol=1e-9)

    def test_2pc_monster_action_not_counted(self):
        """2 件：敌方行动不叠（$event.actor_type != 'monster' 过滤）."""
        eng = _fua_engine("315", 2)
        emit(eng, "on_action", actor="e1", action_type="follow_up", action_id="e_fua",
             target_type="single", target="w", actor_type="monster")
        assert "SET_315_MERIT" not in mods(eng, "w")

    def test_4pc_no_increment(self):
        """4 件：无 4pc——2 次追击后层数/面板与 2 件全等."""
        eng = _fua_engine("315", 4)
        cast(eng, "a", "a_fua")
        cast(eng, "w", "w_fua")
        assert math.isclose(mods(eng, "w")["SET_315_MERIT"].stacks, 2.0)
        assert math.isclose(stats(eng, "w")["dmg_bonus"]["follow_up_dmg_boost"], 0.10, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 316 劫火莲灯铸炼宫
# ---------------------------------------------------------------------------
class TestSet316:
    def test_2pc_spd_and_fire_weak_be(self):
        """2 件：spd 100×1.06=106；件 B 已落地（2026-10-12——has_weakness 通道①）：
        装备者击中有火弱点目标 → 击破特攻 +40% 1 回合."""
        eng = make_engine(team(wearer(
            relics=relic_slots("316", 2),
            actions=[action("basic", action_id="w_basic")])))
        assert math.isclose(stats(eng, "w")["spd"], 106.0, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["break_effect"], 0.0, rel_tol=1e-9), "命中前无 BE"
        cast(eng, "w", "w_basic")                    # 假人有火弱点 → 触发
        assert "SET_316_FIRE_WEAK_BE" in mods(eng, "w")
        assert math.isclose(stats(eng, "w")["break_effect"], 0.4, rel_tol=1e-9)
        assert math.isclose(mods(eng, "w")["SET_316_FIRE_WEAK_BE"].duration, 1.0), "持续1回合"

    def test_2pc_be_gate_counterexamples(self):
        """门控反例两侧：① 目标无火弱点 → 不挂；② 非装备者命中（$event.source≠装备者）→ 不挂."""
        stage_no_fire = stage(dummy(1, weakness=["ice", "thunder", "wind",
                                                 "quantum", "imaginary", "physical"]))
        eng = make_engine(
            team(wearer(relics=relic_slots("316", 2),
                        actions=[action("basic", action_id="w_basic")])),
            stage_no_fire)
        cast(eng, "w", "w_basic")                    # 火普攻但目标无火弱点
        assert "SET_316_FIRE_WEAK_BE" not in mods(eng, "w"), "无火弱点不触发"
        assert math.isclose(stats(eng, "w")["break_effect"], 0.0, rel_tol=1e-9)
        eng2 = make_engine(team(
            wearer(relics=relic_slots("316", 2),
                   actions=[action("basic", action_id="w_basic")]),
            wearer(None, actor_id="a", actions=[action("basic", action_id="a_basic")])))
        cast(eng2, "a", "a_basic")                   # 队友击中火弱点目标
        assert "SET_316_FIRE_WEAK_BE" not in mods(eng2, "w"), "非装备者命中不触发"


# ---------------------------------------------------------------------------
# 317 沉陆海域露莎卡
# ---------------------------------------------------------------------------
class TestSet317:
    def test_2pc_buffs_slot1_ally(self):
        """2 件（装备者排第 2 位）：编队首位队友 atk 800×1.12=896；装备者自身
        energy_regen 1.0+0.05=1.05（ERR 面板基值 1）、atk 不变."""
        eng = make_engine(team(
            wearer(None, actor_id="a", stats={"atk": 800}),
            wearer(relics=relic_slots("317", 2))))
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.05, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["atk"], 800 * 1.12, rel_tol=1e-9), "slot 1 加攻"
        assert math.isclose(stats(eng, "w")["atk"], 1000.0, rel_tol=1e-9), "装备者不自加"
        assert "SET_317_ATK_SLOT1" in mods(eng, "a")

    def test_2pc_wearer_is_slot1_no_buff(self):
        """2 件（装备者排第 1 位）：条件不成立——任何人都不加攻."""
        eng = make_engine(team(
            wearer(relics=relic_slots("317", 2)),
            wearer(None, actor_id="a", stats={"atk": 800})))
        assert math.isclose(stats(eng, "a")["atk"], 800.0, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["atk"], 1000.0, rel_tol=1e-9)
        assert "SET_317_ATK_SLOT1" not in mods(eng, "w")
        assert "SET_317_ATK_SLOT1" not in mods(eng, "a")

    def test_4pc_no_increment(self):
        """4 件：无 4pc——与 2 件全等."""
        eng = make_engine(team(
            wearer(None, actor_id="a", stats={"atk": 800}),
            wearer(relics=relic_slots("317", 4))))
        assert math.isclose(stats(eng, "a")["atk"], 800 * 1.12, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["energy_regen"], 1.05, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 318 奇想蕉乐园（景元+神君承载召唤物）
# ---------------------------------------------------------------------------
class TestSet318:
    def test_2pc_summon_toggle(self):
        """2 件：常驻暴伤 +16%（0.66）；神君在场再 +32%（0.98）；神君离场回落 0.66
        （enable_if 面板读取即重估——「存在装备者召唤的目标」动态跟随）."""
        eng = _jy_engine("318", 2)
        assert math.isclose(stats(eng, "1204")["crit_dmg"], 0.5 + 0.16 + 0.32, rel_tol=1e-9), (
            "召唤物在场全额")
        eng.dismiss_summon_actor("1204_lord")
        assert math.isclose(stats(eng, "1204")["crit_dmg"], 0.66, rel_tol=1e-9), "离场即失效"

    def test_4pc_no_increment(self):
        """4 件：无 4pc——与 2 件全等."""
        eng = _jy_engine("318", 4)
        assert math.isclose(stats(eng, "1204")["crit_dmg"], 0.98, rel_tol=1e-9)
        eng.dismiss_summon_actor("1204_lord")
        assert math.isclose(stats(eng, "1204")["crit_dmg"], 0.66, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 319 谧宁拾骨地（阈值件：inline 定 HP；忆灵侧：景元+神君 + HP 推档）
# ---------------------------------------------------------------------------
class TestSet319:
    def test_2pc_memosprite_mirrors(self):
        """2 件（景元+神君）：景元 1164.24×1.12=1303.9 <5000 → 双侧 0.5；
        景元挂 +4000 生命件 → 5303.9 ≥5000 → 装备者/忆灵各 0.78（忆灵侧读
        召唤者生命上限 max_hp_of($self.summoner_id)，actor_enter 镜像钩）."""
        eng = _jy_engine("319", 2)
        assert "SET_319_MEMO_CRITDMG" in mods(eng, "1204_lord"), "忆灵侧已挂（未启用）"
        assert math.isclose(stats(eng, "1204")["crit_dmg"], 0.5, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204_lord")["crit_dmg"], 0.5, rel_tol=1e-9)
        eng._apply_modifier(eng.state.actors["1204"], Modifier(
            modifier_id="TEST_HP_BUFF", name="测试生命", modifier_type="buff",
            duration=0, stat_effects={"hp": 4000.0}))
        assert math.isclose(stats(eng, "1204")["hp"], JY_HP * 1.12 + 4000, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204")["crit_dmg"], 0.78, rel_tol=1e-9), "装备者 +28%"
        assert math.isclose(stats(eng, "1204_lord")["crit_dmg"], 0.78, rel_tol=1e-9), "忆灵 +28%"


# ---------------------------------------------------------------------------
# 320 渊思寂虑的巨树（速度档：inline 定 SPD；忆灵侧：景元+神君 + SPD 推档）
# ---------------------------------------------------------------------------
class TestSet320:
    def test_2pc_memosprite_mirrors(self):
        """2 件（景元+神君）：景元 99×1.06=104.94 <135 → 双侧 0；景元挂 +40 速度件 →
        144.94 ≥135 → 双侧 0.12；再推 +36 → 180.94 ≥180 → 双侧 0.20
        （忆灵侧 stat_of($self.summoner_id, 'spd') 读召唤者面板定档）."""
        eng = _jy_engine("320", 2)
        assert "SET_320_HEAL" in mods(eng, "1204_lord"), "忆灵侧已挂（未启用）"
        assert math.isclose(stats(eng, "1204")["heal_bonus"], 0.0, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204_lord")["heal_bonus"], 0.0, rel_tol=1e-9)
        eng._apply_modifier(eng.state.actors["1204"], Modifier(
            modifier_id="TEST_SPD_BUFF", name="测试速度", modifier_type="buff",
            duration=0, stat_effects={"spd": 40.0}))
        assert math.isclose(stats(eng, "1204")["heal_bonus"], 0.12, rel_tol=1e-9), "装备者一档"
        assert math.isclose(stats(eng, "1204_lord")["heal_bonus"], 0.12, rel_tol=1e-9), "忆灵一档"
        eng._apply_modifier(eng.state.actors["1204"], Modifier(
            modifier_id="TEST_SPD_BUFF2", name="测试速度2", modifier_type="buff",
            duration=0, stat_effects={"spd": 36.0}))
        assert math.isclose(stats(eng, "1204")["heal_bonus"], 0.20, rel_tol=1e-9), "装备者二档"
        assert math.isclose(stats(eng, "1204_lord")["heal_bonus"], 0.20, rel_tol=1e-9), "忆灵二档"


# ---------------------------------------------------------------------------
# 321 妖精织梦的乐园（在场人数差值映射；景元+神君凑在场目标数）
# ---------------------------------------------------------------------------
class TestSet321:
    def test_2pc_four_targets_no_bonus(self):
        """2 件（景元+神君+2 队友=4 在场目标）：N=4 → 增伤 0."""
        eng = _jy_engine("321", 2, allies=[wearer(None, actor_id="a"),
                                           wearer(None, actor_id="b")])
        assert math.isclose(stats(eng, "1204")["dmg_bonus"]["all"], 0.0, rel_tol=1e-9)

    def test_2pc_more_targets_tier(self):
        """2 件（景元+神君+3 队友=5 在场目标）：多 1 名 → +9%（0.09）；装备者/忆灵同值."""
        eng = _jy_engine("321", 2, allies=[wearer(None, actor_id="a"),
                                           wearer(None, actor_id="b"),
                                           wearer(None, actor_id="c")])
        assert math.isclose(stats(eng, "1204")["dmg_bonus"]["all"], 0.09, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204_lord")["dmg_bonus"]["all"], 0.09, rel_tol=1e-9), (
            "忆灵同档（actor_enter 镜像挂 + 召唤者持件门控）")

    def test_2pc_fewer_targets_tier(self):
        """2 件（景元+神君=2 在场目标）：少 2 名 → 2×12%=0.24；神君离场（N=1）
        → 3×12%=0.36（actor_exit 事件窗重算，stack_mode replace 换烘焙值）."""
        eng = _jy_engine("321", 2)
        assert math.isclose(stats(eng, "1204")["dmg_bonus"]["all"], 0.24, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204_lord")["dmg_bonus"]["all"], 0.24, rel_tol=1e-9)
        eng.dismiss_summon_actor("1204_lord")
        assert math.isclose(stats(eng, "1204")["dmg_bonus"]["all"], 0.36, rel_tol=1e-9), "少 3 名封顶"

    def test_4pc_no_increment(self):
        """4 件：无 4pc（staging 臆造 4pc 已删——9%/12% 是多/少分档非 2pc/4pc 并置）——与 2 件全等."""
        eng = _jy_engine("321", 4)
        assert math.isclose(stats(eng, "1204")["dmg_bonus"]["all"], 0.24, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 322 沉欢醉饮的海隅
# ---------------------------------------------------------------------------
class TestSet322:
    def test_2pc_atk_only(self):
        """2 件：atk 1000×1.12=1120；DoT 阈值档未实现（桶通道已随快照切分落地，条件光环阈值档形态
        待复核）——高攻装备员亦不挂任何 DoT 件."""
        eng = relic_engine("322", 2, stats={"atk": 4000})
        assert math.isclose(stats(eng, "w")["atk"], 4000 * 1.12, rel_tol=1e-9)
        assert "SET_322_2PC_DOT_DMG_T1" not in mods(eng, "w")
        assert "SET_322_2PC_DOT_DMG_T2" not in mods(eng, "w")


# ---------------------------------------------------------------------------
# 323 永恒之地翁法罗斯（景元+神君承载忆灵；光环 effect_scope=team）
# ---------------------------------------------------------------------------
class TestSet323:
    def test_2pc_team_spd_with_memosprite(self):
        """2 件：暴击率 0.13 常驻；神君在场 → 我方全体 spd +8%（景元 99×1.08=106.92、
        神君 60×1.08=64.8、队友 100×1.08=108——effect_scope=team 条件按装备者语境）."""
        eng = _jy_engine("323", 2, allies=[wearer(None, actor_id="a")])
        assert math.isclose(stats(eng, "1204")["crit_rate"], 0.13, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204")["spd"], JY_SPD * 1.08, rel_tol=1e-9)
        assert math.isclose(stats(eng, "1204_lord")["spd"], 60 * 1.08, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["spd"], 108.0, rel_tol=1e-9), "我方全体含队友"

    def test_2pc_spd_falls_off_without_memosprite(self):
        """2 件：神君离场 → 全队速度回落（忆灵在场=持续条件，非触发型）."""
        eng = _jy_engine("323", 2, allies=[wearer(None, actor_id="a")])
        eng.dismiss_summon_actor("1204_lord")
        assert math.isclose(stats(eng, "1204")["spd"], JY_SPD, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["spd"], 100.0, rel_tol=1e-9)

    def test_4pc_no_increment(self):
        """4 件：无 4pc——与 2 件全等（单件光环天然单份=「无法叠加」单装备者口径）."""
        eng = _jy_engine("323", 4, allies=[wearer(None, actor_id="a")])
        assert math.isclose(stats(eng, "1204")["spd"], JY_SPD * 1.08, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["spd"], 108.0, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 324 天国@直播间（SP 消耗窗口计数）
# ---------------------------------------------------------------------------
def _324_engine(pieces):
    lead_actions = [
        action("basic", action_id="w_basic"),
        {"action_id": "w_s1", "name": "战技1", "action_type": "skill",
         "target_type": "single", "damage_type": "fire", "scaling": [{"atk": 1.0}],
         "skill_point_cost": 1},
        {"action_id": "w_s2", "name": "战技2", "action_type": "skill",
         "target_type": "single", "damage_type": "fire", "scaling": [{"atk": 1.0}],
         "skill_point_cost": 2},
        {"action_id": "w_s3", "name": "战技3", "action_type": "skill",
         "target_type": "single", "damage_type": "fire", "scaling": [{"atk": 1.0}],
         "skill_point_cost": 3}]
    return make_engine(team(
        wearer(relics=relic_slots("324", pieces), actions=lead_actions),
        wearer(None, actor_id="a")))


class TestSet324:
    def test_2pc_single_skill_3sp(self):
        """2 件：一次消耗 3 点（战技3）→ 按点计数 3 层达标 → 暴伤 0.5+0.16+0.32=0.98、
        持续 3 回合；计数件触发后即摘."""
        eng = _324_engine(2)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.66, rel_tol=1e-9), "触发前只 2pc"
        cast(eng, "w", "w_s3")
        assert "SET_324_SP_TRACK" not in mods(eng, "w"), "达标后计数件摘除"
        assert math.isclose(mods(eng, "w")["SET_324_CRITDMG"].duration, 3.0), "持续 3 回合"
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.98, rel_tol=1e-9)

    def test_2pc_accumulate_2plus1(self):
        """2 件：同窗 2 点+1 点累计达标（战技2→战技1）→ 0.98."""
        eng = _324_engine(2)
        cast(eng, "w", "w_s2")
        assert "SET_324_CRITDMG" not in mods(eng, "w"), "2 点未达标"
        cast(eng, "w", "w_s1")
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.98, rel_tol=1e-9), "同窗累计 3 点"

    def test_2pc_cross_turn_window_reset(self):
        """2 件：消耗 1 点 → 任意回合结束计数清零 → 再耗 1 点仍不达标（0.66 不变）——
        「同一回合内」窗口按任意回合末重置."""
        eng = _324_engine(2)
        cast(eng, "w", "w_s1")
        assert math.isclose(mods(eng, "w")["SET_324_SP_TRACK"].stacks, 1.0)
        emit(eng, "on_turn_end", actor="a")
        assert "SET_324_SP_TRACK" not in mods(eng, "w"), "回合窗关闭清零"
        cast(eng, "w", "w_s1")
        assert "SET_324_CRITDMG" not in mods(eng, "w"), "跨窗不累加"
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.66, rel_tol=1e-9)

    def test_2pc_sp_gain_not_counted(self):
        """2 件：产点（普攻 +1）不计入消耗计数."""
        eng = _324_engine(2)
        cast(eng, "w", "w_basic")
        assert "SET_324_SP_TRACK" not in mods(eng, "w")

    def test_4pc_no_increment(self):
        """4 件：无 4pc——与 2 件全等."""
        eng = _324_engine(4)
        cast(eng, "w", "w_s3")
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.98, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 326 千星荟萃之城
# ---------------------------------------------------------------------------
_KILL_STAGE = stage(dummy(1, name="硬假人"), dummy(2, hp=100, name="纸假人"),
                    dummy(3, hp=100, name="纸假人2"))


class TestSet326:
    def test_2pc_follow_up_atk_buff(self):
        """2 件：装备者施放追击 → atk +24%（1240）持续 2 回合；再放刷新不叠层；
        队友追击不触发（EN「the wearer uses Follow-Up ATK」——staging 漏收效果 A 已补）."""
        eng = _fua_engine("326", 2)
        cast(eng, "a", "a_fua")
        assert "SET_326_2PC_ATK" not in mods(eng, "w"), "队友追击不发"
        cast(eng, "w", "w_fua")
        assert math.isclose(mods(eng, "w")["SET_326_2PC_ATK"].duration, 2.0)
        assert math.isclose(stats(eng, "w")["atk"], 1240.0, rel_tol=1e-9)
        cast(eng, "w", "w_fua")
        assert math.isclose(stats(eng, "w")["atk"], 1240.0, rel_tol=1e-9), "刷新不叠层"

    def test_2pc_kill_team_critdmg(self):
        """2 件：敌方被消灭 → 我方全体暴伤 +12%（0.62）战中常驻；再杀不叠加
        （「该效果无法叠加」——has_modifier 单判闸）."""
        eng = _fua_engine("326", 2, st=_KILL_STAGE)
        cast(eng, "w", "w_basic", target="e2")
        assert not eng.state.actors["e2"].alive, "纸假人被击杀"
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.62, rel_tol=1e-9)
        assert math.isclose(stats(eng, "a")["crit_dmg"], 0.62, rel_tol=1e-9), "我方全体"
        cast(eng, "a", "a_basic", target="e3")
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.62, rel_tol=1e-9), "二次击杀不叠加"

    def test_4pc_no_increment(self):
        """4 件：无 4pc——与 2 件全等."""
        eng = _fua_engine("326", 4)
        cast(eng, "w", "w_fua")
        assert math.isclose(stats(eng, "w")["atk"], 1240.0, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 327 坠星启航地（开拓同行分组）
# ---------------------------------------------------------------------------
class TestSet327:
    def test_2pc_both_companions(self):
        """2 件（装备者+另一队友均挂 trailblaze_companions 分组）：暴击率 0.13、
        暴伤 0.5+0.32=0.82."""
        eng = make_engine(team(_companion("w", "327", 2), _companion("a")))
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.13, rel_tol=1e-9)
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.82, rel_tol=1e-9)

    def test_2pc_only_wearer_companion(self):
        """2 件（仅装备者挂分组）：count_team(group) = 1 < 2 → 暴伤不加（0.5）."""
        eng = make_engine(team(_companion("w", "327", 2), wearer(None, actor_id="a")))
        assert math.isclose(stats(eng, "w")["crit_rate"], 0.13, rel_tol=1e-9), "暴击率无条件"
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5, rel_tol=1e-9)
        assert "SET_327_TRAILBLAZE_CRIT_DMG" not in mods(eng, "w")

    def test_2pc_wearer_not_companion(self):
        """2 件（装备者未挂分组、两名队友挂了）：in_group($self) 不成立 → 暴伤不加."""
        eng = make_engine(team(wearer(relics=relic_slots("327", 2)),
                               _companion("a"), _companion("b")))
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.5, rel_tol=1e-9), "装备者须同为同行"

    def test_4pc_no_increment(self):
        """4 件：无 4pc——与 2 件全等."""
        eng = make_engine(team(_companion("w", "327", 4), _companion("a")))
        assert math.isclose(stats(eng, "w")["crit_dmg"], 0.82, rel_tol=1e-9)


# ---------------------------------------------------------------------------
# 328 寰宇生研院（能量上限溢出映射）
# ---------------------------------------------------------------------------
class TestSet328:
    def test_2pc_below_threshold(self):
        """2 件（max_energy 100 < 200）：不挂增伤件（dmg_bonus.all 0）."""
        eng = relic_engine("328", 2)
        assert "SET_328_2PC_DMG" not in mods(eng, "w")
        assert math.isclose(stats(eng, "w")["dmg_bonus"].get("all", 0.0), 0.0, rel_tol=1e-9)

    def test_2pc_linear_and_cap(self):
        """2 件：max_energy 260 → (260-200)×0.2%=0.12；400 → 钳 0.32（溢出 160 点封顶）."""
        eng = relic_engine("328", 2, stats={"max_energy": 260})
        assert math.isclose(stats(eng, "w")["dmg_bonus"]["all"], 0.12, rel_tol=1e-9)
        eng2 = relic_engine("328", 2, stats={"max_energy": 400})
        assert math.isclose(stats(eng2, "w")["dmg_bonus"]["all"], 0.32, rel_tol=1e-9), "硬上限"
