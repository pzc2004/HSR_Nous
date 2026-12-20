"""L3 装备级对拍·残部收官波（扩展②续四）：首批 6+4（equipment.py）、 批量波 25+14（equipment_batch.py）、专光扫荡 22（equipment_batch2.py）、残部续波 37…。

三方比对口径见 `tests/_crosscheck_kit.py` 与 `scripts/crosscheck/crosscheck.mts`。
"""
from __future__ import annotations


import pytest

from hsr_nous.sim.state import Modifier

from tests._crosscheck_kit import (AC_ATK, BL_ATK_W, BL_HP_W, BREAK_BASE_10, BREAK_BASE_10_PHY, BREAK_BASE_10_WIND, CA_CD, CA_CR, CA_HP, CA_Q, CY_ATK_W, CY_WIND, GP_ATK_W, GP_CZ, GP_DEF_W, GP_ICE, HK_ATK, HK_CZ, HT_ATK, LC_ATK_W, LC_CZ, PH_ATK, REL_TOL, RT_CD, RT_CR, RT_SPD, SA_ATK_W, SA_CZ, SP_ATK, SP_CD, SP_CD_P30, SP_CR, SP_EL, YL_ATK_W, YL_CR, Z, ZR, Z_CA_CRIT, Z_CY, Z_PH, _POLICY, _acheron_opt, _arm_enemy, _bl, _break_amounts, _ca_opt, _cast, _clean_knots, _compiled, _cy_opt, _dummy_atk, _eff, _el, _emit, _fire_ult, _fire_ult_yunli, _fragile_toughness, _gp_opt, _herta_opt, _hit_amounts, _hits_of, _lc, _lc55_opt, _make_logged, _member_build, _opt_blade, _opt_hook, _opt_sampo, _opt_sparxie, _opt_yunli, _pha_opt, _pin_banger, _pin_pool_gain, _ratio_opt, _relic, _rt_panel, _summon_nw, _sunday_skill, _turn_start, _ult, _ult_at, optimizer_driver, run_optimizer)
# ---------------------------------------------------------------------------
# 口径常数（本批新增；载体既有常数从各波文件复用）
# ---------------------------------------------------------------------------

# 光锥白值（fixture base_stats 终审值；仅 atk/hp/def 进手算锚的才列）
LC23008_ATK = 582.1199999999999
LC23026_ATK = 635.04
LC23027_ATK = 582.1199999999999
LC23030_ATK = 582.1199999999999
LC23033_ATK = 582.1199999999999
LC23036_ATK = 635.04
LC23036_HP = 1058.4
LC23037_ATK = 635.04
LC23040_ATK = 529.2
LC23040_HP = 1270.08
LC23049_ATK = 529.2
LC23049_HP = 1164.2399999999998
LC23053_ATK = 582.1199999999999
LC23054_ATK = 529.2
LC23057_ATK = 476.28
LC23058_ATK = 635.04
LC23059_ATK = 423.36
LC23060_ATK = 635.04
LC23061_ATK = 635.04
LC23062_ATK = 635.04
LC23062_HP = 952.56
LC24003_ATK = 529.2
LC24006_ATK = 529.2
LC21008_ATK = 476.28
LC21016_ATK, LC21016_DEF = 370.44000000000005, 396.9
LC21030_ATK, LC21030_DEF = 370.44000000000005, 529.2
LC21045_ATK = 476.28
LC21047_ATK = 476.28
LC21050_ATK = 476.28
LC21050_HP = 846.72
LC21053_ATK = 370.44000000000005
LC21053_DEF = 529.2
LC21057_ATK = 529.2
LC21057_HP = 1058.4
LC21064_ATK = 476.28
LC21065_ATK = 529.2
LC22006_ATK = 476.28
LC22006_HP = 846.72
LC22007_ATK = 476.28
LC21004_ATK = 423.36
LC21035_ATK = 423.36
LC21035_HP = 1058.4
LC20023_ATK = 370.44000000000005
LC20024_ATK = 317.52

# 云璃/刃共用：物理属性（23030 云璃）/风属性（23062 刃）击破基准
BREAK_BASE_10_ICE = BREAK_BASE_10                     # 冰 scaling=1.0
BREAK_BASE_10_IMAG = BREAK_BASE_10 * 0.5              # 虚数 scaling=0.5（rulebook ）


# ---------------------------------------------------------------------------
# 对方侧场景模子（本批载体扩展版；LC 白值并入 base（ATK_P 换算基数）/
# 面板（终值），属性段钉 attacker——同前几波口径）
# ---------------------------------------------------------------------------

def _yunli_opt(action: str, *, lc_atk: float = 0.0, equipment=None, cond=None,
               extra_attacker=None):
    """云璃对方场景（_opt_yunli 装备扩展版；LC 白值并入 base/attacker 双写）."""
    sc = _opt_yunli(action, cond=cond)
    white = YL_ATK_W + lc_atk
    sc["base"]["atk"] = white
    sc["attacker"]["atk"] = white * 1.28
    sc["attacker"].update(extra_attacker or {})
    if equipment is not None:
        sc["equipment"] = equipment
    return sc


def _blade_opt(action: str, *, lc_atk: float = 0.0, lc_hp: float = 0.0,
               equipment=None, cond=None, extra_attacker=None, base_energy=None):
    """刃对方场景（_opt_blade 装备扩展版；LC 白值并入 base——刃 HP 基数=角色+光锥
    白值（HP_P 换算基数），atk 面板只作回显；base_energy 槽=对方终结技能量读口）."""
    sc = _opt_blade(action, cond=cond)
    sc["base"]["atk"] = BL_ATK_W + lc_atk
    if lc_hp:
        sc["base"]["hp"] = BL_HP_W + lc_hp
        sc["attacker"]["hp"] = (BL_HP_W + lc_hp) * 1.28
    sc["attacker"].update(extra_attacker or {})
    if base_energy is not None:
        sc["base_energy"] = base_energy
    if equipment is not None:
        sc["equipment"] = equipment
    return sc


def _hook_opt(action: str, *, equipment=None, cond=None, extra_attacker=None):
    """虎克对方场景（_opt_hook 装备扩展版；行迹 atk 28% 换算基数含 LC 白值——
    本波遗器件无 LC，白值不动）."""
    sc = _opt_hook(action, cond=cond)
    sc["attacker"].update(extra_attacker or {})
    if equipment is not None:
        sc["equipment"] = equipment
    return sc


def _sampo_opt(action: str, *, lc_atk: float = 0.0, equipment=None, cond=None,
               extra_attacker=None):
    """桑博对方场景（_opt_sampo 装备扩展版；LC 白值并入 base/attacker 双写——
    行迹 atk 28% 换算基数含 LC）."""
    sc = _opt_sampo(action, cond=cond)
    white = SA_ATK_W + lc_atk
    sc["base"]["atk"] = white
    sc["attacker"]["atk"] = white * 1.28
    sc["attacker"].update(extra_attacker or {})
    if equipment is not None:
        sc["equipment"] = equipment
    return sc


def _sparxie_opt(action: str, *, lc_atk: float = 0.0, equipment=None, cond=None,
                 extra_attacker=None):
    """火花对方场景（_opt_sparxie 装备扩展版；LC 白值并入 base/attacker 双写）."""
    sc = _opt_sparxie(action, cond=cond)
    white = SP_ATK + lc_atk
    sc["base"]["atk"] = white
    sc["attacker"]["atk"] = white
    sc["attacker"].update(extra_attacker or {})
    if equipment is not None:
        sc["equipment"] = equipment
    return sc


# ===========================================================================
# 光锥对拍——智识载体（黑塔 1013；面板 = 白值，Z=0.5×0.9×1.025）
# ===========================================================================

class TestLC23033Ninjutsu:
    """忍法帖•缭乱破魔 S1（黑塔）：常驻 BE 60%（对方控制器全空=未建模——
    21031 先例；雷遁回能半无伤害读出随挂不测）."""

    def test_be_panel_and_break(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _member_build("1013", lc="23033"), "ice",
            enemies=_fragile_toughness("ice")))
        _cast(eng, "1013", "101301")
        ours = _hit_amounts(log, source="1013")
        breaks = _break_amounts(log, "1013")
        white = HT_ATK + LC23033_ATK
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "basic", atk=white, extra_attacker={"be": 0.6},
            equipment=_lc("23033", "Erudition", {})))

        hand = 1.0 * white * Z
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方基线（BE 无直伤消费）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1013")["break_effect"] == pytest.approx(0.6, rel=REL_TOL)
        assert theirs["stats"]["be"] == pytest.approx(0.6, rel=REL_TOL), "BE 面板互对"
        assert breaks[0] == pytest.approx(BREAK_BASE_10_ICE * 1.6, rel=REL_TOL), (
            "我方击破段（BE 60% 池）vs 手算——对方 kind=character 无击破段不可见")


class TestLC23037UnreachableVeil:
    """向着不可追问处 S1（黑塔）：常驻 CR 12%（属性段）+ 终结技后战技/终结技
    增伤 60%（#3=140 能量闸——黑塔 max_energy=110<140 回能半两侧同灭列注）."""

    def test_crit_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1013", lc="23037"), "ice"))
        _cast(eng, "1013", "101301")
        ours = _hit_amounts(log, source="1013")
        white = HT_ATK + LC23037_ATK
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "basic", atk=white, extra_attacker={"cr": 0.17},
            equipment=_lc("23037", "Erudition", {"skillUltDmgBoost": False})))

        hand = 1.0 * white * 0.5 * 0.9 * (1 + 0.17 * 0.5)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CR 12% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_ult_skill_boost_window(self, optimizer_driver):
        """当次大招钉 S1（我方 on_ultimate 结算后挂=当次不吃；对方开关恒开）→
        1.60；大招后战技比等."""
        eng, log = _make_logged(_compiled(_member_build("1013", lc="23037"), "ice"))
        eng.state.actors["e1"].current_hp = 0.4 * eng.pipeline.effective_stats(
            eng.state.actors["e1"])["hp"]   # 打残隔离黑塔 HP≥50% 增伤件（大招后战技段）
        white = HT_ATK + LC23037_ATK
        cz = 1 + 0.17 * 0.5
        _ult(eng, "1013", "101303", 120.0)
        ours_ult = _hit_amounts(log, source="1013")
        theirs_ult = run_optimizer(optimizer_driver, _herta_opt(
            "ult", atk=white, extra_attacker={"cr": 0.17},
            equipment=_lc("23037", "Erudition", {"skillUltDmgBoost": True})))

        assert ours_ult == pytest.approx([2.0 * white * 0.5 * 0.9 * cz], rel=REL_TOL), (
            "我方当次大招（无增伤段）vs 手算")
        assert theirs_ult["hits"][0]["damage"] / ours_ult[0] == pytest.approx(
            1.6, rel=REL_TOL)

        _cast(eng, "1013", "101302")
        ours = _hit_amounts(log, source="1013")[1]          # [0]=当次大招段
        hand = 1.0 * white * 0.5 * 0.9 * cz * 1.6
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方大招后战技（+60%）vs 手算"
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "skill", atk=white, extra_attacker={"cr": 0.17},
            equipment=_lc("23037", "Erudition", {"skillUltDmgBoost": True})))
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC23060StarNight:
    """当一颗星照亮夜空 S1（黑塔）：常驻 def_pen 32%（对方同值自件）；叠层半
    （助战技→追击/终结技增伤）需 assist 载体——在册 51 角色仅 1510 有助战技
    （1510 终结技已改建双模式，R-HN1 余段数读法不阻助战链），本波不拍列注."""

    def test_def_pen(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1013", lc="23060"), "ice"))
        _cast(eng, "1013", "101301")
        ours = _hit_amounts(log, source="1013")
        white = HT_ATK + LC23060_ATK
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "basic", atk=white,
            equipment=_lc("23060", "Erudition", {"sailStacks": 0})))

        def_multi = 100 / (100 * (1 - 0.32) + 100)
        hand = 1.0 * white * def_multi * 0.9 * 1.025
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方 def_pen 32% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert theirs["hits"][0]["breakdown"]["defMulti"] == pytest.approx(
            def_multi, rel=REL_TOL)


class TestLC23061FlickeringStars:
    """星火悄然闪耀 S1（黑塔）：常驻 CR 18%（属性段）+ 战技增伤 72%/全队
    def_pen 20%（radiant 半 2026-10-12 已落地——逐角色×回合耗点记账
    +快照阈值授予；本波场景单发耗 1 未达阈值双方同灭，S2 比值钉维持；阈值
    触发/回合窗钉在 test_lc_erudition_e2e）."""

    def test_crit_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1013", lc="23061"), "ice"))
        _cast(eng, "1013", "101301")
        ours = _hit_amounts(log, source="1013")
        white = HT_ATK + LC23061_ATK
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "basic", atk=white, extra_attacker={"cr": 0.23},
            equipment=_lc("23061", "Erudition", {"radiantCrown": False})))

        hand = 1.0 * white * 0.5 * 0.9 * (1 + 0.23 * 0.5)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CR 18% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_skill_divergence(self, optimizer_driver):
        """S2 结构差（已落地但本场景未达阈值）：radiant 半 2026-10-12
        落地（逐角色×回合耗点记账+快照阈值授予）——黑塔单发耗 1 < 4 我方不触发
        → 钉 true：对方/我方 = 1.72×(100/180)/0.5 ≈ 1.911111."""
        eng, log = _make_logged(_compiled(_member_build("1013", lc="23061"), "ice"))
        eng.state.actors["e1"].current_hp = 0.4 * eng.pipeline.effective_stats(
            eng.state.actors["e1"])["hp"]   # 打残隔离黑塔 HP≥50% 增伤件
        _cast(eng, "1013", "101302")
        ours = _hit_amounts(log, source="1013")[0]
        white = HT_ATK + LC23061_ATK
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "skill", atk=white, extra_attacker={"cr": 0.23},
            equipment=_lc("23061", "Erudition", {"radiantCrown": True})))

        assert ours == pytest.approx(1.0 * white * 0.5 * 0.9 * 1.115, rel=REL_TOL), (
            "我方无 radiant 段 vs 手算")
        ratio = 1.72 * (100 / (100 * (1 - 0.2) + 100)) / 0.5
        assert theirs["hits"][0]["damage"] / ours == pytest.approx(ratio, rel=REL_TOL)


class TestLC21045AfterCharmonyFall:
    """谐乐静默之后 S1（黑塔）：常驻 BE 28% + 终结技后 spd 8%（2 回合）."""

    def test_be_panel_and_break(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _member_build("1013", lc="21045"), "ice",
            enemies=_fragile_toughness("ice")))
        _cast(eng, "1013", "101301")
        ours = _hit_amounts(log, source="1013")
        breaks = _break_amounts(log, "1013")
        white = HT_ATK + LC21045_ATK
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "basic", atk=white, extra_attacker={"be": 0.28},
            equipment=_lc("21045", "Erudition", {"spdBuff": False})))

        hand = 1.0 * white * Z
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方基线 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1013")["break_effect"] == pytest.approx(0.28, rel=REL_TOL)
        assert theirs["stats"]["be"] == pytest.approx(0.28, rel=REL_TOL), "BE 面板互对"
        assert breaks[0] == pytest.approx(BREAK_BASE_10_ICE * 1.28, rel=REL_TOL), (
            "我方击破段（BE 28% 池）vs 手算")

    def test_spd_after_ult(self, optimizer_driver):
        """大招后 spd 面板互对（对方 SPD_P 8% 同值——速度无伤害消费）."""
        eng, log = _make_logged(_compiled(_member_build("1013", lc="21045"), "ice"))
        _ult(eng, "1013", "101303", 120.0)
        assert "LC_21045_SPD_UP_AFTER_ULT" in eng.state.actors["1013"].modifiers
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "basic", atk=HT_ATK + LC21045_ATK,
            equipment=_lc("21045", "Erudition", {"spdBuff": True})))
        assert theirs["stats"]["spd"] == pytest.approx(100 * 1.08, rel=REL_TOL), (
            "对方 SPD_P 8% 面板回显")


# ===========================================================================
# 光锥对拍——巡猎载体（真理医生 1305；面板 = 白值×1.28 行迹）
# ===========================================================================

class TestLC23027SailingSecondLife:
    """驶向第二次生命 S1（真理医生）：常驻 BE 60% + BE≥150% 闸 spd 12%（两侧
    BE 面板 0.6 未达同灭）；击破无视防御半【已落地 2026-10-12——scoped def_pen
    'break' 路由限定；对方 BREAK 标签 DEF_PEN——kind=character 无击破段不可见，
    23050 先例】钉 false 列注 S3."""

    def test_be_panel_and_break(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _member_build("1305", lc="23027"), "imaginary",
            enemies=_fragile_toughness("imaginary")))
        _cast(eng, "1305", "130501")
        ours = _hit_amounts(log, source="1305")
        breaks = _break_amounts(log, "1305")
        theirs = run_optimizer(optimizer_driver, _ratio_opt(
            "basic", lc_atk=LC23027_ATK, extra_attacker={"be": 0.6},
            equipment=_lc("23027", "Hunt",
                          {"breakDmgDefShred": False, "spdBuffConditional": True})))

        hand = 1.0 * _rt_panel(LC23027_ATK) * ZR
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方基线 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1305")["break_effect"] == pytest.approx(0.6, rel=REL_TOL)
        assert theirs["stats"]["be"] == pytest.approx(0.6, rel=REL_TOL), "BE 面板互对"
        assert breaks[0] == pytest.approx(BREAK_BASE_10_IMAG * 1.6 * (10 / 9), rel=REL_TOL), (
            "我方击破段（BE 60% 池 + 落地后穿透 20%——def 区 100/180）vs 手算"
            "——S3 对方击破穿透段不可见列注")


# ===========================================================================
# 光锥对拍——毁灭载体（云璃 1221 / 刃 1205；物理/风）
# ===========================================================================

class TestLC23030DanceAtSunset:
    """落日时起舞 S1（云璃）：常驻 CD 36%（属性段）+ 终结技后【焰舞】追击增伤
    36%×N（钳 2；受击概率提高半无伤害读出随挂不测）."""

    def test_crit_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1221", lc="23030"), "physical"))
        _cast(eng, "1221", "122101")
        ours = _hit_amounts(log, source="1221")
        white = YL_ATK_W + LC23030_ATK
        theirs = run_optimizer(optimizer_driver, _yunli_opt(
            "basic", lc_atk=LC23030_ATK, extra_attacker={"cd": 0.86},
            equipment=_lc("23030", "Destruction", {"fuaDmgStacks": 0})))

        hand = 1.0 * white * 1.28 * 0.5 * 0.9 * (1 + YL_CR * 0.86)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CD 36% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_firedance_fua(self, optimizer_driver):
        """S-结构差（分类口径）：焰舞=追击桶件，但我方云璃 Cull 归 ultimate 标签
        （fixture ③ 官方归 Ultimate DMG 域）不吃 follow_up 桶——对方 Cull=FUA
        标签吃 FUA BOOST 72% → 对方/我方恰为 1.72（双方 Parry CD 1.5+LC 0.36
        同池同值）."""
        eng, log = _make_logged(_compiled(
            _member_build("1221", lc="23030"), "physical",
            enemies=_dummy_atk("e1", "physical")))
        _arm_enemy(eng)
        _fire_ult_yunli(eng)
        assert "LC_23030_FIREDANCE" in eng.state.actors["1221"].modifiers
        log.clear()
        _cast(eng, "e1", "e_hit", target="1221")
        ours = _hit_amounts(log, source="1221")
        white = YL_ATK_W + LC23030_ATK
        cz = 1 + YL_CR * (1.5 + 0.36)               # Parry CD 1.5 + LC CD 0.36
        theirs = run_optimizer(optimizer_driver, _yunli_opt(
            "fua", lc_atk=LC23030_ATK, extra_attacker={"cd": 0.86},
            cond={"blockActive": True},
            equipment=_lc("23030", "Destruction", {"fuaDmgStacks": 2})))

        hand = 6.52 * white * 1.28 * 0.5 * 0.9 * cz
        assert len(ours) == 7, "Cull 主段+追加 6 段"
        assert sum(ours) == pytest.approx(hand, rel=REL_TOL), (
            "我方 Cull（ultimate 标签，焰舞不吃）vs 手算")
        assert theirs["hits"][0]["damage"] / sum(ours) == pytest.approx(
            1.72, rel=REL_TOL), "分类结构差：对方 FUA 标签吃焰舞 72% vs 我方 ultimate 标签不吃"


class TestLC23062IAmAsYouBehold:
    """所见即我 S1（刃）：常驻 ATK 18%/回能 10%（属性段面板锚——刃伤害 HP 基数
    不吃 ATK）+ 终结技增伤 min(max_energy×0.2%, 72%)（刃 130 → 26%；对方读
    base_energy 场景槽同式）+【王的娱乐】暴伤 24%（对方 mutual FullTeam CD
    同值——driver LC mutual 折主 C 口径，双方常驻互对）."""

    def test_atk_panel_basic(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1205", lc="23062"), "wind"))
        _cast(eng, "1205", "1120501")
        ours = _hit_amounts(log, source="1205")
        theirs = run_optimizer(optimizer_driver, _blade_opt(
            "basic", lc_atk=LC23062_ATK, lc_hp=LC23062_HP,
            equipment=_lc("23062", "Destruction",
                          {"ultimateEnergyDmgBoost": False,
                           "kingsEntertainment": True})))

        hp = (BL_HP_W + LC23062_HP) * 1.28          # 刃 HP 基数=角色+光锥白值×行迹
        hand = 0.5 * hp * 0.5 * 0.9 * (1 + 0.17 * 0.74)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方普攻（娱乐 CD 24%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_ult_energy_boost(self, optimizer_driver):
        """终结技 tally 链（战技+强化普攻预叠 0.4×Max → HP 设 50% 差量 +0.1——
        legacy_1300 先例）→ 大招总和大乐透：我方双段（主 1.5+tally 0.6）vs 对方
        折叠 2.10 单发（段数差总和互对）；增伤池 1.4+0.26 双方同值."""
        eng, log = _make_logged(_compiled(_member_build("1205", lc="23062"), "wind"))
        st = eng.state.actors["1205"]
        _cast(eng, "1205", "1120502")               # tally 0.3 / hp 0.7
        _cast(eng, "1205", "1120508")               # tally 0.4 / hp 0.6
        log.clear()
        _fire_ult(eng, "1205", "1120503", energy=130.0)
        ours = _hit_amounts(log, source="1205")
        theirs = run_optimizer(optimizer_driver, _blade_opt(
            "ult", lc_atk=LC23062_ATK, lc_hp=LC23062_HP,
            cond={"enhancedStateActive": True, "hpPercentLostTotal": 0.5},
            base_energy=130.0,
            equipment=_lc("23062", "Destruction",
                          {"ultimateEnergyDmgBoost": True,
                           "kingsEntertainment": True})))

        boost = 0.4 + 0.26                          # HELLSCAPE 0.4 + LC 终结技增伤 0.26
        hp = (BL_HP_W + LC23062_HP) * 1.28
        hand = _bl(1.5 + 1.2 * 0.5, hp=hp, cz=1 + 0.17 * 0.74, boost=boost)
        assert len(ours) == 2, "主段+tally 段（对方折叠单发——段数差）"
        assert sum(ours) == pytest.approx(hand, rel=REL_TOL), "我方大招总和 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert sum(ours) == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), (
            "总和双方互对（段数差）")
        assert theirs["hits"][0]["breakdown"]["dmgBoostMulti"] == pytest.approx(
            1 + boost, rel=REL_TOL), "对方增伤池回显 1.66"


# ===========================================================================
# 光锥对拍——虚无载体（黄泉 1308 / 希露瓦 1103）
# ===========================================================================

class TestLC23059ReforgedInHellfire:
    """灼尽炼狱的新骸 S1（黄泉）：常驻 HP 30%（属性段）+【炼狱】暴伤 30%
    （我方 fixture 炼狱=空标记件——受暴击伤半未落地；对方 CD_BOOST 30%
    自件+team 件——driver LC mutual 折主 C 同吃）."""

    def test_hp_panel_baseline(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1308", lc="23059"), "thunder"))
        _clean_knots(eng)
        _cast(eng, "1308", "130801")
        ours = _hit_amounts(log, source="1308")
        white = AC_ATK + LC23059_ATK
        theirs = run_optimizer(optimizer_driver, _acheron_opt(
            "basic", atk=white, extra_attacker={"hp": 1125.432 * 1.3},
            equipment=_lc("23059", "Nihility", {"purgatoryState": False})))

        hand = 1.0 * white * Z
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方基线 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_purgatory_divergence(self, optimizer_driver):
        """S4 结构差：炼狱暴伤（我方空标记件=半未落地）→ 钉 true：对方/我方
        = (1+0.05×1.1)/1.025 ≈ 1.029268（对方自件+team 双 CD_BOOST 30% 同吃
        ——driver LC mutual 折主 C 口径）."""
        eng, log = _make_logged(_compiled(_member_build("1308", lc="23059"), "thunder"))
        _clean_knots(eng)
        _cast(eng, "1308", "130801")
        ours = _hit_amounts(log, source="1308")[0]
        white = AC_ATK + LC23059_ATK
        theirs = run_optimizer(optimizer_driver, _acheron_opt(
            "basic", atk=white, extra_attacker={"hp": 1125.432 * 1.3},
            equipment=_lc("23059", "Nihility", {"purgatoryState": True})))

        assert ours == pytest.approx(1.0 * white * Z, rel=REL_TOL), (
            "我方无炼狱数值段 vs 手算")
        assert theirs["hits"][0]["damage"] / ours == pytest.approx(
            (1 + 0.05 * 1.1) / 1.025, rel=REL_TOL)


class TestLC24003SolitaryHealing:
    """孤独的疗愈 S1（桑博——虚无命途门：希露瓦智识吃不上的教训）：常驻
    BE 40%（属性段）+ 终结技 DoT 增伤 24%（我方未实现——fixture 修正②；
    对方 DOT 标签 BOOST 同值）."""

    def test_be_panel_baseline(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1108", lc="24003"), "wind"))
        _cast(eng, "1108", "110801")
        ours = _hit_amounts(log, source="1108")
        white = SA_ATK_W + LC24003_ATK
        theirs = run_optimizer(optimizer_driver, _sampo_opt(
            "basic", lc_atk=LC24003_ATK, extra_attacker={"be": 0.2},
            equipment=_lc("24003", "Nihility", {"postUltDotDmgBuff": False})))

        hand = 1.0 * white * 1.28 * 0.5 * 0.9 * SA_CZ
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方基线 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1108")["break_effect"] == pytest.approx(0.2, rel=REL_TOL)
        assert theirs["stats"]["be"] == pytest.approx(0.2, rel=REL_TOL), "BE 面板互对"

    def test_dot_divergence(self, optimizer_driver):
        """S5 结构差：终结技 DoT 增伤（我方未实现）→ 钉 true：对方/我方 =
        1.24（DoT 增伤段；R-SA1 暴击区差已随双通道合并消灭、EHR 权重双方
        同口径 0.65×1.18=0.767——2026-09-22）."""
        eng, log = _make_logged(_compiled(_member_build("1108", lc="24003"), "wind"))
        _cast(eng, "1108", "110801")               # 普攻挂风化（天赋恒中档）
        log.clear()
        eng._tick_dots(eng.state.actors["e1"])     # 声明式跳伤走引擎 A 类结算
        ours = [e["amount"] for e in log
                if e.get("reason") == "dot" and e.get("source") == "1108"]
        white = SA_ATK_W + LC24003_ATK
        theirs = run_optimizer(optimizer_driver, _sampo_opt(
            "dot", lc_atk=LC24003_ATK, extra_attacker={"be": 0.2},
            equipment=_lc("24003", "Nihility", {"postUltDotDmgBuff": True})))

        hand = 0.52 * white * 1.28 * 0.5 * 0.9 * (0.65 * 1.18)   # 不暴击×0.767 期望权重
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方风化跳（无 DoT 增伤段）vs 手算"
        assert theirs["hits"][0]["damage"] / ours[0] == pytest.approx(1.24, rel=REL_TOL), (
            "对方 DoT 增伤 24%（暴击区差已消灭、EHR 权重双方同口径——净差=增伤段）")


class TestLC21008EyesOfThePrey:
    """猎物的视线 S1（桑博）：常驻 EHR 20%（属性段面板锚）+ DoT 增伤 24%
    （2026-09-22 双通道合并收官：声明式 dot_tick 增伤区读 dot_dmg_boost 桶
    （施加时刻快照）+ EHR 经 ehr_multi 期望权重——对方 standardDot 同口径，
    三方全等）."""

    def test_dot_boost(self, optimizer_driver):
        """DoT 增伤 24% + EHR 期望权重三方全等（2026-09-22 双通道合并收官——
        声明式 dot_tick 增伤区读 dot_dmg_boost 桶（快照），EHR 0.38（行迹 0.18+
        LC 0.2）经 ehr_multi 0.65×1.38=0.897 乘进跳伤；对方 standardDot 同口径，
        原「增伤 24% 双方全等+剩余 EHR×暴击区差」双因子全灭转三方全等）."""
        eng, log = _make_logged(_compiled(_member_build("1108", lc="21008"), "wind"))
        _cast(eng, "1108", "110801")               # 普攻挂风化（天赋恒中档）
        log.clear()
        eng._tick_dots(eng.state.actors["e1"])     # 声明式跳伤走引擎 A 类结算
        ours = [e["amount"] for e in log
                if e.get("reason") == "dot" and e.get("source") == "1108"]
        white = SA_ATK_W + LC21008_ATK
        theirs = run_optimizer(optimizer_driver, _sampo_opt(
            "dot", lc_atk=LC21008_ATK, extra_attacker={"effect_hit": 0.38},
            equipment=_lc("21008", "Nihility", {})))

        hand = 0.52 * white * 1.28 * 1.24 * 0.5 * 0.9 * (0.65 * 1.38)   # 增伤 1.24×期望权重 0.897
        assert ours == pytest.approx([hand], rel=REL_TOL), (
            "我方风化跳（dot_dmg_boost 桶 24% 快照 + EHR 0.38 期望权重）vs 手算")
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), (
            "对方 dot vs 手算（三方全等）")
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1108")["effect_hit"] == pytest.approx(0.38, rel=REL_TOL), (
            "EHR 面板：0.18 行迹+0.2 LC（对方 stats 无 EHR 回显键——钉面板口径列注）")


class TestLC21047ShadowedByNight:
    """黑夜如影随行 S1（真理医生——巡猎命途门）：常驻 BE 28% + 击破后 spd 8%
    （2 回合——对方 SPD_P 滑条同值，速度无伤害消费）."""

    def test_be_spd_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _member_build("1305", lc="21047"), "imaginary",
            enemies=_fragile_toughness("imaginary")))
        _cast(eng, "1305", "130501")               # 击破当次挂 spd 钩
        breaks = _break_amounts(log, "1305")
        theirs = run_optimizer(optimizer_driver, _ratio_opt(
            "basic", lc_atk=LC21047_ATK, extra_attacker={"be": 0.28},
            equipment=_lc("21047", "Hunt", {"spdBuff": True})))

        hand = 1.0 * _rt_panel(LC21047_ATK) * ZR
        ours = _hit_amounts(log, source="1305")
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方基线 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1305")["break_effect"] == pytest.approx(0.28, rel=REL_TOL)
        assert theirs["stats"]["be"] == pytest.approx(0.28, rel=REL_TOL), "BE 面板互对"
        assert breaks[0] == pytest.approx(BREAK_BASE_10_IMAG * 1.28, rel=REL_TOL), (
            "我方击破段（BE 28% 池）vs 手算")
        assert "LC_21047_SPD" in eng.state.actors["1305"].modifiers, "击破挂 spd 钩"
        assert _eff(eng, "1305")["spd"] == pytest.approx(RT_SPD * 1.08, rel=REL_TOL)
        assert theirs["stats"]["spd"] == pytest.approx(RT_SPD * 1.08, rel=REL_TOL), (
            "spd 面板互对（对方 SPD_P 8% 同值——速度无伤害消费）")


# ===========================================================================
# 光锥对拍——存护载体（杰帕德 1104；Grit 防转攻 0.35×DEF 经 on_turn_start 活读）
# ===========================================================================

def _gp_shield_hand(def_panel: float, bonus: float) -> float:
    """杰帕德终结技护盾手算（110403 lv10：def×0.45+600——shield param 槽；
    shield_bonus 池乘算）."""
    return (def_panel * 0.45 + 600.0) * (1 + bonus)


class TestLC21016TrendOfUniversalMarket:
    """宇宙市场趋势 S1（杰帕德）：常驻 DEF 16%（属性段——Grit 转化读出）+
    受击挂【灼烧】（100% 固定概率 expected 恒生效）→ 敌方回合开始跳 def×40%
    火伤（对方控制器全空=未建模，我方 vs 手算单钉——21031 先例）."""

    def test_def_and_burn(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1104", lc="21016"), "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})   # Grit 挂载
        white_def = GP_DEF_W + LC21016_DEF
        def_panel = white_def * (1.125 + 0.16)           # DEF_P 池加算（行迹 12.5%+LC 16%）
        atk = GP_ATK_W + LC21016_ATK + 0.35 * def_panel  # LC 攻击白值并面板 + Grit 转化
        theirs = run_optimizer(optimizer_driver, _gp_opt(
            "basic", extra_base={"atk": GP_ATK_W + LC21016_ATK, "def": white_def},
            extra_attacker={"atk": GP_ATK_W + LC21016_ATK, "def": def_panel},
            equipment=_lc("21016", "Preservation", {})))
        _cast(eng, "1104", "110401")
        ours = _hit_amounts(log, source="1104")

        hand = 1.0 * atk * 0.5 * 0.9 * GP_CZ * (1 + GP_ICE)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方 DEF 16%（Grit 转化）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

        # 灼烧链：受击（敌方源 100% 概率）→ 敌方回合开始跳 def×40% 火伤
        _emit(eng, "after_being_hit", {"target": "1104", "source": "e1"})
        assert "LC_21016_BURN" in eng.state.actors["e1"].modifiers
        log.clear()
        _turn_start(eng, "e1")
        ticks = _hit_amounts(log, source="1104")
        burn_hand = def_panel * 0.4 * 0.5 * 0.9 * 0.8 * GP_CZ   # 火伤 vs 冰敌抗性 0.8
        assert ticks == pytest.approx([burn_hand], rel=REL_TOL), (
            "我方灼烧跳（def×40%，对方未建模基线列注非病）vs 手算")


class TestLC21030ThisIsMe:
    """这就是我啦！S1（杰帕德）：常驻 DEF 16%（属性段——Grit 转化读出）+
    终结技附加基础伤害 DEF×60%（base_dmg_add 通道正例；
    对方控制器 TODO 未实现空壳——我方 vs 手算单钉列注；杰帕德终结技=护盾
    行动无伤害段，附加伤害半在册 carrier 无读出，不单拍）."""

    def test_def_grit(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1104", lc="21030"), "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})   # Grit 挂载
        white_def = GP_DEF_W + LC21030_DEF
        def_panel = white_def * (1.125 + 0.16)
        atk = GP_ATK_W + LC21030_ATK + 0.35 * def_panel  # LC 攻击白值并面板 + Grit 转化
        theirs = run_optimizer(optimizer_driver, _gp_opt(
            "basic", extra_base={"atk": GP_ATK_W + LC21030_ATK, "def": white_def},
            extra_attacker={"atk": GP_ATK_W + LC21030_ATK, "def": def_panel},
            equipment=_lc("21030", "Preservation", {})))
        _cast(eng, "1104", "110401")
        ours = _hit_amounts(log, source="1104")

        hand = 1.0 * atk * 0.5 * 0.9 * GP_CZ * (1 + GP_ICE)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方 DEF 16%（Grit 转化）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1104")["def_"] == pytest.approx(def_panel, rel=REL_TOL)


class TestLC21053JourneyForeverPeaceful:
    """愿旅途永远坦然 S1（杰帕德）：常驻 shield_bonus 12%（对方 OutputTag.SHIELD
    BOOST 同值——盾值我方 vs 手算单钉，128 先例）+ 我方增伤半未实现（team 光环
    无通道）→ 对方 dmgBoost mutual FullTeam BOOST 12% 钉 S6."""

    def test_shield_bonus(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1104", lc="21053"), "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})   # Grit 挂载
        white_def = GP_DEF_W + LC21053_DEF
        def_panel = white_def * 1.125
        _fire_ult(eng, "1104", "110403", energy=100.0)
        shields = eng.state.actors["1104"].shields
        assert len(shields) == 1
        assert shields[0].remaining == pytest.approx(
            _gp_shield_hand(def_panel, 0.12), rel=REL_TOL), (
            "我方护盾（×1.12 池——对方 ULT_SHIELD 技种未注册，单钉 128 先例）")

    def test_dmg_boost_divergence(self, optimizer_driver):
        """S6 结构差：持盾增伤（我方 team 光环无通道）→ 钉 true：对方/我方
        = (1+GP_ICE+0.12)/(1+GP_ICE)（对方 12% 与我方行迹冰伤同池加算）."""
        eng, log = _make_logged(_compiled(_member_build("1104", lc="21053"), "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})
        white_def = GP_DEF_W + LC21053_DEF
        def_panel = white_def * 1.125
        atk = GP_ATK_W + LC21053_ATK + 0.35 * def_panel  # LC 攻击白值并面板 + Grit 转化
        theirs = run_optimizer(optimizer_driver, _gp_opt(
            "basic", extra_base={"atk": GP_ATK_W + LC21053_ATK, "def": white_def},
            extra_attacker={"atk": GP_ATK_W + LC21053_ATK, "def": def_panel},
            equipment=_lc("21053", "Preservation",
                          {"shieldBoost": True, "dmgBoost": True})))
        _cast(eng, "1104", "110401")
        ours = _hit_amounts(log, source="1104")[0]

        assert ours == pytest.approx(
            1.0 * atk * 0.5 * 0.9 * GP_CZ * (1 + GP_ICE), rel=REL_TOL), (
            "我方无增伤段 vs 手算")
        assert theirs["hits"][0]["damage"] / ours == pytest.approx(
            (1 + GP_ICE + 0.12) / (1 + GP_ICE), rel=REL_TOL)


# ===========================================================================
# 光锥对拍——丰饶载体（罗刹 1203；面板 = 白值×1.28 行迹；普攻 1.0 虚数 lv6）
# ===========================================================================

class TestLC23008EchoesOfTheCoffin:
    """棺的回响 S1（罗刹）：常驻 ATK 24%（属性段——对方控制器仅 teammate SPD
    半（mutual 链不拍），atk 段走属性段双方同值；受击回能/大招 SPD 半无伤害
    读出随挂不测）."""

    def test_atk_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1203", lc="23008"), "imaginary"))
        _cast(eng, "1203", "120301")
        ours = _hit_amounts(log, source="1203")
        white = LC_ATK_W + LC23008_ATK
        atk = white * (1.28 + 0.24)                  # ATK_P 池加算（行迹 28%+LC 24%）
        theirs = run_optimizer(optimizer_driver, _lc55_opt(
            "basic", lc_atk=LC23008_ATK, extra_attacker={"atk": atk},
            equipment=_lc("23008", "Abundance", {"postUltSpdBuff": False})))

        hand = 1.0 * atk * 0.5 * 0.9 * LC_CZ
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 ATK 24% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert theirs["stats"]["atk"] == pytest.approx(atk, rel=REL_TOL), (
            "对方 atk 面板回显（ATK_P 池加算口径）")


# ===========================================================================
# 光锥对拍——同谐载体（刻律德菈 1412；面板 = 白值×1.18 行迹；
# CR 1.05 封顶 1.0 → 期望恒 1.5）
# ===========================================================================

class TestLC23026FlowingNightglow:
    """夜色流光溢彩 S1（刻律德菈）：咏叹调回能叠层（无伤害读出随挂不测）+
    终结技后【华彩】自身 atk 48%+全队 all_dmg 24%（对方自件 ATK_P+mutual
    FullTeam BOOST 同值——driver LC mutual 折主 C 口径）."""

    def test_cadenza_window(self, optimizer_driver):
        """S7 结构差（口径）：华彩 atk 48% 双方同挂（对方自件 ATK_P——比等）；
        全队 all_dmg 24%——对方 teammateEffects 只对队友穿戴调用（真实管线
        comboStateTransform.ts:196——主 C 穿戴不折主 C），我方单人队 team 件
        折自身 → 大招后普攻对方/我方 = (1+CY_WIND+0.24)/(1+CY_WIND)；
        当次大招对方另吃 atk 48%（我方结算后挂=当次不吃）→ 1.66/1.18."""
        eng, log = _make_logged(_compiled(_member_build("1412", lc="23026"), "wind"))
        white = CY_ATK_W + LC23026_ATK
        _ult_at(eng, "1412", "141203", 130.0, "1412")
        ours_ult = _hit_amounts(log, source="1412")
        assert "LC_23026_CADENZA_ATK" in eng.state.actors["1412"].modifiers
        theirs_ult = run_optimizer(optimizer_driver, _cy_opt(
            "ult", lc_atk=LC23026_ATK,
            equipment=_lc("23026", "Harmony",
                          {"cantillationStacks": 0, "cadenzaActive": True})))

        assert ours_ult == pytest.approx(
            [2.4 * white * 1.18 * (1 + CY_WIND) * Z_CY], rel=REL_TOL), (
            "我方当次大招（无华彩段）vs 手算")
        assert theirs_ult["hits"][0]["damage"] / ours_ult[0] == pytest.approx(
            1.66 / 1.18, rel=REL_TOL), "当次大招：对方自件 atk 48% 生效 vs 我方未挂"

        _cast(eng, "1412", "141201")
        ours = _hit_amounts(log, source="1412")[1]      # [0]=当次大招段
        atk_panel = white * 1.66
        # 行迹 atkToCd 公式差（S-结构差②）：我方连续式 (atk-2000)×0.0018 vs
        # 对方 floor 阶梯 0.18×floor((atk-2000)/100)（S12 连续 vs floor 同族）——
        # 2084.9 档：我方 0.15283 vs 对方 0（batch3 各件 atk<2000 未触档，本件首实例）
        cd_ours = 0.5 + (atk_panel - 2000) * 0.0018
        hand = 1.0 * atk_panel * (1 + CY_WIND + 0.24) * 0.5 * 0.9 * (1 + 1.0 * cd_ours)
        assert ours == pytest.approx(hand, rel=REL_TOL), (
            "我方大招后普攻（华彩+atkToCd 连续档）vs 手算")
        theirs = run_optimizer(optimizer_driver, _cy_opt(
            "basic", lc_atk=LC23026_ATK,
            equipment=_lc("23026", "Harmony",
                          {"cantillationStacks": 0, "cadenzaActive": True})))
        # S7 复合钉：team 件口径（对方 1.224 vs 我方 1.464）× atkToCd 公式差
        # （对方 critMulti 1.5 floor 档 vs 我方 1.652825 连续档）
        assert theirs["hits"][0]["breakdown"]["dmgBoostMulti"] == pytest.approx(
            1.224, rel=REL_TOL), "对方 team 件不折主 C（增伤池回显自证）"
        assert theirs["hits"][0]["breakdown"]["critMulti"] == pytest.approx(
            1.5, rel=REL_TOL), "对方 atkToCd floor 档（2084.9 → floor 0）回显自证"
        assert theirs["hits"][0]["damage"] / ours == pytest.approx(
            (1.224 * 1.5) / (1.464 * (1 + cd_ours)), rel=REL_TOL), (
            "S7 复合：team 件口径 × atkToCd 连续 vs floor")
        assert theirs["stats"]["atk"] == pytest.approx(white * 1.66, rel=REL_TOL), (
            "对方华彩 ATK_P 48% 面板回显（双方同值）")


class TestLC22007TomorrowTogether:
    """未来，有我们一起 S1（刻律德菈）：常驻 CD 12%（属性段）+ 终结技后全队
    欢愉度 8%（对方 mutual FullTeam ELATION 同值——刻律无欢愉伤读出，欢愉度
    面板回显互对列注）."""

    def test_cd_panel_and_elation_echo(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1412", lc="22007"), "wind"))
        white = CY_ATK_W + LC22007_ATK
        _ult_at(eng, "1412", "141203", 130.0, "1412")
        assert "LC_22007_TEAM_ELATION" in eng.state.actors["1412"].modifiers
        _cast(eng, "1412", "141201")
        ours = _hit_amounts(log, source="1412")[1]
        theirs = run_optimizer(optimizer_driver, _cy_opt(
            "basic", lc_atk=LC22007_ATK, extra_attacker={"cd": 0.62},
            equipment=_lc("22007", "Harmony", {"elationBuff": True})))

        hand = 1.0 * white * 1.18 * (1 + CY_WIND) * 0.5 * 0.9 * (1 + 1.0 * 0.62)
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方常驻 CD 12% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1412")["elation"] == pytest.approx(0.08, rel=REL_TOL)
        assert theirs["stats"]["elation"] == pytest.approx(0.08, rel=REL_TOL), (
            "欢愉度面板互对（对方 mutual FullTeam ELATION 8% 同值）")


class TestLC21004MemoriesOfThePast:
    """记忆中的模样 S1（刻律德菈）：常驻 BE 28%（属性段）+ 行动回能（无伤害
    读出随挂不测）."""

    def test_be_panel_and_break(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _member_build("1412", lc="21004"), "wind",
            enemies=_fragile_toughness("wind")))
        _cast(eng, "1412", "141201")
        ours = _hit_amounts(log, source="1412")
        breaks = _break_amounts(log, "1412")
        white = CY_ATK_W + LC21004_ATK
        theirs = run_optimizer(optimizer_driver, _cy_opt(
            "basic", lc_atk=LC21004_ATK, extra_attacker={"be": 0.28},
            equipment=_lc("21004", "Harmony", {})))

        hand = 1.0 * white * 1.18 * (1 + CY_WIND) * Z_CY
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方基线 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1412")["break_effect"] == pytest.approx(0.28, rel=REL_TOL)
        assert theirs["stats"]["be"] == pytest.approx(0.28, rel=REL_TOL), "BE 面板互对"
        assert breaks[0] == pytest.approx(BREAK_BASE_10_WIND * 1.28, rel=REL_TOL), (
            "我方击破段（BE 28% 池）vs 手算")


# ===========================================================================
# 光锥对拍——记忆载体（遐蝶 1407；普攻 0.5×HP 量子；死龙链 140703 新蕊钉满
# 实打——遗世冥域 res_pen 0.2（×1.2 抗区）+ 怒啸 0.1（增伤池）两侧同挂）
# ===========================================================================

def _ca_hand(hp: float, pool: float, cz: float = Z_CA_CRIT) -> float:
    """遐蝶普攻手算（0.5×HP×增伤池×0.5×0.9×期望暴击×1.2 抗区——死龙在场场）."""
    return 0.5 * hp * pool * 0.5 * 0.9 * cz * 1.2


class TestLC23036TimeWovenIntoGold:
    """将光阴织成黄金 S1（遐蝶）：基础速度 +12（属性段）+【织金】暴伤 9%×N
    （钳 6，行动命中后叠）+ 满层普攻增伤 9%×6（对方 CD+BASIC BOOST 同值——
    双方叠层窗口内当次不吃）."""

    def test_brocade_stacks(self, optimizer_driver):
        """普攻 ×7：#7 @6 层（我方逐发叠层——当次不吃；对方 brocadeStacks=6
        滑条直接满档）比等."""
        eng, log = _make_logged(_compiled(_member_build("1407", lc="23036"), "quantum"))
        _summon_nw(eng)
        hp_panel = CA_HP + LC23036_HP
        for _ in range(7):
            _cast(eng, "1407", "140701")
        basics = _hits_of(log, source="1407", action_type="basic")
        assert len(basics) == 7
        got = basics[6]
        assert eng.state.actors["1407"].modifiers["LC_23036_BROCADE"].stacks == 6

        cd = CA_CD + 6 * 0.09
        cz = 1 + CA_CR * cd
        pool = 1 + CA_Q + 0.1 + 0.54
        theirs = run_optimizer(optimizer_driver, _ca_opt(
            "basic", lc_hp=LC23036_HP,
            equipment=_lc("23036", "Remembrance",
                          {"brocadeStacks": 6, "maxStacksBasicDmgBoost": True})))
        hand = _ca_hand(hp_panel, pool, cz)
        assert got == pytest.approx(hand, rel=REL_TOL), "我方普攻 @6 层织金 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert got == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert theirs["stats"]["cd"] == pytest.approx(cd, rel=REL_TOL), (
            "对方织金 CD 面板回显")


class TestLC23040MakeFarewellsBeautiful:
    """让告别，更美一些 S1（遐蝶）：常驻 HP 30%（属性段）+ 耗血后【冥花】
    def_pen 30% 2回合（对方 DEF_PEN SelfAndMemosprite 同值）."""

    def test_hp_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1407", lc="23040"), "quantum"))
        _summon_nw(eng)
        _cast(eng, "1407", "140701")
        ours = _hit_amounts(log, source="1407")
        hp_panel = (CA_HP + LC23040_HP) * 1.3          # HP_P 30% 属性段（对方钉面板）
        theirs = run_optimizer(optimizer_driver, _ca_opt(
            "basic", lc_hp=LC23040_HP, extra_attacker={"hp": hp_panel},
            equipment=_lc("23040", "Remembrance", {"deathFlower": False})))

        hand = _ca_hand(hp_panel, 1 + CA_Q + 0.1)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方基线（HP 属性段）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_death_flower_window(self, optimizer_driver):
        """事件前钉 S8（我方 on_hp_decrease 结算后挂=事件前不吃；对方恒开）→
        def 区比 1.176471；事件后比等（耗血事件同时叠荒芜 1 层——对方
        talentDmgStacks=1 双方同挂）."""
        eng, log = _make_logged(_compiled(_member_build("1407", lc="23040"), "quantum"))
        _summon_nw(eng)
        hp_panel = (CA_HP + LC23040_HP) * 1.3
        _cast(eng, "1407", "140701")
        first = _hit_amounts(log, source="1407")[0]
        sc = _ca_opt(
            "basic", lc_hp=LC23040_HP, extra_attacker={"hp": hp_panel},
            equipment=_lc("23040", "Remembrance", {"deathFlower": True}))
        theirs = run_optimizer(optimizer_driver, sc)

        assert first == pytest.approx(_ca_hand(hp_panel, 1 + CA_Q + 0.1),
                                      rel=REL_TOL), "我方事件前普攻（无冥花）vs 手算"
        def_multi = 100 / (100 * (1 - 0.3) + 100)
        assert theirs["hits"][0]["damage"] / first == pytest.approx(
            def_multi / 0.5, rel=REL_TOL), "S8：对方恒开冥花 def 区自证"

        _emit(eng, "on_hp_decrease",
              {"target": "1407", "reason": "drain", "amount": 100.0})
        assert "LC_23040_DEATH_FLOWER" in eng.state.actors["1407"].modifiers
        _cast(eng, "1407", "140701")
        second = _hit_amounts(log, source="1407")[1]
        sc2 = _ca_opt(
            "basic", lc_hp=LC23040_HP, extra_attacker={"hp": hp_panel},
            equipment=_lc("23040", "Remembrance", {"deathFlower": True}))
        sc2["conditionals"]["talentDmgStacks"] = 1      # 耗血荒芜 1 层双方同挂
        theirs2 = run_optimizer(optimizer_driver, sc2)
        hand = (0.5 * hp_panel * (1 + CA_Q + 0.1 + 0.2) * def_multi * 0.9
                * Z_CA_CRIT * 1.2)
        assert second == pytest.approx(hand, rel=REL_TOL), (
            "我方事件后普攻（冥花+荒芜 1 层）vs 手算")
        assert theirs2["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs2["hits"][0]["damage"], rel=REL_TOL)


class TestLC23049ToEvernightsStars:
    """致长夜的星光 S1（遐蝶）：常驻 HP 30%（属性段）+ 忆灵行动后【夜色】
    自身 all_dmg 30%（对方 BOOST SelfAndMemosprite 同值）."""

    def test_night_self_dmg(self, optimizer_driver):
        """死龙在场 + 忆灵技（1140702）→【夜色】→ 遐蝶普攻比等（忆灵 def_pen
        半对方 mutual Memosprite 槽 driver 无忆灵队友不拍列注）."""
        eng, log = _make_logged(_compiled(_member_build("1407", lc="23049"), "quantum"))
        _summon_nw(eng)
        _cast(eng, "1407_netherwing", "1140702")       # 忆灵技 → 夜色标记
        assert "LC_23049_NIGHT" in eng.state.actors["1407"].modifiers
        _cast(eng, "1407", "140701")
        ours = _hit_amounts(log, source="1407")
        hp_panel = (CA_HP + LC23049_HP) * 1.3          # HP_P 30% 属性段（对方钉面板）
        sc = _ca_opt(
            "basic", lc_hp=LC23049_HP, extra_attacker={"hp": hp_panel},
            equipment=_lc("23049", "Remembrance", {"defPen": False, "dmgBoost": True}))
        sc["conditionals"]["talentDmgStacks"] = 1      # 忆灵技耗血荒芜 1 层双方同挂
        theirs = run_optimizer(optimizer_driver, sc)

        hand = _ca_hand(hp_panel, 1 + CA_Q + 0.1 + 0.3 + 0.2)   # 夜色 0.3+荒芜 0.2
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方夜色普攻（+30%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21050VictoryInABlink:
    """胜利只在朝夕间 S1（遐蝶）：常驻 CD 12%（属性段）；忆灵 ally 指向技
    触发全队增伤 8%——死龙忆灵技指敌不触发（ally 指向忆灵技载体缺，
    batch3 案列注），对方 mutual FullTeam BOOST 同值亦不拍."""

    def test_crit_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1407", lc="21050"), "quantum"))
        _summon_nw(eng)
        _cast(eng, "1407", "140701")
        ours = _hit_amounts(log, source="1407")
        hp_panel = CA_HP + LC21050_HP
        cd = CA_CD + 0.12
        cz = 1 + CA_CR * cd
        theirs = run_optimizer(optimizer_driver, _ca_opt(
            "basic", lc_hp=LC21050_HP, extra_attacker={"cd": cd},
            equipment=_lc("21050", "Remembrance", {"teamDmgBuff": False})))

        hand = _ca_hand(hp_panel, 1 + CA_Q + 0.1, cz)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CD 12% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21057TheFlowerRemembers:
    """花儿不会忘记 S1（遐蝶）：常驻 CD 24%（属性段）；忆灵暴伤半对方
    Memosprite CD_BOOST 槽（死龙无暴伤读出列注）钉 false 双方同灭."""

    def test_crit_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1407", lc="21057"), "quantum"))
        _summon_nw(eng)
        _cast(eng, "1407", "140701")
        ours = _hit_amounts(log, source="1407")
        hp_panel = CA_HP + LC21057_HP
        cd = CA_CD + 0.24
        cz = 1 + CA_CR * cd
        theirs = run_optimizer(optimizer_driver, _ca_opt(
            "basic", lc_hp=LC21057_HP, extra_attacker={"cd": cd},
            equipment=_lc("21057", "Remembrance", {"memoCdBoost": False})))

        hand = _ca_hand(hp_panel, 1 + CA_Q + 0.1, cz)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CD 24% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC22006FlyIntoAPinkTomorrow:
    """飞向粉色的明天 S1（遐蝶）：常驻 CD 12%（属性段）+ 全队 all_dmg 8%
    （对方 mutual FullTeam BOOST 同值——driver LC mutual 折主 C 口径；
    强化普攻 60% 半我方未实现（8007/8008 链 batch3 案）钉 false）."""

    def test_crit_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1407", lc="22006"), "quantum"))
        _summon_nw(eng)
        _cast(eng, "1407", "140701")
        ours = _hit_amounts(log, source="1407")
        hp_panel = CA_HP + LC22006_HP
        cd = CA_CD + 0.12
        cz = 1 + CA_CR * cd
        theirs = run_optimizer(optimizer_driver, _ca_opt(
            "basic", lc_hp=LC22006_HP, extra_attacker={"cd": cd},
            equipment=_lc("22006", "Remembrance",
                          {"dmgBoost": False, "enhancedBasicBoost": False})))

        hand = _ca_hand(hp_panel, 1 + CA_Q + 0.1, cz)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CD 12% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_team_dmg_both_gated(self, optimizer_driver):
        """全队增伤 8%：双方同门控（我方 8007/8008 双 id 门=官方「开拓者•记忆
        装备时」；对方控制器亦硬编码 8007/8008 门——comboStateTransform 主 C
        穿戴不折主 C 同口径）→ 遐蝶场双方同灭比等."""
        eng, log = _make_logged(_compiled(_member_build("1407", lc="22006"), "quantum"))
        _summon_nw(eng)
        _cast(eng, "1407", "140701")
        ours = _hit_amounts(log, source="1407")
        hp_panel = CA_HP + LC22006_HP
        cd = CA_CD + 0.12
        cz = 1 + CA_CR * cd
        theirs = run_optimizer(optimizer_driver, _ca_opt(
            "basic", lc_hp=LC22006_HP, extra_attacker={"cd": cd},
            equipment=_lc("22006", "Remembrance",
                          {"dmgBoost": True, "enhancedBasicBoost": False})))

        hand = _ca_hand(hp_panel, 1 + CA_Q + 0.1, cz)
        assert ours == pytest.approx([hand], rel=REL_TOL), (
            "我方无全队增伤段（门控双方同灭）vs 手算")
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21035WhatIsReal:
    """何物为真 S1（罗刹——丰饶命途门）：常驻 BE 24%（属性段面板锚；受击
    治疗半无伤害读出随挂不测）."""

    def test_be_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1203", lc="21035"), "imaginary"))
        _cast(eng, "1203", "120301")
        ours = _hit_amounts(log, source="1203")
        white = LC_ATK_W + LC21035_ATK
        atk = white * 1.28
        theirs = run_optimizer(optimizer_driver, _lc55_opt(
            "basic", lc_atk=LC21035_ATK, extra_attacker={"atk": atk, "be": 0.24},
            equipment=_lc("21035", "Abundance", {})))

        hand = 1.0 * atk * 0.5 * 0.9 * LC_CZ
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方基线 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1203")["break_effect"] == pytest.approx(0.24, rel=REL_TOL)
        assert theirs["stats"]["be"] == pytest.approx(0.24, rel=REL_TOL), "BE 面板互对"


# ===========================================================================
# 光锥对拍——欢愉载体（火花 1501；火，ATK 倍率；行迹 crit 0.12/0.133/
# elation 0.28 已并入；欢愉技 150120=21 段聚合 5.5、笑点池 30；
# 欢愉伤害=7535.107×倍率×(1+elation)×笑点乘区×期望暴击×0.5×0.9）
# ===========================================================================

def _sp_el(cz: float, *, el: float = SP_EL, vuln: float = 0.0) -> float:
    """火花欢愉技 21 段聚合手算（5.5×等级系数×(1+el)×笑点(30)×cz×0.5×0.9×易伤）."""
    return _el(5.5, 30, cz, el=el, vuln=vuln)


class TestLC21064MushyShroomys:
    """菇菇嘎嘎历险记 S1（火花）：欢愉度常驻 12%（对方未建模列注）+ 欢愉技
    挂【易伤】6%（对方 mutual FullTeam ELATION 标签 VULNERABILITY 同值——
    driver LC mutual 折主 C 口径）."""

    def test_vuln_window(self, optimizer_driver):
        """S9 复合钉（段时序——on_action 钩在主段后/追加段前发射）：首技
        0.5 主段无易伤/0.25 追加段吃易伤 6% × 常驻欢愉度差（我方 0.12 对方
        未建模）；第 2 技全段易伤自吃、只剩欢愉度差."""
        eng, log = _make_logged(_compiled(_member_build("1501", lc="21064"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        log.clear()
        _cast(eng, "1501", "150120")
        first = sum(_hit_amounts(log, source="1501"))
        white = SP_ATK + LC21064_ATK
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "elation_skill", lc_atk=LC21064_ATK,
            equipment=_lc("21064", "Elation", {"elationVulnerability": True})))

        cz = 1 + SP_CR * SP_CD_P30
        hand_first = _el(0.5, 30, cz, el=SP_EL + 0.12) + _el(
            5.0, 30, cz, el=SP_EL + 0.12, vuln=0.06)
        assert first == pytest.approx(hand_first, rel=REL_TOL), (
            "我方首技（主段无易伤/追加段吃易伤+常驻欢愉 12%）vs 手算")
        assert theirs["hits"][0]["damage"] / first == pytest.approx(
            _el(5.5, 30, cz, el=SP_EL, vuln=0.06) / hand_first, rel=REL_TOL), (
            "S9 首技：对方全段易伤恒开+无常驻欢愉度 vs 我方段时序+常驻")

        _cast(eng, "1501", "150120")
        second = sum(_hit_amounts(log, source="1501")[21:])
        hand_second = _sp_el(cz, el=SP_EL + 0.12, vuln=0.06)
        assert second == pytest.approx(hand_second, rel=REL_TOL), (
            "我方第 2 技（全段易伤自吃）vs 手算")
        assert theirs["hits"][0]["damage"] / second == pytest.approx(
            (1 + SP_EL) / (1 + SP_EL + 0.12), rel=REL_TOL), (
            "S9 第 2 技：只剩常驻欢愉度差（我方 0.12 对方未建模）")


class TestLC21065TodaysGoodLuck:
    """今日好手气 S1（火花）：常驻 CR 12%（属性段）+ 欢愉技叠层欢愉度
    12%×N（钳 2；对方 ELATION 滑条同值）."""

    def test_elation_stacks(self, optimizer_driver):
        """欢愉技 ×3 逐档钉（段时序——叠层钩在主段后/追加段前发射：
        当技 0.5 主段@n 层、0.25 追加段@min(n+1,2) 层；对方滑条全段直档）——
        @0/@1 段时序差钉复合比、@2 满层双方全等."""
        eng, log = _make_logged(_compiled(_member_build("1501", lc="21065"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        white = SP_ATK + LC21065_ATK
        cz = 1 + (SP_CR + 0.12) * SP_CD_P30
        log.clear()
        for _ in range(3):
            _cast(eng, "1501", "150120")
        ours = [sum(_hit_amounts(log, source="1501")[i * 21:(i + 1) * 21])
                for i in range(3)]
        assert eng.state.actors["1501"].modifiers["LC_21065_LUCKY_STACK"].stacks == 2

        # 段时序：@n 当技 = 0.5 主段@n 层 + 0.25 追加段@min(n+1, 2) 层
        # （叠层钩在主段后/追加段前发射——当技追加段已吃当层）
        def hand_ours(n):
            main_el = SP_EL + 0.12 * min(n, 2)
            add_el = SP_EL + 0.12 * min(n + 1, 2)
            return (_el(0.5, 30, cz, el=main_el)
                    + _el(5.0, 30, cz, el=add_el))

        for n, got in enumerate(ours):
            theirs = run_optimizer(optimizer_driver, _sparxie_opt(
                "elation_skill", lc_atk=LC21065_ATK, extra_attacker={"cr": SP_CR + 0.12},
                equipment=_lc("21065", "Elation", {"elationStacks": n})))
            hand_theirs = _sp_el(cz, el=SP_EL + 0.12 * n)
            assert got == pytest.approx(hand_ours(n), rel=REL_TOL), (
                f"我方欢愉技 @{n} 层（段时序）vs 手算")
            assert theirs["hits"][0]["damage"] == pytest.approx(hand_theirs, rel=REL_TOL)
            assert theirs["hits"][0]["damage"] / got == pytest.approx(
                hand_theirs / hand_ours(n), rel=REL_TOL), (
                f"双方复合互对 @{n} 层（对方全段直档 vs 我方段时序）")


class TestLC23053DazzledByFloweryWorld:
    """花花世界迷人眼 S1（火花）：常驻 CD 48%（属性段）+ 耗点叠层欢愉伤
    无视防御 5%×N（已落地 2026-09-23——sp_consumed 载荷叠层 + hit_stat_exprs；
    对方 DEF_PEN·ELATION 标签同值）+【推流】全队欢愉度 20%（已落地
    同窗耗点 tally≥4 授予；本批场景耗点 ≤2 未达阈值，
    elationBuff mutual 钉 false 隔离维持）."""

    def test_crit_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1501", lc="23053"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        log.clear()
        _cast(eng, "1501", "150101")
        ours = _hit_amounts(log, source="1501")
        white = SP_ATK + LC23053_ATK
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "basic", lc_atk=LC23053_ATK, extra_attacker={"cd": SP_CD + 0.48},
            equipment=_lc("23053", "Elation",
                          {"spConsumedStacks": 0, "elationBuff": False})))

        hand = 1.0 * white * 0.5 * 0.9 * (1 + SP_CR * (SP_CD_P30 + 0.48))
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CD 48% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_elation_def_pen_divergence(self, optimizer_driver):
        """S10 已收官（2026-09-23）：耗点叠层欢愉无视防御——sp_consumed 载荷槽叠
        LC_23053_SP 计数件 + hit_stat_exprs def_pen=param_6×min(stacks,4)（elation_damage
        命中域限定）落地。计数件对拍钉 4 层（叠层钩实打另测）→ 双方 0.20 穿透，三方全等."""
        eng, log = _make_logged(_compiled(_member_build("1501", lc="23053"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        eng._apply_modifier(eng.state.actors["1501"], Modifier(
            modifier_id="LC_23053_SP", name="花花世界·耗点计数", modifier_type="buff",
            stacks=4, max_stack=4, duration=0, dispellable=False))
        log.clear()
        _cast(eng, "1501", "150120")
        ours = sum(_hit_amounts(log, source="1501"))
        white = SP_ATK + LC23053_ATK
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "elation_skill", lc_atk=LC23053_ATK, extra_attacker={"cd": SP_CD + 0.48},
            equipment=_lc("23053", "Elation",
                          {"spConsumedStacks": 4, "elationBuff": False})))

        cz = 1 + SP_CR * (SP_CD_P30 + 0.48)
        def_multi = 100 / (100 * (1 - 0.20) + 100)
        hand = _sp_el(cz) * (def_multi / 0.5)
        assert ours == pytest.approx(hand, rel=REL_TOL), (
            "我方 4 层穿透场（defMulti 100/180）vs 手算")
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"

    def test_sp_consumed_stacking_mechanic(self, optimizer_driver):
        """S10 叠层钩实打（2026-09-23 落地）：战技耗 1 点 → LC_23053_SP +1
        （on_action sp_consumed 槽——实际耗点净值）；穿透件 hit_stat_exprs 随层
        求值（2 层 0.10 → defMulti 100/190）——我方 vs 手算."""
        eng, log = _make_logged(_compiled(_member_build("1501", lc="23053"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        st = eng.state.actors["1501"]
        assert "LC_23053_SP" not in st.modifiers
        _cast(eng, "1501", "150102")   # 耗 1 点 → 计数 1
        assert st.modifiers["LC_23053_SP"].stacks == 1
        _cast(eng, "1501", "150102")   # 再耗 1 点 → 计数 2
        assert st.modifiers["LC_23053_SP"].stacks == 2
        _pin_pool_gain(eng, "1501", 30.0)   # 池钉回 30（战技笑点收入隔离——palette 锚）
        log.clear()
        _cast(eng, "1501", "150120")
        ours = sum(_hit_amounts(log, source="1501"))
        cz = 1 + SP_CR * (SP_CD_P30 + 0.48)
        def_multi = 100 / (100 * (1 - 0.10) + 100)
        assert ours == pytest.approx(_sp_el(cz) * (def_multi / 0.5), rel=REL_TOL), (
            "2 层穿透场（defMulti 100/190）vs 手算")


class TestLC23054WhenSheDecidedToSee:
    """当她决定看见 S1（火花）：常驻 SPD 18%（属性段）+【上上签】暴击率
    10%+暴伤 30%（对方 mutual FullTeam CR/CD 同值——driver LC mutual 折主 C
    口径，双方常驻互对）."""

    def test_great_fortune(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1501", lc="23054"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        log.clear()
        _cast(eng, "1501", "150101")
        ours = _hit_amounts(log, source="1501")
        white = SP_ATK + LC23054_ATK
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "basic", lc_atk=LC23054_ATK,
            equipment=_lc("23054", "Elation", {"greatFortune": True})))

        hand = 1.0 * white * 0.5 * 0.9 * (1 + (SP_CR + 0.10) * (SP_CD_P30 + 0.30))
        assert ours == pytest.approx([hand], rel=REL_TOL), (
            "我方上上签双暴（CR 10%+CD 30%）vs 手算")
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC23057WelcomeCosmicCity:
    """欢迎来到银河城 S1（火花）：常驻 SPD 18%（属性段）+ 终结技笑点（对方
    未建模列注随挂不测）+ 欢愉伤无视防御 20%（我方未实现——scoped 无通道；
    对方 DEF_PEN·ELATION 标签同值）."""

    def test_elation_def_pen_divergence(self, optimizer_driver):
        """S11 已收官（2026-09-23）：欢愉无视防御 20%——LC_23057_ELATION_DEF_PEN
        常驻件（hit_condition elation_damage 路由标识）落地，双方 0.20 穿透，三方全等."""
        eng, log = _make_logged(_compiled(_member_build("1501", lc="23057"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        log.clear()
        _cast(eng, "1501", "150120")
        ours = sum(_hit_amounts(log, source="1501"))
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "elation_skill", lc_atk=LC23057_ATK,
            equipment=_lc("23057", "Elation", {"elationDefPen": True})))

        cz = 1 + SP_CR * SP_CD_P30
        def_multi = 100 / (100 * (1 - 0.20) + 100)
        hand = _sp_el(cz) * (def_multi / 0.5)
        assert ours == pytest.approx(hand, rel=REL_TOL), (
            "我方欢愉穿透场（defMulti 100/180）vs 手算")
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"


class TestLC23058UntilFlowersBloom:
    """邂逅于下一个花季 S1（火花）：常驻 CD 60%（属性段）+ ERR 公式半（无
    伤害读出随挂不测）+ 欢愉技挂敌方易伤 15%（对方 mutual FullTeam
    VULNERABILITY 同值）."""

    def test_crit_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1501", lc="23058"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        log.clear()
        _cast(eng, "1501", "150101")
        ours = _hit_amounts(log, source="1501")
        white = SP_ATK + LC23058_ATK
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "basic", lc_atk=LC23058_ATK, extra_attacker={"cd": SP_CD + 0.60},
            equipment=_lc("23058", "Elation", {"vulnerability": False})))

        hand = 1.0 * white * 0.5 * 0.9 * (1 + SP_CR * (SP_CD_P30 + 0.60))
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CD 60% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_vuln_window(self, optimizer_driver):
        """S12 结构差（段时序——on_action 钩在主段后/追加段前发射）：首技
        0.5 主段无易伤/0.25 追加段吃易伤 15%（对方 mutual 恒开全段）→ 首技
        对方/我方 = 6.325/6.25 ≈ 1.012；第 2 技全段自吃比等."""
        eng, log = _make_logged(_compiled(_member_build("1501", lc="23058"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        white = SP_ATK + LC23058_ATK
        cz = 1 + SP_CR * (SP_CD_P30 + 0.60)
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "elation_skill", lc_atk=LC23058_ATK, extra_attacker={"cd": SP_CD + 0.60},
            equipment=_lc("23058", "Elation", {"vulnerability": True})))
        log.clear()
        _cast(eng, "1501", "150120")
        first = sum(_hit_amounts(log, source="1501"))
        hand_first = _el(0.5, 30, cz, el=SP_EL) + _el(5.0, 30, cz, el=SP_EL, vuln=0.15)
        assert first == pytest.approx(hand_first, rel=REL_TOL), (
            "我方首技（主段无易伤/追加段吃易伤）vs 手算")
        assert theirs["hits"][0]["damage"] / first == pytest.approx(
            _el(5.5, 30, cz, el=SP_EL, vuln=0.15) / hand_first, rel=REL_TOL), (
            "S12 首技：对方全段易伤恒开 vs 我方段时序（6.325/6.25）")

        _cast(eng, "1501", "150120")
        second = sum(_hit_amounts(log, source="1501")[21:])
        hand = _sp_el(cz, vuln=0.15)
        assert second == pytest.approx(hand, rel=REL_TOL), "我方第 2 技（全段自吃）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC24006ElationBrimming:
    """欢愉满溢祝福 S1（火花）：常驻 ATK 20%（属性段）+ 战技/终结技对友方
    单体 → 目标欢愉度 12%（火花技能指敌无落点=双方非同挂；对方自件
    ELATION 同值）."""

    def test_atk_panel(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1501", lc="24006"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        log.clear()
        _cast(eng, "1501", "150101")
        ours = _hit_amounts(log, source="1501")
        white = SP_ATK + LC24006_ATK
        atk = white * 1.2
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "basic", lc_atk=LC24006_ATK, extra_attacker={"atk": atk},
            equipment=_lc("24006", "Elation", {"elationBuff": False})))

        hand = 1.0 * atk * 0.5 * 0.9 * (1 + SP_CR * SP_CD_P30)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 ATK 20% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_elation_divergence(self, optimizer_driver):
        """S13 结构差：欢愉度归属（我方技能指敌无落点 vs 对方自件 ELATION
        12%）→ 对方/我方 = (1+SP_EL+0.12)/(1+SP_EL)."""
        eng, log = _make_logged(_compiled(_member_build("1501", lc="24006"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        log.clear()
        _cast(eng, "1501", "150120")
        ours = sum(_hit_amounts(log, source="1501"))
        white = SP_ATK + LC24006_ATK
        atk = white * 1.2
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "elation_skill", lc_atk=LC24006_ATK, extra_attacker={"atk": atk},
            equipment=_lc("24006", "Elation", {"elationBuff": True})))

        cz = 1 + SP_CR * SP_CD_P30
        assert ours == pytest.approx(_sp_el(cz), rel=REL_TOL), (
            "我方无目标欢愉段落点 vs 手算")
        assert theirs["hits"][0]["damage"] / ours == pytest.approx(
            (1 + SP_EL + 0.12) / (1 + SP_EL), rel=REL_TOL)


class TestLC20023Sneering:
    """嗤笑 S1（火花）：阿哈时刻内欢愉度+16%（对方 actionKind==ELATION_SKILL
    门控 ELATION 同值——我方 aha_instant 窗口与对方行动门控口径差）."""

    def test_elation_divergence(self, optimizer_driver):
        """S14 结构差：阿哈窗口（我方 aha_instant 链不可达 vs 对方行动门控
        ELATION 16%）→ 对方/我方 = (1+SP_EL+0.16)/(1+SP_EL)."""
        eng, log = _make_logged(_compiled(_member_build("1501", lc="20023"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        log.clear()
        _cast(eng, "1501", "150120")
        ours = sum(_hit_amounts(log, source="1501"))
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "elation_skill", lc_atk=LC20023_ATK,
            equipment=_lc("20023", "Elation", {"elationBuff": True})))

        cz = 1 + SP_CR * SP_CD_P30
        assert ours == pytest.approx(_sp_el(cz), rel=REL_TOL), (
            "我方无阿哈窗口段（aha_instant 链不可达列注）vs 手算")
        assert theirs["hits"][0]["damage"] / ours == pytest.approx(
            (1 + SP_EL + 0.16) / (1 + SP_EL), rel=REL_TOL)


class TestLC20024LingeringTear:
    """残泪 S1（火花）：笑点≥10 时暴伤+20%（对方 CD 开关同值——笑点 30 场
    双方同闸开）."""

    def test_cd_buff(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1501", lc="20024"), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        log.clear()
        _cast(eng, "1501", "150120")
        ours = sum(_hit_amounts(log, source="1501"))
        white = SP_ATK + LC20024_ATK
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "elation_skill", lc_atk=LC20024_ATK,
            equipment=_lc("20024", "Elation", {"cdBuff": True})))

        cz = 1 + SP_CR * (SP_CD_P30 + 0.20)
        hand = _sp_el(cz)
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方笑点≥10 暴伤 20% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


# ===========================================================================
# 遗器对拍——机制族（batch3 docstring 已映射未实现的 6 件本波补齐 + 124/129/130）
# ===========================================================================

def _team_relic_build(wearer: str, set_id: str, teammate: str):
    """双成员 build·遗器版（wearer 带套装，队友只承事件不出手——_team_build2
    同形；_team_build2 第二参是光锥模板，遗器套走本助手）."""
    return {"build": {"team": [
        {"character_template": wearer, "level": 80,
         "relics": {f"slot{i}": {"set_id": set_id} for i in range(4)}},
        {"character_template": teammate, "level": 80},
    ], "policy": _POLICY}}


class TestRelic107Firesmith:
    """熔岩锻铸的火匠（虎克——自体战技载体；托帕+账账场撞 R-TP1 召唤物面板
    继承差，不取）：2pc 火伤 10% + 4pc 战技增伤 12%（双方 stat/p4x
    通道同值）+ 终结技后下一次攻击火伤 12%（我方 on_ultimate 钩=当次大招
    不吃且仅下次攻击；对方 enabled 开关恒开=近似）."""

    def test_skill_and_ult_fire_window(self, optimizer_driver):
        """首次战技钉 S15（对方恒开含当次 vs 我方钩后挂）→ 1.34/1.22；
        大招后下一次战技双方比等（均 1.34 池）."""
        eng, log = _make_logged(_compiled(
            _member_build("1109", set_id="107", pieces=4), "fire"))
        _cast(eng, "1109", "110902")               # 首次战技（灼烧伤后挂载）
        first = _hit_amounts(log, source="1109")
        theirs = run_optimizer(optimizer_driver, _hook_opt(
            "skill", cond={"targetBurned": False},
            equipment=_relic("107", 4, {"enabledFiresmithOfLavaForging": True})))

        hand_first = 2.4 * HK_ATK * (1 + 0.1 + 0.12) * 0.5 * 0.9 * HK_CZ
        assert first == pytest.approx([hand_first], rel=REL_TOL), (
            "我方首次战技（2pc+4pc，终结技火伤未挂）vs 手算")
        assert theirs["hits"][0]["damage"] / first[0] == pytest.approx(
            (1 + 0.1 + 0.12 + 0.12) / (1 + 0.1 + 0.12), rel=REL_TOL), (
            "S15：对方终结技火伤 12% 恒开 vs 我方钩后挂")

        _fire_ult(eng, "1109", "110903", energy=120.0)
        _cast(eng, "1109", "110902")               # 大招后下一次战技
        second = _hits_of(log, source="1109", action_type="skill")[1]
        hand = 2.4 * HK_ATK * (1 + 0.1 + 0.12 + 0.12) * 0.5 * 0.9 * HK_CZ
        assert second == pytest.approx(hand, rel=REL_TOL), (
            "我方大招生效后战技（+12% 火伤）vs 手算")
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestRelic119IronCavalry:
    """荡除蠹灾的铁骑（白厄）：2pc BE 16%（面板回显互对+击破段 ×1.16 vs
    手算）；4pc 击破/超击破无视防御——**未实现**（类型限定无视防御无通道）
    → 对方 p4t DEF_PEN 同灭列注（kind=character 无击破段不可见，23050 先例）."""

    def test_be_panel_and_break(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _member_build("1408", set_id="119", pieces=4), "physical",
            enemies=_fragile_toughness("physical")))
        _cast(eng, "1408", "140801")
        breaks = _break_amounts(log, "1408")
        white = PH_ATK
        theirs = run_optimizer(optimizer_driver, _pha_opt(
            "basic", equipment=_relic("119", 4, {})))

        hand = 1.0 * white * 1.5 * Z_PH
        ours = _hit_amounts(log, source="1408")
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方基线 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1408")["break_effect"] == pytest.approx(0.16, rel=REL_TOL)
        assert theirs["stats"]["be"] == pytest.approx(0.16, rel=REL_TOL), "BE 面板互对"
        assert breaks[0] == pytest.approx(BREAK_BASE_10_PHY * 1.16, rel=REL_TOL), (
            "我方击破段（BE 16% 池）vs 手算")


class TestRelic121Sacerdos:
    """重循苦旅的司铎（星期日→真理）：2pc spd 6%（面板回显互对）；4pc 对
    友方单体战技/终结技 → 目标 crit_dmg 18%×N（钳 2）——对方 value 滑条=
    self CD 简化模型（官方落点=技能目标，）；星期日战技污染件
    （增伤 30%/CR 20%）摘除回空白 slate（_clean_knots 先例）."""

    def test_4pc_two_stacks(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _team_relic_build("1313", "121", "1305"), "imaginary"))   # 星期日穿戴→真理承 stacks
        _sunday_skill(eng, "1305")                 # 星期日战技①（污染件随摘）
        _sunday_skill(eng, "1305")                 # 星期日战技②
        assert eng.state.actors["1305"].modifiers["SET_121_CRITDMG"].stacks == 2
        log.clear()
        _cast(eng, "1305", "130501")
        ours = _hit_amounts(log, source="1305")
        theirs = run_optimizer(optimizer_driver, _ratio_opt(
            "basic", equipment=_relic("121", 4, {"valueSacerdosRelivedOrdeal": 2})))

        cd = RT_CD + 2 * 0.18
        hand = 1.0 * _rt_panel() * 0.5 * 0.9 * (1 + RT_CR * cd)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方 2 层司铎 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert theirs["stats"]["cd"] == pytest.approx(cd, rel=REL_TOL), (
            "对方司铎 CD 面板回显")
        assert theirs["stats"]["spd"] == pytest.approx(RT_SPD * 1.06, rel=REL_TOL), (
            "2pc spd 面板互对（真理侧——星期日侧同通道不重复钉）")


class TestRelic125WarriorGoddess:
    """烈阳惊雷的女武神（罗刹→真理）：2pc spd 6%（面板回显互对）；4pc 治疗
    其他友方 → 【甘霖】spd 6%+全队 crit_dmg 15%（对方 enabled 开关=SPD_P 6%+
    FullTeam CD 15%+BOOST 0.15 outputBuff(CD)——OutputTag.BUFF 无命中承载=
    惰性，dmgBoostMulti 回显钉 1.0 自证）."""

    def test_4pc_rain(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _team_relic_build("1203", "125", "1305"), "imaginary"))
        eng.state.actors["1305"].current_hp = 0.5 * _eff(eng, "1305")["hp"]
        _cast(eng, "1203", "120302", target="1305")   # 罗刹战技治疗真理（半血场）
        assert "SET_125_RAIN" in eng.state.actors["1203"].modifiers
        log.clear()
        _cast(eng, "1203", "120301")
        ours = _hit_amounts(log, source="1203")
        white = LC_ATK_W
        theirs = run_optimizer(optimizer_driver, _lc55_opt(
            "basic", equipment=_relic("125", 4, {"enabledWarriorGoddessOfSunAndThunder": True})))

        cd = 0.5 + 0.15
        hand = 1.0 * white * 1.28 * 0.5 * 0.9 * (1 + 0.05 * cd)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方甘霖后普攻（CD 15%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert theirs["hits"][0]["breakdown"]["dmgBoostMulti"] == pytest.approx(
            1.0, rel=REL_TOL), "对方 outputBuff(CD) 惰性（OutputTag.BUFF 无命中承载）"


class TestRelic126Wavestrider:
    """恶海逐波的船长（星期日→真理）：2pc crit_dmg 16%（p2c）；4pc 成为队友
    技能目标叠【助力】（钳 2）→ 终结技消耗 → atk_pct 48% 1回合（当次大招
    不吃——对方 enabled 开关恒开=建模近似）→ 大招后普攻比等；当次大招钉 S16."""

    def test_4pc_help_burst(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _team_relic_build("1305", "126", "1313"), "imaginary"))
        _sunday_skill(eng, "1305")                 # 星期日战技①（污染件随摘）
        _sunday_skill(eng, "1305")                 # 星期日战技②
        assert eng.state.actors["1305"].modifiers["SET_126_HELP_STACK"].stacks == 2
        log.clear()
        _ult(eng, "1305", "130503", 140.0)
        ours_ult = _hit_amounts(log, source="1305")
        assert "SET_126_ATK_BOOST" in eng.state.actors["1305"].modifiers
        theirs = run_optimizer(optimizer_driver, _ratio_opt(
            "ult", equipment=_relic("126", 4, {"enabledWavestriderCaptain": True})))

        cd = RT_CD + 0.16                            # 2pc crit_dmg 16%（p2c 双方同挂）
        cz = 1 + RT_CR * cd
        assert ours_ult == pytest.approx([2.4 * _rt_panel() * 0.5 * 0.9 * cz],
                                         rel=REL_TOL), (
            "我方当次大招（助力未 consumed 前挂=当次不吃）vs 手算")
        assert theirs["hits"][0]["damage"] / ours_ult[0] == pytest.approx(
            1.76 / 1.28, rel=REL_TOL), "S16：对方助力 48% 恒开含当次大招"

        _cast(eng, "1305", "130501")
        ours = _hit_amounts(log, source="1305")[1]
        atk = _rt_panel() / 1.28 * 1.76
        hand = 1.0 * atk * 0.5 * 0.9 * cz
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方大招后普攻（助力 48%）vs 手算"
        theirs_basic = run_optimizer(optimizer_driver, _ratio_opt(
            "basic", equipment=_relic("126", 4, {"enabledWavestriderCaptain": True})))
        assert theirs_basic["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours == pytest.approx(theirs_basic["hits"][0]["damage"], rel=REL_TOL)


class TestRelic128SelfEnshrouded:
    """自匿星芒的隐士（杰帕德）：2pc/4pc 护盾量 +10%/+12%（对方 p2x/p4x
    SHIELD 标签 BOOST 同值——杰帕德 ULT_SHIELD 技种对方未注册，盾值我方 vs
    手算单钉）；4pc 后半「持盾友方 crit_dmg 15%」**未实现**（逐目标持盾判定
    无通道）→ 对方 enabled 开关 FullTeam CD 15%=近似 → 钉 S17."""

    def test_shield_bonus(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _member_build("1104", set_id="128", pieces=4), "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})   # Grit 挂载
        def_panel = (GP_DEF_W) * 1.125
        _fire_ult(eng, "1104", "110403", energy=100.0)
        shields = eng.state.actors["1104"].shields
        assert len(shields) == 1
        assert shields[0].remaining == pytest.approx(
            _gp_shield_hand(def_panel, 0.22), rel=REL_TOL), (
            "我方护盾（2pc 10%+4pc 12% 池——对方 ULT_SHIELD 未注册，单钉 128 先例）")

    def test_shield_cd_divergence(self, optimizer_driver):
        """S17 已收官（2026-09-23）：持盾暴伤 15%——has_shield 逐目标判定（source
        窄化=装备者提供的护盾）+ on_turn_start 懒扫描双钩落地。大招自盾 → 扫描挂
        CD 15% → 普攻双方同池，三方全等."""
        eng, log = _make_logged(_compiled(
            _member_build("1104", set_id="128", pieces=4), "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})   # Grit 挂载
        _fire_ult(eng, "1104", "110403", energy=100.0)   # 自盾（source=1104）
        _emit(eng, "on_turn_start", {"actor": "1104"})   # 懒扫描：持盾挂 CD 15%
        assert "REC_128_SHIELD_CD" in eng.state.actors["1104"].modifiers
        def_panel = GP_DEF_W * 1.125
        atk = GP_ATK_W + 0.35 * def_panel
        theirs = run_optimizer(optimizer_driver, _gp_opt(
            "basic", extra_base={"atk": GP_ATK_W, "def": GP_DEF_W},
            extra_attacker={"atk": GP_ATK_W, "def": def_panel},
            equipment=_relic("128", 4, {"enabledSelfEnshroudedRecluse": True})))
        _cast(eng, "1104", "110401")
        ours = _hit_amounts(log, source="1104")[0]

        hand = 1.0 * atk * 0.5 * 0.9 * (1 + 0.05 * 0.65) * (1 + GP_ICE)
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方持盾场（CD 0.65）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"


class TestRelic124Poet:
    """哀歌覆国的诗人（遐蝶）：2pc 量子 10%（对方 p2c 元素门控同值）；4pc
    spd-8%（双方 stat 通道同值）+ 速度<95/110 暴击 32%/20%（我方有效面板档
    vs 对方 x.c.a 平速档——driver set_threshold_spd 场景槽直钉同读数，
    语义差）→ 普攻比等."""

    def test_spd_tier_crit(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _member_build("1407", set_id="124", pieces=4), "quantum"))
        # 大行迹「倒置的火炬」HP≥50% 速度+40% 与 4pc -8% 同池（1+0.4-0.08=1.32）
        # ——半血场摘掉行迹档：有效速度 95×0.92=87.4 → <95 档（CR 32%）
        eng.state.actors["1407"].current_hp = 0.4 * _eff(eng, "1407")["hp"]
        assert _eff(eng, "1407")["spd"] == pytest.approx(95 * 0.92, rel=REL_TOL)
        _cast(eng, "1407", "140701")
        ours = _hit_amounts(log, source="1407")
        sc = _ca_opt(
            "basic", lc_hp=0.0,
            equipment=_relic("124", 4, {}))
        sc["conditionals"]["memospriteActive"] = False    # 无死龙场（抗区/怒啸两侧同灭）
        sc["conditionals"]["teamDmgBoost"] = False
        sc["set_threshold_spd"] = 95 * 0.92               # 对方 x.c.a 平速档直钉
        theirs = run_optimizer(optimizer_driver, sc)

        cr = CA_CR + 0.32
        cz = 1 + cr * CA_CD
        hand = 0.5 * CA_HP * (1 + CA_Q + 0.1) * 0.5 * 0.9 * cz   # 2pc 量子 10% 同挂
        assert ours == pytest.approx([hand], rel=REL_TOL), (
            "我方速度<95 档（暴击 32%）vs 手算")
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert theirs["stats"]["cr"] == pytest.approx(cr, rel=REL_TOL), (
            "对方诗人速度档 CR 面板回显（set_threshold_spd 槽实证）")


class TestRelic129MagicalGirl:
    """闪耀功勋的魔法少女（火花）：2pc crit_dmg 16%（双方 stat 通道同值）；
    4pc 欢愉伤无视防御 10%（已落地 2026-09-23）+ 每累计 5 笑点额外无视 1%×N
    钳 10（已落地 2026-10-12——rec_129_punch_tally 累计（装备侧
    custom_resources）+ hit_stat_exprs min(//5,10)×1% 命中域折算；池钉 30→6 层
    双场钉法）→ 欢愉技钉 S18 全条收官."""

    def test_2pc_crit_dmg(self, optimizer_driver):
        eng, log = _make_logged(_compiled(
            _member_build("1501", set_id="129", pieces=4), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        log.clear()
        _cast(eng, "1501", "150101")
        ours = _hit_amounts(log, source="1501")
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "basic", equipment=_relic("129", 4, {"valueEverGloriousMagicalGirl": 0})))

        hand = 1.0 * SP_ATK * 0.5 * 0.9 * (1 + SP_CR * (SP_CD_P30 + 0.16))
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方 2pc 暴伤 16% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_4pc_elation_def_pen(self, optimizer_driver):
        """S18 已收官（2026-09-23）：欢愉无视防御 10% 基础半——REC_129_ELATION_DEF_PEN
        常驻件（hit_condition elation_damage 路由标识）落地。叠层半已收官（2026-10-12）：「每累计获得 5 笑点额外无视 1%×N（钳 10）」= rec_129_punch_tally
        累计（on_resource_gain 正向获得全量——装备侧 custom_resources 通道下发）+
        hit_stat_exprs min(tally // 5, 10)×1% 命中域折算。双场钉法：池钉 30（进战 1+
        统发 29）→ 累计 30 → 6 层 → 双方 0.16 穿透，三方全等."""
        eng, log = _make_logged(_compiled(
            _member_build("1501", set_id="129", pieces=4), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        assert eng.state.actors["1501"].resources.get("rec_129_punch_tally") == 30.0, (
            "累计笑点 = 池钉全量（进战 1 + 统发 29）")
        log.clear()
        _cast(eng, "1501", "150120")
        ours = sum(_hit_amounts(log, source="1501"))
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "elation_skill",
            equipment=_relic("129", 4, {"valueEverGloriousMagicalGirl": 6})))

        cz = 1 + SP_CR * (SP_CD_P30 + 0.16)          # 2pc 暴伤 16% 双方同挂
        def_multi = 100 / (100 * (1 - 0.16) + 100)   # 0.10 基础 + 0.06 叠层（6 层）
        hand = _sp_el(cz) * (def_multi / 0.5)
        assert ours == pytest.approx(hand, rel=REL_TOL), (
            "我方 16% 穿透场（defMulti 100/184）vs 手算")
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"


class TestRelic130Diviner:
    """应天涉远的卜者（火花）：2pc spd 6%（双方 stat 通道同值）；4pc 速度≥
    120/160 暴击 10%/18%（欢愉载体面版 spd<120 档不可达——tier CR 未拍
    列注；set_threshold_spd 槽由 124 实证）+ 首次欢愉技全队欢愉度 10%
    （对方 enabled 开关恒开=当次即吃；我方 on_action 结算后挂=当次不吃）
    → 第 2 发欢愉技比等；首技钉 S19."""

    def test_first_elation_window(self, optimizer_driver):
        """首技钉 S19（段时序——on_action 钩在主段后/追加段前发射：首技
        0.5 主段无欢愉/0.25 追加段吃 10%；对方 enabled 恒开全段）→ 首技复合
        比；第 2 发全段自吃比等."""
        eng, log = _make_logged(_compiled(
            _member_build("1501", set_id="130", pieces=4), "fire"))
        _pin_pool_gain(eng, "1501", 30.0)
        _pin_banger(eng, "1501", 60.0)
        theirs = run_optimizer(optimizer_driver, _sparxie_opt(
            "elation_skill",
            equipment=_relic("130", 4, {"enabledDivinerOfDistantReach": True})))
        log.clear()
        _cast(eng, "1501", "150120")
        first = sum(_hit_amounts(log, source="1501"))
        cz = 1 + SP_CR * SP_CD_P30
        hand_first = _el(0.5, 30, cz, el=SP_EL) + _el(5.0, 30, cz, el=SP_EL + 0.10)
        assert first == pytest.approx(hand_first, rel=REL_TOL), (
            "我方首技（主段无欢愉/追加段吃 10%）vs 手算")
        assert theirs["hits"][0]["damage"] / first == pytest.approx(
            _sp_el(cz, el=SP_EL + 0.10) / hand_first, rel=REL_TOL), (
            "S19 首技：对方 enabled 恒开全段 vs 我方段时序")

        _cast(eng, "1501", "150120")
        second = sum(_hit_amounts(log, source="1501")[21:])
        hand = _sp_el(cz, el=SP_EL + 0.10)
        assert second == pytest.approx(hand, rel=REL_TOL), "我方第 2 发（欢愉自吃）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
