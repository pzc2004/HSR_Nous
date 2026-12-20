"""L2 角色级对拍（名册扩拍第六波）：老角色批量扫荡① 1000-1100 号段—— 娜塔莎 1105（物理/丰饶，basic-only 治疗族）/ 白露 1211（雷/丰饶…。

三方比对口径见 `tests/_crosscheck_kit.py` 与 `scripts/crosscheck/crosscheck.mts`。
"""
from __future__ import annotations

import math

import pytest

from tests._crosscheck_kit import (BL_CZ, BL_DEF, BL_HP, BL_SPD, GP_ATK_W, GP_CZ, GP_DEF, GP_ICE, HK_ATK, HK_CZ, REL_TOL, SA_ATK, SA_CZ, SW_ATK, SW_DEF, SW_HP, SW_SPD, _POLICY, _bl, _cast, _dummy, _fire_ult, _hit_amounts, _inject, _make_logged, _opt_gepard, _opt_hook, _opt_sampo, _solo_build, _solo_compiled, _stage, _turn_start, optimizer_driver, run_optimizer)
from tests._kit import compile_build, stats

# ---------------------------------------------------------------------------
# 我方侧引擎件（前几波同模——本文件自足，不跨 test 文件 import 波次件）
# ---------------------------------------------------------------------------


def _solo_build(cid, *, eidolon: int = 0):
    member = {"character_template": cid, "level": 80}
    if eidolon:
        member["eidolon"] = eidolon
    return {"build": {"team": [member], "policy": _POLICY}}


def _solo_compiled(cid, *, enemies):
    return compile_build(_solo_build(cid), _stage(enemies))


def _fire_ult(eng, owner, aid, *, energy=None, target=None):
    """钉资源开大（前几波同模；blast/aoe 单体敌目标经 target 钉选择器）."""
    st = eng.state.actors[owner]
    if energy is not None:
        st.current_energy = energy
    if target is not None:
        tgt = eng.state.actors[target]
        eng.decision.select_target = lambda actor_state, action_type, candidates, engine: (
            tgt if tgt in candidates else (candidates[0] if candidates else None))
    ult = next(a for a in eng.actions_by_actor[owner] if a.action_id == aid)
    assert eng._fire_ultimate(st, ult) is True



# ---------------------------------------------------------------------------
# 口径常数（两侧钉死；fixture base_stats 白值，行迹聚合按官方 character_skill_trees
# 十节点值——B-TR① 已收官（2026-09-17）：聚合值回填各 fixture trace_stat_effects，
# 本文件 _inject 拐杖全退役）
# ---------------------------------------------------------------------------

# 娜塔莎 1105（物理；行迹节点 HP/DEF/RES 全不伤攻击面板——B-TR① 已回填 fixture）
NA_ATK, NA_HP, NA_DEF, NA_SPD = 476.28, 1164.24, 507.15, 98
NA_CZ = 1 + 0.05 * 0.5                          # 1.025


def _na(mult: float) -> float:
    """1105 期望伤害：倍率×ATK×防御区 0.5×未击破 0.9×期望暴击（增伤池 1.0）."""
    return mult * NA_ATK * 0.5 * 0.9 * NA_CZ


# 白露 1211（雷；行迹节点 HP/DEF/RES 全不伤攻击面板——B-TR① 已回填 fixture）
BL_ATK, BL_HP, BL_DEF, BL_SPD = 562.716, 1319.472, 485.1, 98
BL_CZ = 1 + 0.05 * 0.5                          # 1.025


def _bl(mult: float) -> float:
    """1211 期望伤害：倍率×ATK×防御区 0.5×未击破 0.9×期望暴击（增伤池 1.0）."""
    return mult * BL_ATK * 0.5 * 0.9 * BL_CZ


# 佩拉 1106（冰；行迹 atk 0.18/冰伤 0.224——B-TR① 已回填 fixture）
PL_ATK_W, PL_HP, PL_DEF, PL_SPD = 546.84, 987.84, 463.05, 105
PL_ATK = PL_ATK_W * 1.18                        # 645.2712
PL_ICE = 0.224
PL_CZ = 1 + 0.05 * 0.5                          # 1.025
PL_DEFZ_EXPOSED = 100 / (100 * 0.6 + 100)       # 0.625（终结技减防 0.4）


def _pl(mult: float, *, defz: float = 0.5, boost: float = 0.0) -> float:
    """1106 期望伤害：倍率×ATK×防御区×未击破 0.9×期望暴击×增伤池（1+冰 0.224+附加）."""
    return mult * PL_ATK * defz * 0.9 * PL_CZ * (1 + PL_ICE + boost)


GP_GRIT = 0.35 * GP_DEF                         # 257.8609687
GP_ATK = GP_ATK_W + GP_GRIT                     # 801.1729687

def _gp(mult: float, *, atk: float = GP_ATK, boost: float = GP_ICE) -> float:
    """1104 期望伤害：倍率×ATK（含 Grit）×防御区 0.5×未击破 0.9×期望暴击×增伤池."""
    return mult * atk * 0.5 * 0.9 * GP_CZ * (1 + boost)


# 希露瓦 1103（雷；行迹 暴击 0.187——B-TR① 已回填 fixture）
SV_ATK, SV_HP, SV_DEF, SV_SPD = 652.68, 917.28, 374.85, 104
SV_CR, SV_CD = 0.05 + 0.187, 0.5                # 0.237
SV_CZ = 1 + SV_CR * SV_CD                       # 1.1185


def _sv(mult: float, *, cz: float = SV_CZ) -> float:
    """1103 期望伤害：倍率×ATK×防御区 0.5×未击破 0.9×期望暴击（增伤池 1.0）."""
    return mult * SV_ATK * 0.5 * 0.9 * cz


# 阿兰 1008（雷；行迹 atk 0.28/hp 0.10——B-TR① 已回填 fixture）
AR_ATK_W, AR_DEF, AR_SPD = 599.76, 330.75, 102
AR_HP = 1199.52 * 1.10                          # 1319.472（行迹 hp_pct 0.10 有效上限——天赋失血比判读基数）
AR_ATK = AR_ATK_W * 1.28                        # 767.6928
AR_CZ = 1 + 0.05 * 0.5                          # 1.025


def _ar(mult: float, *, atk: float = AR_ATK, boost: float = 0.0) -> float:
    """1008 期望伤害：倍率×ATK×防御区 0.5×未击破 0.9×期望暴击×增伤池（1+天赋失血档）."""
    return mult * atk * 0.5 * 0.9 * AR_CZ * (1 + boost)


# 艾丝妲 1009（火；行迹 火伤 0.224/暴击 0.067——B-TR① 已回填 fixture；Ignite 火伤 0.18 双方常驻）
AS_ATK, AS_HP, AS_DEF, AS_SPD = 511.56, 1023.12, 463.05, 106
AS_FIRE = 0.224 + 0.18                          # 0.404（行迹节点+Ignite 大行迹）
AS_CR, AS_CD = 0.05 + 0.067, 0.5                # 0.117
AS_CZ = 1 + AS_CR * AS_CD                       # 1.0585
AS_STACK_ATK = 0.14                             # 天赋蓄能每层 atk_pct（lv10）


def _as(mult: float, *, atk_mult: float = 1.0, cz: float = AS_CZ,
        fire: float = AS_FIRE) -> float:
    """1009 期望伤害：倍率×ATK×蓄能档×防御区 0.5×未击破 0.9×期望暴击×增伤池（1+火）."""
    return mult * AS_ATK * atk_mult * 0.5 * 0.9 * cz * (1 + fire)


# ---------------------------------------------------------------------------
# 对方侧场景模子
# ---------------------------------------------------------------------------

def _opt_natasha(action: str):
    return {"kind": "character", "character_id": "1105", "eidolon": 0,
            "action": action, "element": "physical", "conditionals": {},
            "base": {"atk": NA_ATK, "hp": NA_HP, "def": NA_DEF, "spd": NA_SPD},
            "attacker": {"atk": NA_ATK, "hp": NA_HP, "def": NA_DEF, "spd": NA_SPD,
                         "cr": 0.05, "cd": 0.5},
            "self_path": "Abundance",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_bailu(action: str):
    c = {"healingMaxHpBuff": True, "talentDmgReductionBuff": True,
         "e2UltHealingBuff": True, "e4SkillHealingDmgBuffStacks": 0}
    return {"kind": "character", "character_id": "1211", "eidolon": 0,
            "action": action, "element": "thunder", "conditionals": c,
            "base": {"atk": BL_ATK, "hp": BL_HP, "def": BL_DEF, "spd": BL_SPD},
            "attacker": {"atk": BL_ATK, "hp": BL_HP, "def": BL_DEF, "spd": BL_SPD,
                         "cr": 0.05, "cd": 0.5},
            "self_path": "Abundance",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_pela(action: str, *, cond: dict | None = None):
    c = {"teamEhrBuff": True, "enemyDebuffed": False, "skillRemovedBuff": False,
         "ultDefPenDebuff": False, "e4SkillResShred": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1106", "eidolon": 0,
            "action": action, "element": "ice", "conditionals": c,
            "base": {"atk": PL_ATK_W, "hp": PL_HP, "def": PL_DEF, "spd": PL_SPD},
            "attacker": {"atk": PL_ATK, "hp": PL_HP, "def": PL_DEF, "spd": PL_SPD,
                         "cr": 0.05, "cd": 0.5, "element_boost": PL_ICE},
            "self_path": "Nihility",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}



def _opt_serval(action: str, *, cond: dict | None = None):
    c = {"targetShocked": False, "enemyDefeatedBuff": False}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1103", "eidolon": 0,
            "action": action, "element": "thunder", "conditionals": c,
            "base": {"atk": SV_ATK, "hp": SV_HP, "def": SV_DEF, "spd": SV_SPD},
            "attacker": {"atk": SV_ATK, "hp": SV_HP, "def": SV_DEF, "spd": SV_SPD,
                         "cr": SV_CR, "cd": 0.5},
            "self_path": "Erudition",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_arlan(action: str, *, cond: dict | None = None):
    c = {"selfCurrentHpPercent": 1.00}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1008", "eidolon": 0,
            "action": action, "element": "thunder", "conditionals": c,
            "base": {"atk": AR_ATK_W, "hp": AR_HP, "def": AR_DEF, "spd": AR_SPD},
            "attacker": {"atk": AR_ATK, "hp": AR_HP, "def": AR_DEF, "spd": AR_SPD,
                         "cr": 0.05, "cd": 0.5},
            "self_path": "Destruction",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_asta(action: str, *, cond: dict | None = None):
    c = {"talentBuffStacks": 0, "ultSpdBuff": False, "fireDmgBoost": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1009", "eidolon": 0,
            "action": action, "element": "fire", "conditionals": c,
            "base": {"atk": AS_ATK, "hp": AS_HP, "def": AS_DEF, "spd": AS_SPD},
            "attacker": {"atk": AS_ATK, "hp": AS_HP, "def": AS_DEF, "spd": AS_SPD,
                         "cr": AS_CR, "cd": 0.5, "element_boost": 0.224},
            "self_path": "Harmony",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


# ===========================================================================
# L2 娜塔莎 1105（对方 1100/Natasha.ts 全实现）——basic-only 治疗族
# ===========================================================================

class TestNatashaCrosscheck:
    """娜塔莎 E0：面板回显/普攻 1.0——行迹节点全为 HP/DEF/RES/heal 不伤攻击面板，
    无注入双方全等."""

    def test_basic(self, optimizer_driver):
        """普攻 1.0 物理（lv6 档）."""
        eng, log = _make_logged(_solo_compiled("1105", enemies=_dummy("e1", "physical")))
        log.clear()
        _cast(eng, "1105", "110501")
        ours = _hit_amounts(log, source="1105")
        theirs = run_optimizer(optimizer_driver, _opt_natasha("basic"))

        hand = _na(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方普攻 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"
        bd = theirs["hits"][0]["breakdown"]
        for k, v in (("defMulti", 0.5), ("resMulti", 1.0), ("baseUniversalMulti", 0.9),
                     ("critMulti", NA_CZ), ("dmgBoostMulti", 1.0)):
            assert bd[k] == pytest.approx(v, rel=REL_TOL), f"乘区 {k}"


# ===========================================================================
# L2 白露 1211（对方 1200/Bailu.ts 全实现）——basic-only 治疗族
# ===========================================================================

class TestBailuCrosscheck:
    """白露 E0：面板回显（对方 A2 折叠 hp×1.1 ）/普攻 1.0."""

    def test_basic(self, optimizer_driver):
        """普攻 1.0 雷（lv6 档）."""
        eng, log = _make_logged(_solo_compiled("1211", enemies=_dummy("e1", "thunder")))
        log.clear()
        _cast(eng, "1211", "121101")
        ours = _hit_amounts(log, source="1211")
        theirs = run_optimizer(optimizer_driver, _opt_bailu("basic"))

        hand = _bl(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方普攻 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"
        bd = theirs["hits"][0]["breakdown"]
        for k, v in (("defMulti", 0.5), ("resMulti", 1.0), ("baseUniversalMulti", 0.9),
                     ("critMulti", BL_CZ), ("dmgBoostMulti", 1.0)):
            assert bd[k] == pytest.approx(v, rel=REL_TOL), f"乘区 {k}"


# ===========================================================================
# L2 佩拉 1106（对方 1100/Pela.ts 全实现）——驱散+减防 debuff 族
# ===========================================================================

class TestPelaCrosscheck:
    """佩拉 E0：普攻/战技三方全等（R-TR1 收官——行迹回填 fixture）/终结技 Exposed
    减防+Bash 真伤压缩链/Wipe Out 攻击窗."""

    def test_basic(self, optimizer_driver):
        """R-TR1 收官：普攻——我方 645.2712×1×1.224（fixture 回填）vs 对方同值，
        三方全等（原差 1.18×1.224 = 1.44432 消灭）."""
        eng, log = _make_logged(_solo_compiled("1106", enemies=_dummy("e1", "ice")))
        log.clear()
        _cast(eng, "1106", "110601")
        ours = _hit_amounts(log, source="1106")
        theirs = run_optimizer(optimizer_driver, _opt_pela("basic"))

        hand = _pl(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方（fixture 回填面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"

    def test_basic_and_skill(self, optimizer_driver):
        """普攻 1.0/战技 2.1 双链全等（R-TR1 收官——fixture 行迹回填，无注入）."""
        eng, log = _make_logged(_solo_compiled("1106", enemies=_dummy("e1", "ice")))
        log.clear()
        _cast(eng, "1106", "110601")
        _cast(eng, "1106", "110602")
        ours = _hit_amounts(log, source="1106")
        theirs_basic = run_optimizer(optimizer_driver, _opt_pela("basic"))
        theirs_skill = run_optimizer(optimizer_driver, _opt_pela("skill"))

        assert ours[0] == pytest.approx(_pl(1.0), rel=REL_TOL), "普攻 vs 手算"
        assert ours[1] == pytest.approx(_pl(2.1), rel=REL_TOL), "战技 vs 手算"
        assert ours[0] == pytest.approx(theirs_basic["hits"][0]["damage"], rel=REL_TOL)
        assert ours[1] == pytest.approx(theirs_skill["hits"][0]["damage"], rel=REL_TOL)
        assert theirs_skill["hits"][0]["atk_scaling"] == pytest.approx(2.1, rel=REL_TOL)
        assert theirs_skill["hits"][0]["breakdown"]["dmgBoostMulti"] == pytest.approx(
            1.224, rel=REL_TOL)
        assert "PELA_WIPE_OUT" in eng.state.actors["1106"].modifiers, (
            "Wipe Out：战技后下一次攻击 +20%（伤后挂——本发不吃）")

    def test_ult_exposed_bash_chain(self, optimizer_driver):
        """终结技 1.0 AoE：先挂 Exposed（def −0.4）后伤——本发双方同吃减防；Bash
        R-PL1：我方真伤压缩 0.2×原伤（乘算 ×1.2）vs 对方 BOOST+0.2（加算）——非空
        增伤池下差恰为 (1.224×1.2)/1.424（空池时数值等价）；天赋回能对账."""
        eng, log = _make_logged(_solo_compiled("1106", enemies=_dummy("e1", "ice")))
        st = eng.state.actors["1106"]
        log.clear()
        _fire_ult(eng, "1106", "110603", energy=110.0)
        _cast(eng, "1106", "110601")
        ours = _hit_amounts(log, source="1106")
        cond = {"enemyDebuffed": True, "ultDefPenDebuff": True}
        theirs_ult = run_optimizer(optimizer_driver, _opt_pela("ult", cond=cond))
        theirs_basic = run_optimizer(optimizer_driver, _opt_pela("basic", cond=cond))

        hand_ult_ours = _pl(1.0, defz=PL_DEFZ_EXPOSED) * 1.2
        hand_ult_theirs = _pl(1.0, defz=PL_DEFZ_EXPOSED, boost=0.2)
        assert len(ours) == 4, "终结技 1 段+Bash 真伤 1 段 + 普攻 1 段+Bash 1 段"
        assert ours[0] == pytest.approx(_pl(1.0, defz=PL_DEFZ_EXPOSED), rel=REL_TOL), (
            "终结技本发（先挂后伤吃自身 Exposed）vs 手算")
        assert ours[1] == pytest.approx(0.2 * ours[0], rel=REL_TOL), (
            "Bash 真伤段 = 0.2×原伤（乘算压缩口径）")
        assert ours[0] + ours[1] == pytest.approx(hand_ult_ours, rel=REL_TOL), (
            "终结技+Bash 合计 vs 手算")
        assert sum(ours[2:]) == pytest.approx(hand_ult_ours, rel=REL_TOL), (
            "后续普攻+Bash 同形 vs 手算")
        assert (ours[0] + ours[1]) / theirs_ult["hits"][0]["damage"] == pytest.approx(
            (1.224 * 1.2) / 1.424, rel=REL_TOL), (
            "R-PL1 差恰为 1.4688/1.424（Bash 乘算 vs 加算——空池等价、非空池）")
        assert sum(ours[2:]) / theirs_basic["hits"][0]["damage"] == pytest.approx(
            (1.224 * 1.2) / 1.424, rel=REL_TOL), "R-PL1 后续普攻同比"
        bd = theirs_ult["hits"][0]["breakdown"]
        for k, v in (("defMulti", PL_DEFZ_EXPOSED), ("dmgBoostMulti", 1.424)):
            assert bd[k] == pytest.approx(v, rel=REL_TOL), f"乘区 {k}"
        assert math.isclose(st.current_energy, 45.0), (
            "110 全扣 + 回 5 + 天赋 +10（终结技打自身 Exposed）+ 普攻 20 + 天赋 +10")

    def test_wipe_out_next_attack(self, optimizer_driver):
        """Wipe Out：战技后普攻 +20%（对方 skillRemovedBuff=true 同池比等）."""
        eng, log = _make_logged(_solo_compiled("1106", enemies=_dummy("e1", "ice")))
        log.clear()
        _cast(eng, "1106", "110602")
        _cast(eng, "1106", "110601")
        ours = _hit_amounts(log, source="1106")
        theirs = run_optimizer(optimizer_driver, _opt_pela(
            "basic", cond={"skillRemovedBuff": True}))

        assert ours[1] == pytest.approx(_pl(1.0, boost=0.2), rel=REL_TOL), (
            "Wipe Out 窗内普攻 vs 手算")
        assert ours[1] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), (
            "双方互对")
        assert theirs["hits"][0]["breakdown"]["dmgBoostMulti"] == pytest.approx(
            1.424, rel=REL_TOL)


# ===========================================================================
# L2 杰帕德 1104（对方 1100/Gepard.ts 全实现）——Grit 防转攻族
# ===========================================================================

class TestGepardCrosscheck:
    """杰帕德 E0：Grit 防转攻链（我方 on_turn_start 钩 vs 对方 dynamic conversion 常开）
    /普攻/战技三方全等（R-TR1 收官——def 回填经 Grit 放大进 ATK）."""

    def test_basic(self, optimizer_driver):
        """R-TR1 收官：普攻——Grit 读 fixture 回填 def 736.745625 → ATK 801.1729687、
        冰伤 0.224，与对方全链同值（原差 (801.1729687×1.224)/(772.52175×1.0) 消灭）."""
        eng, log = _make_logged(_solo_compiled("1104", enemies=_dummy("e1", "ice")))
        log.clear()
        _turn_start(eng, "1104")
        _cast(eng, "1104", "110401")
        ours = _hit_amounts(log, source="1104")
        theirs = run_optimizer(optimizer_driver, _opt_gepard("basic"))

        hand = _gp(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方（fixture 回填面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"

    def test_grit_chain(self, optimizer_driver):
        """Grit 全链全等（R-TR1 收官）：对方 dynamic conversion（ATK += 0.35×DEF）
        vs 我方 on_turn_start stat_exprs 活读（读 fixture 回填 def 736.745625）
        ——面板回显/普攻/战技三链."""
        eng, log = _make_logged(_solo_compiled("1104", enemies=_dummy("e1", "ice")))
        st = eng.state.actors["1104"]
        log.clear()
        _turn_start(eng, "1104")
        eff = eng.pipeline.effective_stats(st)
        assert math.isclose(eff["atk"], GP_ATK, rel_tol=1e-9), (
            "我方 543.312 + 0.35×736.745625（Grit 读 fixture 回填 def）")
        _cast(eng, "1104", "110401")
        _cast(eng, "1104", "110402")
        ours = _hit_amounts(log, source="1104")
        theirs_basic = run_optimizer(optimizer_driver, _opt_gepard("basic"))
        theirs_skill = run_optimizer(optimizer_driver, _opt_gepard("skill"))

        assert theirs_basic["stats"]["atk"] == pytest.approx(GP_ATK, rel=REL_TOL), (
            "对方 dynamic conversion 面板回显 801.1729687")
        assert ours[0] == pytest.approx(_gp(1.0), rel=REL_TOL), "普攻 vs 手算"
        assert ours[1] == pytest.approx(_gp(2.0), rel=REL_TOL), "战技 vs 手算"
        assert ours[0] == pytest.approx(theirs_basic["hits"][0]["damage"], rel=REL_TOL)
        assert ours[1] == pytest.approx(theirs_skill["hits"][0]["damage"], rel=REL_TOL)
        assert theirs_skill["hits"][0]["atk_scaling"] == pytest.approx(2.0, rel=REL_TOL)
        bd = theirs_basic["hits"][0]["breakdown"]
        for k, v in (("defMulti", 0.5), ("critMulti", GP_CZ), ("dmgBoostMulti", 1.224)):
            assert bd[k] == pytest.approx(v, rel=REL_TOL), f"乘区 {k}"


# ===========================================================================
# L2 希露瓦 1103（对方 1100/Serval.ts 全实现）——触电+天赋附加族
# ===========================================================================

class TestServalCrosscheck:
    """希露瓦 E0：普攻三方全等（R-TR1 收官）/战技上触电+天赋附加段逐段比等/
    终结技延长链/触电跳伤 R-SV1 收官（2026-09-22 双通道合并转三方全等）."""

    def test_basic(self, optimizer_driver):
        """R-TR1 收官：普攻——我方暴击区 1.1185（fixture 回填 crit_rate 0.187）
        vs 对方同值，三方全等（原差 1.1185/1.025 消灭）."""
        eng, log = _make_logged(_solo_compiled("1103", enemies=_dummy("e1", "thunder")))
        log.clear()
        _cast(eng, "1103", "110301")
        ours = _hit_amounts(log, source="1103")
        theirs = run_optimizer(optimizer_driver, _opt_serval("basic"))

        hand = _sv(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方（fixture 回填面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"

    def test_skill_talent_segments(self, optimizer_driver):
        """战技 1.4（相邻 0.6 对方收敛——单假人无落点）→ 触电挂载 → 天赋燃情和弦
        0.72：逐段 [1.4, 0.72] 双方比等（对方折叠 standardAdditional 段）."""
        eng, log = _make_logged(_solo_compiled("1103", enemies=_dummy("e1", "thunder")))
        log.clear()
        _cast(eng, "1103", "110302")
        ours = _hit_amounts(log, source="1103")
        theirs = run_optimizer(optimizer_driver, _opt_serval(
            "skill", cond={"targetShocked": True}))

        assert ours == pytest.approx([_sv(1.4), _sv(0.72)], rel=REL_TOL), (
            "我方战技+天赋附加段 vs 手算")
        assert [h["atk_scaling"] for h in theirs["hits"]] == pytest.approx(
            [1.4, 0.72], rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "主段互对"
        assert ours[1] == pytest.approx(theirs["hits"][1]["damage"], rel=REL_TOL), "附加段互对"
        assert "SHOCK_SKILL" in eng.state.actors["e1"].modifiers, "战技触电挂载（恒中）"

    def test_basic_and_ult_on_shocked(self, optimizer_driver):
        """触电后普攻/终结技：天赋附加段同发——[1.0, 0.72]/[1.8, 0.72] 逐段比等；
        终结技延长触电 +2 回合对账."""
        eng, log = _make_logged(_solo_compiled("1103", enemies=_dummy("e1", "thunder")))
        _cast(eng, "1103", "110302")
        dur0 = eng.state.actors["e1"].modifiers["SHOCK_SKILL"].duration
        log.clear()
        _cast(eng, "1103", "110301")
        _fire_ult(eng, "1103", "110303", energy=100.0)
        ours = _hit_amounts(log, source="1103")
        cond = {"targetShocked": True}
        theirs_basic = run_optimizer(optimizer_driver, _opt_serval("basic", cond=cond))
        theirs_ult = run_optimizer(optimizer_driver, _opt_serval("ult", cond=cond))

        assert ours[:2] == pytest.approx([_sv(1.0), _sv(0.72)], rel=REL_TOL), "普攻+附加段"
        assert ours[2:] == pytest.approx([_sv(1.8), _sv(0.72)], rel=REL_TOL), "终结技+附加段"
        assert ours[0] == pytest.approx(theirs_basic["hits"][0]["damage"], rel=REL_TOL)
        assert ours[1] == pytest.approx(theirs_basic["hits"][1]["damage"], rel=REL_TOL)
        assert ours[2] == pytest.approx(theirs_ult["hits"][0]["damage"], rel=REL_TOL)
        assert ours[3] == pytest.approx(theirs_ult["hits"][1]["damage"], rel=REL_TOL)
        assert eng.state.actors["e1"].modifiers["SHOCK_SKILL"].duration == dur0 + 2, (
            "终结技触电延长 +2（adjust_duration 落地族）")

    def test_shock_dot_r_sv1_closeout(self, optimizer_driver):
        """R-SV1 收官：触电跳伤 1.04 三方全等——声明式 dot 通道承载（不暴击+
        施加时刻快照；EHR 0.18 命中区 min(1, 1.0×1.18) 截 1.0 权重中性）vs 对方
        standardDot 无暴击区（dotBaseChance 1.0 中性），原差 1/1.1185 消灭
        （1005 卡芙卡 R-KF3 同族待迁）."""
        eng, log = _make_logged(_solo_compiled("1103", enemies=_dummy("e1", "thunder")))
        _cast(eng, "1103", "110302")
        log.clear()
        eng._tick_dots(eng.state.actors["e1"])   # 声明式跳伤走引擎 A 类结算
        ours = [e["amount"] for e in log
                if e.get("reason") == "dot" and e.get("source") == "1103"]
        theirs = run_optimizer(optimizer_driver, _opt_serval("dot"))

        hand = 1.04 * SV_ATK * 0.5 * 0.9    # 双方同口径（不暴击、权重 1.0）
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方触电跳 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), (
            "对方 dot vs 手算")
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), (
            "R-SV1 收官：双方互对（原差 1/1.1185 消灭）")
        assert theirs["hits"][0]["damage_function"] == "Dot"


# ===========================================================================
# L2 阿兰 1008（对方 1000/Arlan.ts 全实现）——失 HP 增伤族
# ===========================================================================

class TestArlanCrosscheck:
    """阿兰 E0：满血普攻/战技/终结技三方全等（R-TR1 收官）/天赋失血增伤 R-AR1 读法差."""

    def test_basic(self, optimizer_driver):
        """R-TR1 收官：普攻——我方 767.6928×1.0（fixture 回填）vs 对方同值，
        三方全等（原差 1.28 消灭）."""
        eng, log = _make_logged(_solo_compiled("1008", enemies=_dummy("e1", "thunder")))
        log.clear()
        _cast(eng, "1008", "100801")
        ours = _hit_amounts(log, source="1008")
        theirs = run_optimizer(optimizer_driver, _opt_arlan("basic"))

        hand = _ar(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方（fixture 回填面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"

    def test_full_hp_chain(self, optimizer_driver):
        """满血链全等（R-TR1 收官）：普攻 1.0/终结技 3.2（相邻 1.6 对方收敛）/战技 2.4
        ——满血天赋双方 0 增伤（战技耗血殿后，伤害全在满血档结算）."""
        eng, log = _make_logged(_solo_compiled("1008", enemies=_dummy("e1", "thunder")))
        st = eng.state.actors["1008"]
        log.clear()
        _cast(eng, "1008", "100801")
        _fire_ult(eng, "1008", "100803", energy=110.0, target="e1")
        _cast(eng, "1008", "100802")
        ours = _hit_amounts(log, source="1008")
        theirs_basic = run_optimizer(optimizer_driver, _opt_arlan("basic"))
        theirs_skill = run_optimizer(optimizer_driver, _opt_arlan("skill"))
        theirs_ult = run_optimizer(optimizer_driver, _opt_arlan("ult"))

        assert ours[0] == pytest.approx(_ar(1.0), rel=REL_TOL), "普攻 vs 手算"
        assert ours[1] == pytest.approx(_ar(3.2), rel=REL_TOL), "终结技主段 vs 手算"
        assert ours[2] == pytest.approx(_ar(2.4), rel=REL_TOL), "战技 vs 手算"
        assert ours[0] == pytest.approx(theirs_basic["hits"][0]["damage"], rel=REL_TOL)
        assert ours[1] == pytest.approx(theirs_ult["hits"][0]["damage"], rel=REL_TOL)
        assert ours[2] == pytest.approx(theirs_skill["hits"][0]["damage"], rel=REL_TOL)
        assert theirs_ult["hits"][0]["atk_scaling"] == pytest.approx(3.2, rel=REL_TOL)
        assert math.isclose(st.current_hp, AR_HP * 0.85, rel_tol=1e-9), (
            "战技耗血 15% Max（伤后扣——本发不吃天赋档）")
        assert math.isclose(st.current_energy, 35.0), (
            "110 全扣 + 回 5 + 战技回能 30（满血档链能量对账）")

    def test_half_hp_r_ar1_divergence(self, optimizer_driver):
        """R-AR1：50% HP 普攻——我方 all_dmg=0.72×0.5=0.36（线性读）vs 对方
        min(0.72, 0.5)=0.5（1:1 截断读），差恰为 1.5/1.36 = 75/68."""
        eng, log = _make_logged(_solo_compiled("1008", enemies=_dummy("e1", "thunder")))
        st = eng.state.actors["1008"]
        st.current_hp = 0.5 * AR_HP
        log.clear()
        _cast(eng, "1008", "100801")
        ours = _hit_amounts(log, source="1008")
        theirs = run_optimizer(optimizer_driver, _opt_arlan(
            "basic", cond={"selfCurrentHpPercent": 0.5}))

        hand_ours = _ar(1.0, boost=0.36)
        hand_theirs = _ar(1.0, boost=0.5)
        assert ours == pytest.approx([hand_ours], rel=REL_TOL), "我方 50% 档 vs 手算（线性读）"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand_theirs, rel=REL_TOL), (
            "对方 50% 档 vs 手算（1:1 截断读）")
        assert theirs["hits"][0]["damage"] / ours[0] == pytest.approx(
            1.5 / 1.36, rel=REL_TOL), "R-AR1 差恰为 1.5/1.36 = 75/68（读法差）"
        bd = theirs["hits"][0]["breakdown"]
        assert bd["dmgBoostMulti"] == pytest.approx(1.5, rel=REL_TOL), "对方增伤池回显 1.5"


# ===========================================================================
# L2 艾丝妲 1009（对方 1000/Asta.ts 全实现）——弹射+蓄能叠层族
# ===========================================================================

class TestAstaCrosscheck:
    """艾丝妲 E0：普攻 0 层档三方全等（R-TR1 收官）/战技弹射 5 段 R-AS1 段内叠层差/
    静态 5 层普攻比等/灼烧跳伤 R-AS2 收官（2026-09-22 双通道合并转三方全等）."""

    def test_basic(self, optimizer_driver):
        """R-TR1 收官：0 层普攻——我方火伤 0.404/暴击区 1.0585（fixture 回填）vs
        对方同值（原差 (1.0585×1.404)/(1.025×1.18) 消灭；蓄能叠层在伤后——本发 0 层档）."""
        eng, log = _make_logged(_solo_compiled("1009", enemies=_dummy("e1", "fire")))
        log.clear()
        _cast(eng, "1009", "100901")
        ours = _hit_amounts(log, source="1009")
        theirs = run_optimizer(optimizer_driver, _opt_asta("basic"))

        hand = _as(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方（fixture 回填面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"

    def test_basic_zero_stacks(self, optimizer_driver):
        """0 层普攻面板回显（talentBuffStacks=0 双钉）：ATK/增伤池 1.404 对方回显
        与我方手算互证；普攻命中叠 1 层在伤后——本发仍 0 层档."""
        eng, log = _make_logged(_solo_compiled("1009", enemies=_dummy("e1", "fire")))
        log.clear()
        _cast(eng, "1009", "100901")
        ours = _hit_amounts(log, source="1009")
        theirs = run_optimizer(optimizer_driver, _opt_asta("basic"))

        # 普攻命中叠 1 层在伤后——本发仍 0 层档
        hand = _as(1.0)
        assert ours[0] == pytest.approx(hand, rel=REL_TOL), "我方（fixture 回填面板）0 层普攻 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"
        assert theirs["stats"]["atk"] == pytest.approx(AS_ATK, rel=REL_TOL), "0 层 ATK 回显"
        assert theirs["hits"][0]["breakdown"]["dmgBoostMulti"] == pytest.approx(
            1 + AS_FIRE, rel=REL_TOL)

    def test_skill_r_as1_divergence(self, optimizer_driver):
        """R-AS1：战技 0 层开场——我方主段 0 层+弹射段逐段叠层（段 k 读 k 层，atk
        系数合计 6.4）vs 对方静态 0 档聚合 2.5 单发，差恰为 2.5/3.2 = 0.78125."""
        eng, log = _make_logged(_solo_compiled("1009", enemies=_dummy("e1", "fire")))
        st = eng.state.actors["1009"]
        log.clear()
        _cast(eng, "1009", "100902")
        ours = _hit_amounts(log, source="1009")
        theirs = run_optimizer(optimizer_driver, _opt_asta("skill"))

        segs = [_as(0.5, atk_mult=1 + AS_STACK_ATK * k) for k in range(5)]
        assert len(ours) == 5, "我方主段+4 弹射段（expected 取首全落 e1）"
        assert ours == pytest.approx(segs, rel=REL_TOL), "我方逐段（段 k 读 k 层）vs 手算"
        assert sum(ours) == pytest.approx(_as(0.5, atk_mult=6.4), rel=REL_TOL), (
            "合计 atk 系数 6.4")
        assert len(theirs["hits"]) == 1, "对方 enemyCount=1 聚合单发"
        assert theirs["hits"][0]["atk_scaling"] == pytest.approx(2.5, rel=REL_TOL)
        assert theirs["hits"][0]["damage"] == pytest.approx(_as(2.5), rel=REL_TOL), (
            "对方静态 0 档聚合 vs 手算")
        assert theirs["hits"][0]["damage"] / sum(ours) == pytest.approx(
            2.5 / 3.2, rel=REL_TOL), "R-AS1 差恰为 2.5/3.2 = 0.78125（段内叠层差）"
        assert math.isclose(st.resources["_charge"], 5.0), "5 段命中 → 5 层蓄能"
        assert math.isclose(st.current_energy, 30.0), "每段回能 6×5（tbgd 口径）"

    def test_basic_five_stacks(self, optimizer_driver):
        """战技后静态 5 层普攻：我方 atk×1.7 vs 对方 talentBuffStacks=5（ATK_P+0.7）
        ——全等（R-AS1 静态档收敛）."""
        eng, log = _make_logged(_solo_compiled("1009", enemies=_dummy("e1", "fire")))
        _cast(eng, "1009", "100902")
        log.clear()
        _cast(eng, "1009", "100901")
        ours = _hit_amounts(log, source="1009")
        theirs = run_optimizer(optimizer_driver, _opt_asta(
            "basic", cond={"talentBuffStacks": 5}))

        hand = _as(1.0, atk_mult=1.7)
        assert ours[0] == pytest.approx(hand, rel=REL_TOL), "5 层普攻 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"
        assert theirs["stats"]["atk"] == pytest.approx(AS_ATK * 1.7, rel=REL_TOL), (
            "对方 5 层 ATK_P+0.7 回显")

    def test_burn_dot_r_as2_closeout(self, optimizer_driver):
        """R-AS2 收官：普攻灼烧跳伤 0.5（1 层档面板）三方全等——声明式 dot 通道
        （不暴击+施加时刻快照吃 1 层蓄能+dot_base_chance 0.8 期望权重）vs 对方
        standardDot 无暴击区且乘 dotBaseChance 0.8，原差 0.8/1.0585 消灭."""
        eng, log = _make_logged(_solo_compiled("1009", enemies=_dummy("e1", "fire")))
        _cast(eng, "1009", "100901")            # 灼烧施加（声明式通道恒挂）
        assert "ASTA_BURN" in eng.state.actors["e1"].modifiers
        log.clear()
        eng._tick_dots(eng.state.actors["e1"])   # 声明式跳伤走引擎 A 类结算
        ours = [e["amount"] for e in log
                if e.get("reason") == "dot" and e.get("source") == "1009"]
        theirs = run_optimizer(optimizer_driver, _opt_asta(
            "dot", cond={"talentBuffStacks": 1}))

        hand = 0.5 * AS_ATK * 1.14 * 0.5 * 0.9 * (1 + AS_FIRE) * 0.8
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方灼烧跳 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), (
            "对方 dot（1 层档、无暴击区、×0.8 期望权重）vs 手算")
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), (
            "R-AS2 收官：双方互对（原差 0.8/1.0585 消灭）")


# ---------------------------------------------------------------------------

def _hk(mult: float, *, atk: float = HK_ATK, cz: float = HK_CZ) -> float:
    """1109 期望伤害：倍率×ATK×防御区 0.5×未击破 0.9×期望暴击（增伤池 1.0）."""
    return mult * atk * 0.5 * 0.9 * cz


# 布洛妮娅 1101（风；行迹 风伤 0.224/暴伤 0.24——B-TR① 已回填 fixture；
# Military Might 全队增伤 0.10 双方常驻）
BY_ATK, BY_HP, BY_DEF, BY_SPD = 582.12, 1241.856, 533.61, 99
BY_WIND = 0.224 + 0.10                          # 0.324（行迹节点+军势大行迹）
BY_CD = 0.5 + 0.24                              # 0.74
BY_CZ = 1 + 0.05 * BY_CD                        # 1.037（我方期望暴击——Command 未实现）
BY_ULT_CD = 0.16 * BY_CD + 0.20                 # 终结技暴伤件 0.3184（快照 0.74 基数）
BY_CD_ULT = BY_CD + BY_ULT_CD                   # 1.0584（双方同值）


def _by(mult: float, *, atk_mult: float = 1.0, cz: float = BY_CZ,
        boost: float = BY_WIND) -> float:
    """1101 期望伤害：倍率×ATK×增益档×防御区 0.5×未击破 0.9×暴击区×增伤池（1+风）."""
    return mult * BY_ATK * atk_mult * 0.5 * 0.9 * cz * (1 + boost)


def _by_theirs(mult: float, *, atk_mult: float = 1.0, cd: float = BY_CD,
               boost: float = BY_WIND) -> float:
    """1101 对方手算（普攻必暴——暴击区 1+cd 全暴击）."""
    return mult * BY_ATK * atk_mult * 0.5 * 0.9 * (1 + cd) * (1 + boost)



def _opt_bronya(action: str, *, cond: dict | None = None):
    c = {"teamDmgBuff": True, "skillBuff": False, "ultBuff": False,
         "battleStartDefBuff": False, "techniqueBuff": False, "e2SkillSpdBuff": False}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1101", "eidolon": 0,
            "action": action, "element": "wind", "conditionals": c,
            "base": {"atk": BY_ATK, "hp": BY_HP, "def": BY_DEF, "spd": BY_SPD},
            "attacker": {"atk": BY_ATK, "hp": BY_HP, "def": BY_DEF, "spd": BY_SPD,
                         "cr": 0.05, "cd": BY_CD, "element_boost": 0.224},
            "self_path": "Harmony",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


# ===========================================================================
# L2 虎克 1109（对方 1100/Hook.ts 全实现）——强化战技+灼烧天赋族
# ===========================================================================

class TestHookCrosscheck:
    """虎克 E0：普攻三方全等（R-TR1 收官）/战技灼烧+天赋附加段逐段比等/终结技→
    强化战技链/灼烧跳伤 R-HK1 收官（2026-09-22 双通道合并转三方全等）."""

    def test_basic(self, optimizer_driver):
        """R-TR1 收官：普攻——我方 790.272/暴伤 0.633（fixture 回填）vs 对方同值，
        三方全等（原差 1.28×1.03165/1.025 消灭）."""
        eng, log = _make_logged(_solo_compiled("1109", enemies=_dummy("e1", "fire")))
        log.clear()
        _cast(eng, "1109", "110901")
        ours = _hit_amounts(log, source="1109")
        theirs = run_optimizer(optimizer_driver, _opt_hook("basic"))

        hand = _hk(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方（fixture 回填面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"

    def test_skill_burn_talent_chain(self, optimizer_driver):
        """战技 2.4（灼烧伤后挂载——本发不触发天赋，对方 targetBurned=false 同构比等）
        → 后续普攻灼烧目标 [1.0, 1.0] 逐段比等；天赋回能 5 对账."""
        eng, log = _make_logged(_solo_compiled("1109", enemies=_dummy("e1", "fire")))
        st = eng.state.actors["1109"]
        log.clear()
        _cast(eng, "1109", "110902")
        _cast(eng, "1109", "110901")
        ours = _hit_amounts(log, source="1109")
        theirs_skill = run_optimizer(optimizer_driver, _opt_hook("skill"))
        theirs_basic = run_optimizer(optimizer_driver, _opt_hook(
            "basic", cond={"targetBurned": True}))

        assert ours[0] == pytest.approx(_hk(2.4), rel=REL_TOL), (
            "战技本发（灼烧伤后挂载不触发天赋——官方同序）vs 手算")
        assert ours[1:] == pytest.approx([_hk(1.0), _hk(1.0)], rel=REL_TOL), "普攻+附加段"
        assert ours[0] == pytest.approx(theirs_skill["hits"][0]["damage"], rel=REL_TOL), (
            "战技双方互对（targetBurned=false——挂上灼烧的那发不吃天赋）")
        assert len(theirs_skill["hits"]) == 1
        assert ours[1] == pytest.approx(theirs_basic["hits"][0]["damage"], rel=REL_TOL)
        assert ours[2] == pytest.approx(theirs_basic["hits"][1]["damage"], rel=REL_TOL)
        assert "HOOK_BURN" in eng.state.actors["e1"].modifiers
        assert math.isclose(st.current_energy, 55.0), (
            "战技 30 + 普攻 20 + 天赋 5（普攻才触发）")

    def test_ult_enhanced_skill_chain(self, optimizer_driver):
        """终结技 4.0（灼烧目标 → [4.0, 1.0]）→ 强化战技 110909 2.8（[2.8, 1.0]）
        ——逐段双方比等；强化闩/大行迹回能对账."""
        eng, log = _make_logged(_solo_compiled("1109", enemies=_dummy("e1", "fire")))
        st = eng.state.actors["1109"]
        _cast(eng, "1109", "110902")
        st.current_energy = 120.0
        log.clear()
        _fire_ult(eng, "1109", "110903", energy=None, target="e1")
        assert st.resources["_enhanced_skill"] == 1.0, "终结技授强化战技态"
        _cast(eng, "1109", "110909")
        assert st.resources["_enhanced_skill"] == 0.0, "110909 消费归闩"
        ours = _hit_amounts(log, source="1109")
        cond = {"targetBurned": True}
        theirs_ult = run_optimizer(optimizer_driver, _opt_hook("ult", cond=cond))
        theirs_enh = run_optimizer(optimizer_driver, _opt_hook(
            "skill", cond={"enhancedSkill": True, "targetBurned": True}))

        assert ours[:2] == pytest.approx([_hk(4.0), _hk(1.0)], rel=REL_TOL), "终结技+附加段"
        assert ours[2:] == pytest.approx([_hk(2.8), _hk(1.0)], rel=REL_TOL), "强化战技+附加段"
        assert ours[0] == pytest.approx(theirs_ult["hits"][0]["damage"], rel=REL_TOL)
        assert ours[1] == pytest.approx(theirs_ult["hits"][1]["damage"], rel=REL_TOL)
        assert ours[2] == pytest.approx(theirs_enh["hits"][0]["damage"], rel=REL_TOL)
        assert ours[3] == pytest.approx(theirs_enh["hits"][1]["damage"], rel=REL_TOL)
        assert theirs_enh["hits"][0]["atk_scaling"] == pytest.approx(2.8, rel=REL_TOL)
        assert math.isclose(st.current_energy, 50.0), (
            "120 全扣 + 终结技 5+大行迹 5+天赋 5 + 强化战技 30+天赋 5")

    def test_burn_dot_r_hk1_closeout(self, optimizer_driver):
        """R-HK1 收官：灼烧跳伤 0.65 三方全等——声明式 dot 通道承载（不暴击+
        施加时刻快照，dot_base_chance 1.0 权重中性）vs 对方 standardDot 无暴击区，
        原差 1/1.03165 消灭；跳伤 reason='dot' 不触发天赋附加段（旧 hook 承载
        经 'hit' 同通道误触口径退役）."""
        eng, log = _make_logged(_solo_compiled("1109", enemies=_dummy("e1", "fire")))
        _cast(eng, "1109", "110902")
        log.clear()
        eng._tick_dots(eng.state.actors["e1"])   # 声明式跳伤走引擎 A 类结算
        ours = [e["amount"] for e in log
                if e.get("reason") == "dot" and e.get("source") == "1109"]
        theirs = run_optimizer(optimizer_driver, _opt_hook("dot"))

        hand = 0.65 * HK_ATK * 0.5 * 0.9
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方灼烧跳 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), (
            "对方 dot vs 手算")
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), (
            "R-HK1 收官：双方互对（原差 1/1.03165 消灭）")


# ===========================================================================
# L2 布洛妮娅 1101（对方 1100/Bronya.ts 全实现）——增益辅助族（伤害仅普攻）
# ===========================================================================

class TestBronyaCrosscheck:
    """布洛妮娅 E0：普攻 R-TR1 收官+R-BR1 单因子留存/终结技增益链（暴伤换算双方同值）."""

    def test_basic_r_tr1_closeout(self, optimizer_driver):
        """R-TR1 收官：普攻——我方增伤 0.324/暴伤 0.74（fixture 回填）与对方同值，
        原复合差 (1.74×1.324)/(1.025×1.1) 的行迹因子消灭，仅留存 R-BR1 暴击区差
        （Command 必暴未实现——期望暴击 1.037 vs 必暴 1.74）."""
        eng, log = _make_logged(_solo_compiled("1101", enemies=_dummy("e1", "wind")))
        log.clear()
        _cast(eng, "1101", "110101")
        ours = _hit_amounts(log, source="1101")
        theirs = run_optimizer(optimizer_driver, _opt_bronya("basic"))

        hand_ours = _by(1.0)
        hand_theirs = _by_theirs(1.0)
        assert ours == pytest.approx([hand_ours], rel=REL_TOL), "我方（fixture 回填面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand_theirs, rel=REL_TOL), (
            "对方必暴档 vs 手算")
        assert theirs["hits"][0]["damage"] / ours[0] == pytest.approx(
            (1 + BY_CD) / BY_CZ, rel=REL_TOL), "R-TR1 收官后仅余 R-BR1 单因子 1.74/1.037"
        bd = theirs["hits"][0]["breakdown"]
        for k, v in (("defMulti", 0.5), ("dmgBoostMulti", 1 + BY_WIND)):
            assert bd[k] == pytest.approx(v, rel=REL_TOL), f"乘区 {k}（行迹回填双方同值）"

    def test_basic_r_br1_divergence(self, optimizer_driver):
        """R-BR1：普攻——我方期望暴击 1.037 vs 对方 Command 必暴 1.74，
        差恰为 1.74/1.037（普攻必暴行迹未实现）；其余乘区全等."""
        eng, log = _make_logged(_solo_compiled("1101", enemies=_dummy("e1", "wind")))
        log.clear()
        _cast(eng, "1101", "110101")
        ours = _hit_amounts(log, source="1101")
        theirs = run_optimizer(optimizer_driver, _opt_bronya("basic"))

        hand_ours = _by(1.0)
        hand_theirs = _by_theirs(1.0)
        assert ours == pytest.approx([hand_ours], rel=REL_TOL), "我方期望暴击档 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand_theirs, rel=REL_TOL), (
            "对方必暴档 vs 手算")
        assert theirs["hits"][0]["damage"] / ours[0] == pytest.approx(
            (1 + BY_CD) / BY_CZ, rel=REL_TOL), "R-BR1 差恰为 1.74/1.037（Command 未实现）"
        bd = theirs["hits"][0]["breakdown"]
        for k, v in (("defMulti", 0.5), ("critMulti", 1 + BY_CD),
                     ("dmgBoostMulti", 1 + BY_WIND)):
            assert bd[k] == pytest.approx(v, rel=REL_TOL), f"乘区 {k}"

    def test_ult_buff_chain(self, optimizer_driver):
        """终结技增益链：我方 BRONYA_ULT_BUFF（atk 0.55/暴伤 0.16×0.74+0.2 快照）
        vs 对方 ultBuff（ATK_P 0.55 + base 0.2 + dynamic 0.16×0.74）——面板双方同值
        1.0584，普攻伤害差仍恰为 R-BR1 暴击区比."""
        eng, log = _make_logged(_solo_compiled("1101", enemies=_dummy("e1", "wind")))
        st = eng.state.actors["1101"]
        _fire_ult(eng, "1101", "110103", energy=120.0)
        eff = eng.pipeline.effective_stats(st)
        assert math.isclose(eff["atk"], BY_ATK * 1.55, rel_tol=1e-9), "终结技 ATK+55%"
        assert math.isclose(eff["crit_dmg"], BY_CD_ULT, rel_tol=1e-9), (
            "暴伤 0.74+0.16×0.74+0.2 = 1.0584")
        log.clear()
        _cast(eng, "1101", "110101")
        ours = _hit_amounts(log, source="1101")
        theirs = run_optimizer(optimizer_driver, _opt_bronya(
            "basic", cond={"ultBuff": True}))

        hand_ours = _by(1.0, atk_mult=1.55, cz=1 + 0.05 * BY_CD_ULT)
        hand_theirs = _by_theirs(1.0, atk_mult=1.55, cd=BY_CD_ULT)
        assert ours == pytest.approx([hand_ours], rel=REL_TOL), "我方终结技后普攻 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand_theirs, rel=REL_TOL)
        assert theirs["hits"][0]["damage"] / ours[0] == pytest.approx(
            (1 + BY_CD_ULT) / (1 + 0.05 * BY_CD_ULT), rel=REL_TOL), (
            "R-BR1 终结技档差恰为 2.0584/1.05292（暴伤链同值剥离——差全在 Command）")
        assert theirs["stats"]["atk"] == pytest.approx(BY_ATK * 1.55, rel=REL_TOL), (
            "对方 ATK_P 0.55 换算回显")
        assert theirs["stats"]["cd"] == pytest.approx(BY_CD_ULT, rel=REL_TOL), (
            "对方 base 0.2+dynamic 0.16×0.74 暴伤回显 1.0584")
        assert math.isclose(st.current_energy, 25.0), "120 全扣 + 回 5 + 普攻 20"


# ---------------------------------------------------------------------------
# 姬子 1003（火；行迹 atk 0.18/火伤 0.224——B-TR① 已回填 fixture；基准 HP≥80% 暴击
# +15% 双方常驻）
HM_ATK_W, HM_HP, HM_DEF, HM_SPD = 756.756, 1047.816, 436.59, 96
HM_ATK = HM_ATK_W * 1.18                        # 892.97208
HM_FIRE = 0.224
HM_CR, HM_CD = 0.05 + 0.15, 0.5                 # 0.2（大行迹基准）
HM_CZ = 1 + HM_CR * HM_CD                       # 1.1


def _hm(mult: float, *, atk: float = HM_ATK, boost: float = HM_FIRE) -> float:
    """1003 期望伤害：倍率×ATK×防御区 0.5×未击破 0.9×期望暴击 1.1×增伤池（1+火）."""
    return mult * atk * 0.5 * 0.9 * HM_CZ * (1 + boost)


# 瓦尔特 1004（虚数；行迹 虚数 0.144/EHR 0.28/RES 0.10，无 ATK 节点——B-TR① 已回填
# fixture，2026-09-24 修正双轨聚合 0.288→0.144 并摘除官方不存在的 atk 0.28）
WT_ATK_W, WT_HP, WT_DEF, WT_SPD = 620.928, 1125.432, 509.355, 102
WT_ATK = WT_ATK_W * 1.0                         # 620.928（行迹无 ATK 节点——2026-09-24 修正双轨+多抄）
WT_IM = 0.144
WT_CZ = 1 + 0.05 * 0.5                          # 1.025
WT_DEFZ_WL = 100 / (100 * 0.6 + 100)            # 0.625（失重减防 0.4）
WT_EHR_CONV = 0.2 * WT_ATK_W                    # R-WT3：EHR 0.5 档 +20%×base


def _wt(mult: float, *, atk: float = WT_ATK, defz: float = 0.5,
        boost: float = WT_IM) -> float:
    """1004 期望伤害：倍率×ATK×防御区×未击破 0.9×期望暴击×增伤池（1+虚数+附加）."""
    return mult * atk * defz * 0.9 * WT_CZ * (1 + boost)


# 银狼 1006（量子；行迹 atk 0.28/量子 0.08/EHR 0.18——B-TR① 已回填 fixture，
# 2026-09-24 修正双轨聚合 0.56→0.28；11006103 旁注 EHR 转 ATK——B-SW① 已收
# fixture 常驻件 stat_exprs，EHR 0.18 档 +0.10，角色基础 EHR 为 0）
SW_ATK_W, SW_HP, SW_DEF, SW_SPD = 640.332, 1047.816, 460.845, 107
# 场景钉面板 ×1.28（仅行迹 0.28）——对方在钉值上自算旁注 floor(0.18/0.1)=1 → +0.10×白值，
# 合计 ×1.38；我方全链=行迹 0.28+旁注 0.10 同为 ×1.38，双方对齐（角色基础 EHR 为 0）
SW_ATK = SW_ATK_W * 1.28                        # 819.62496
SW_Q = 0.08
SW_CZ = 1 + 0.05 * 0.5                          # 1.025
SW_ATK_FULL = SW_ATK_W * 1.38                   # 883.65816（全链面板，2026-09-24 实测双方同值）
SW_DEFZ_ULT = 100 / (100 * 0.55 + 100)          # 0.64516（终结技减防 0.45）
SW_DEFZ_TALENT = 100 / (100 * 0.88 + 100)       # 0.53191（天赋减防缺陷 0.12）


def _sw(mult: float, *, atk: float = SW_ATK_FULL, defz: float = 0.5,
        res: float = 1.0) -> float:
    """1006 期望伤害：倍率×ATK×防御区×抗区×未击破 0.9×期望暴击×增伤池（1+量子）."""
    return mult * atk * defz * res * 0.9 * SW_CZ * (1 + SW_Q)


def _opt_himeko1003(action: str, *, cond: dict | None = None):
    c = {"targetBurned": False, "selfCurrentHp80Percent": True,
         "e1TalentSpdBuff": False, "e2EnemyHp50DmgBoost": True, "e6UltExtraHits": 2}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1003", "eidolon": 0,
            "action": action, "element": "fire", "conditionals": c,
            "base": {"atk": HM_ATK_W, "hp": HM_HP, "def": HM_DEF, "spd": HM_SPD},
            "attacker": {"atk": HM_ATK, "hp": HM_HP, "def": HM_DEF, "spd": HM_SPD,
                         "cr": 0.05, "cd": 0.5, "element_boost": HM_FIRE},
            "self_path": "Erudition",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_welt(action: str, *, cond: dict | None = None, ehr: float = 0.28):
    c = {"enemySlowed": False, "enemyWeightless": False, "retributionDmgStacks": 0,
         "ehrToAtkBoost": True, "traceAdditionalDmg": True, "skillExtraHits": 4,
         "e1WeightlessAdditionalDmg": True, "e4WeightlessResPen": True,
         "e6SlowedCrCdBoost": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1004b1", "eidolon": 0,
            "action": action, "element": "imaginary", "conditionals": c,
            "base": {"atk": WT_ATK_W, "hp": WT_HP, "def": WT_DEF, "spd": WT_SPD},
            "attacker": {"atk": WT_ATK, "hp": WT_HP, "def": WT_DEF, "spd": WT_SPD,
                         "cr": 0.05, "cd": 0.5, "element_boost": WT_IM,
                         "effect_hit": ehr},
            "self_path": "Nihility",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_silverwolf(action: str, *, cond: dict | None = None):
    c = {"ehrToAtkConversion": True, "skillWeaknessResShredDebuff": False,
         "skillResShredDebuff": False, "talentDefShredDebuff": False,
         "ultDefShredDebuff": False, "targetDebuffs": 5, "e2Vulnerability": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1006b1", "eidolon": 0,
            "action": action, "element": "quantum", "conditionals": c,
            "base": {"atk": SW_ATK_W, "hp": SW_HP, "def": SW_DEF, "spd": SW_SPD},
            "attacker": {"atk": SW_ATK, "hp": SW_HP, "def": SW_DEF, "spd": SW_SPD,
                         "cr": 0.05, "cd": 0.5, "element_boost": SW_Q,
                         "effect_hit": 0.18},
            "self_path": "Nihility",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


# ===========================================================================
# L2 姬子 1003（对方 1000/Himeko.ts 全实现）——Charge 追击族（≠姬子•启行 1510，
# SP 消歧）
# ===========================================================================

class TestHimekoCrosscheck:
    """姬子 E0：普攻三方全等（R-TR1 收官）/战技/终结技 AoE/满层天赋追击 1.4/
    星火 DoT R-HM1."""

    def test_basic(self, optimizer_driver):
        """R-TR1 收官：普攻——我方 892.97208/火伤 0.224（fixture 回填；基准暴击 0.2
        双方同值）vs 对方同值，三方全等（原差 1.18×1.224 = 1.44432 消灭）."""
        eng, log = _make_logged(_solo_compiled("1003", enemies=_dummy("e1", "fire")))
        log.clear()
        _cast(eng, "1003", "100301")
        ours = _hit_amounts(log, source="1003")
        theirs = run_optimizer(optimizer_driver, _opt_himeko1003("basic"))

        hand = _hm(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方（fixture 回填面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"
        assert theirs["stats"]["cr"] == pytest.approx(0.2, rel=REL_TOL), "基准暴击回显"

    def test_skill_and_ult(self, optimizer_driver):
        """战技 2.0（相邻 0.8 对方收敛）/终结技 2.3 AoE 双链全等（R-TR1 收官）."""
        eng, log = _make_logged(_solo_compiled("1003", enemies=_dummy("e1", "fire")))
        st = eng.state.actors["1003"]
        log.clear()
        _cast(eng, "1003", "100302")
        _fire_ult(eng, "1003", "100303", energy=120.0)
        ours = _hit_amounts(log, source="1003")
        theirs_skill = run_optimizer(optimizer_driver, _opt_himeko1003("skill"))
        theirs_ult = run_optimizer(optimizer_driver, _opt_himeko1003("ult"))

        assert ours[0] == pytest.approx(_hm(2.0), rel=REL_TOL), "战技主段 vs 手算"
        assert ours[1] == pytest.approx(_hm(2.3), rel=REL_TOL), "终结技 vs 手算"
        assert ours[0] == pytest.approx(theirs_skill["hits"][0]["damage"], rel=REL_TOL)
        assert ours[1] == pytest.approx(theirs_ult["hits"][0]["damage"], rel=REL_TOL)
        assert theirs_ult["hits"][0]["atk_scaling"] == pytest.approx(2.3, rel=REL_TOL)
        assert math.isclose(st.current_energy, 5.0), "钉 120 全扣 + 回 5（战技 30 被钉值覆盖）"

    def test_fua_full_charge(self, optimizer_driver):
        """天赋追击：开战 1 层+钉 2 层=满 3 → 普攻带发 100304 AoE 1.4——对方 FUA
        静态行动比等；层数清空/追击回能对账."""
        eng, log = _make_logged(_solo_compiled("1003", enemies=_dummy("e1", "fire")))
        st = eng.state.actors["1003"]
        assert math.isclose(st.resources["charge"], 1.0), "开战 +1 层"
        eng._gain_resource(st, "charge", 2.0)
        assert math.isclose(st.resources["charge"], 3.0)
        log.clear()
        _cast(eng, "1003", "100301")
        ours = _hit_amounts(log, source="1003")
        theirs = run_optimizer(optimizer_driver, _opt_himeko1003("fua"))

        assert ours == pytest.approx([_hm(1.0), _hm(1.4)], rel=REL_TOL), (
            "普攻+追击两段 vs 手算")
        assert theirs["hits"][0]["atk_scaling"] == pytest.approx(1.4, rel=REL_TOL)
        assert ours[1] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), (
            "追击段双方互对")
        assert math.isclose(st.resources["charge"], 0.0), "满层触发后清空"
        assert math.isclose(st.current_energy, 30.0), "普攻 20 + 追击 10（tbgd）"


# ===========================================================================
# L2 瓦尔特 1004（对方 1000/WeltB1.ts 全实现——B1 加强版套件，我方 fixture 同版）
# ===========================================================================

class TestWeltCrosscheck:
    """瓦尔特 E0：普攻+审判段三方全等（R-TR1 收官）/战技弹射 5 段+审判段/终结技
    失重链/天赋附加段 R-WT2 收官（段数口径）/Retribution R-WT1/EHR 转换 R-WT3."""

    def test_basic(self, optimizer_driver):
        """R-TR1 收官：普攻+审判段——我方 794.78784/虚数 0.288（fixture 回填）vs
        对方同值，三方全等（原差 1.28×1.288 = 1.64864 消灭）."""
        eng, log = _make_logged(_solo_compiled("1004", enemies=_dummy("e1", "imaginary")))
        st = eng.state.actors["1004"]
        st.resources["_welt_slow_p"] = 0.0        # 关减速掷（隔离天赋触发——纯倍率场）
        log.clear()
        _cast(eng, "1004", "1100401")
        ours = _hit_amounts(log, source="1004")
        theirs = run_optimizer(optimizer_driver, _opt_welt("basic"))

        assert ours[:2] == pytest.approx([_wt(1.0), _wt(0.8)], rel=REL_TOL), (
            "我方普攻+审判段（fixture 回填面板）vs 手算")
        assert [h["atk_scaling"] for h in theirs["hits"]] == pytest.approx(
            [1.0, 0.8], rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "主段互对"
        assert ours[1] == pytest.approx(theirs["hits"][1]["damage"], rel=REL_TOL), "审判段互对"

    def test_basic_skill(self, optimizer_driver):
        """普攻 [1.0, 审判 0.8]/战技主段+4 弹射 3.6+审判 0.864 全等（R-TR1 收官）."""
        eng, log = _make_logged(_solo_compiled("1004", enemies=_dummy("e1", "imaginary")))
        st = eng.state.actors["1004"]
        st.resources["_welt_slow_p"] = 0.0        # 关减速掷（隔离天赋触发）
        log.clear()
        _cast(eng, "1004", "1100401")
        _cast(eng, "1004", "1100402")
        ours = _hit_amounts(log, source="1004")
        theirs_basic = run_optimizer(optimizer_driver, _opt_welt("basic"))
        theirs_skill = run_optimizer(optimizer_driver, _opt_welt("skill"))

        assert ours[:2] == pytest.approx([_wt(1.0), _wt(0.8)], rel=REL_TOL), (
            "普攻+审判段 vs 手算")
        assert ours[2] == pytest.approx(_wt(0.72), rel=REL_TOL), "战技主段 vs 手算"
        assert sum(ours[2:7]) == pytest.approx(_wt(3.6), rel=REL_TOL), (
            "战技主段+4 弹射合计（expected 取首全落 e1）")
        assert ours[7] == pytest.approx(_wt(0.864), rel=REL_TOL), "战技审判段 vs 手算"
        assert [h["atk_scaling"] for h in theirs_basic["hits"]] == pytest.approx(
            [1.0, 0.8], rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs_basic["hits"][0]["damage"], rel=REL_TOL)
        assert ours[1] == pytest.approx(theirs_basic["hits"][1]["damage"], rel=REL_TOL)
        assert theirs_skill["hits"][0]["atk_scaling"] == pytest.approx(3.6, rel=REL_TOL), (
            "对方弹射聚合单发 3.6（段数差）")
        assert sum(ours[2:7]) == pytest.approx(
            theirs_skill["hits"][0]["damage"], rel=REL_TOL), "战技总和双方互对"
        assert ours[7] == pytest.approx(theirs_skill["hits"][1]["damage"], rel=REL_TOL), (
            "审判段双方互对")

    def test_ult_weightless_chain(self, optimizer_driver):
        """终结技 1.5 AoE：先挂失重（def −0.4）后伤——本发双方同吃比等；
        钉 10 层钉 R-WT1（Retribution 主件我方未实现，对方增伤池 +1.0）."""
        eng, log = _make_logged(_solo_compiled("1004", enemies=_dummy("e1", "imaginary")))
        st = eng.state.actors["1004"]
        log.clear()
        _fire_ult(eng, "1004", "1100403", energy=120.0)
        ours = _hit_amounts(log, source="1004")
        cond = {"enemyWeightless": True}
        theirs_ult = run_optimizer(optimizer_driver, _opt_welt("ult", cond=cond))
        theirs_r10 = run_optimizer(optimizer_driver, _opt_welt(
            "ult", cond={"enemyWeightless": True, "retributionDmgStacks": 10}))

        hand = _wt(1.5, defz=WT_DEFZ_WL)
        assert ours == pytest.approx([hand], rel=REL_TOL), (
            "终结技本发（先挂后伤吃自身失重）vs 手算")
        assert ours[0] == pytest.approx(theirs_ult["hits"][0]["damage"], rel=REL_TOL), (
            "0 层档双方互对")
        assert "WELT_WEIGHTLESS" in eng.state.actors["e1"].modifiers
        assert theirs_r10["hits"][0]["damage"] == pytest.approx(
            _wt(1.5, defz=WT_DEFZ_WL, boost=WT_IM + 1.0), rel=REL_TOL), (
            "对方 10 层档 vs 手算")
        assert theirs_r10["hits"][0]["damage"] / ours[0] == pytest.approx(
            2.144 / 1.144, rel=REL_TOL), "R-WT1 差恰为 2.144/1.144（Retribution 未实现——2026-09-24 面板修正后新值，旧 2.288/1.288 作废）"
        bd = theirs_r10["hits"][0]["breakdown"]
        for k, v in (("defMulti", WT_DEFZ_WL), ("dmgBoostMulti", 2.144)):
            assert bd[k] == pytest.approx(v, rel=REL_TOL), f"乘区 {k}"
        assert math.isclose(st.current_energy, 10.0), (
            "120 全扣 + 终结技 5 + 大行迹 11004103 +5（已收）")

    def test_talent_r_wt2_closeout(self, optimizer_driver):
        """R-WT2 收官（B-WT① 换绑）：天赋时空扭曲=虚数附加段全乘区（category
        additional + _tw_proc 独立防递归闩——旧 category true 平值跳乘区退役），
        单发三方全等（原差 0.5×0.9×1.025×1.288 消灭）；段数口径差（我方逐 hit
        触发——普攻/审判段各带 1 发；对方按行动折叠 basic×1——官方逐 hit 泛指待实测）."""
        eng, log = _make_logged(_solo_compiled("1004", enemies=_dummy("e1", "imaginary")))
        st = eng.state.actors["1004"]
        st.resources["_welt_slow_p"] = 0.0        # 手动挂减速（隔离减速掷噪音）
        _inject(eng, "e1", "WELT_SLOW", {"spd_pct": -0.1})
        log.clear()
        _cast(eng, "1004", "1100401")
        ours = _hit_amounts(log, source="1004")
        theirs = run_optimizer(optimizer_driver, _opt_welt(
            "basic", cond={"enemySlowed": True}))

        hand_talent = 1.0 * WT_ATK * 0.5 * 0.9 * WT_CZ * (1 + WT_IM)   # 全乘区附加段
        assert ours[0] == pytest.approx(_wt(1.0), rel=REL_TOL), "普攻主段 vs 手算"
        assert ours[1] == pytest.approx(hand_talent, rel=REL_TOL), (
            "天赋附加段=1.0×ATK 全乘区（B-WT① 换绑后）vs 手算")
        assert ours[2] == pytest.approx(_wt(0.8), rel=REL_TOL), "审判段 vs 手算"
        assert ours[3] == pytest.approx(hand_talent, rel=REL_TOL), (
            "审判段同带 1 发天赋（我方逐 hit 触发口径——段数差）")
        assert [h["atk_scaling"] for h in theirs["hits"]] == pytest.approx(
            [1.0, 0.8, 1.0], rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert ours[2] == pytest.approx(theirs["hits"][1]["damage"], rel=REL_TOL)
        assert theirs["hits"][2]["damage"] == pytest.approx(hand_talent, rel=REL_TOL), (
            "对方天赋段（全乘区）vs 手算")
        assert ours[1] == pytest.approx(theirs["hits"][2]["damage"], rel=REL_TOL), (
            "R-WT2 收官：天赋段双方互对（乘区差消灭）")

    def test_ehr_conversion_r_wt3_divergence(self, optimizer_driver):
        """R-WT3：大行迹 11004103 EHR>40% 转 ATK 我方未实现——EHR 钉 0.5 场对方
        +0.2×base（dynamic conversion），差恰为 1.15625."""
        eng, log = _make_logged(_solo_compiled("1004", enemies=_dummy("e1", "imaginary")))
        st = eng.state.actors["1004"]
        st.resources["_welt_slow_p"] = 0.0
        log.clear()
        _cast(eng, "1004", "1100401")
        ours = _hit_amounts(log, source="1004")
        theirs = run_optimizer(optimizer_driver, _opt_welt("basic", ehr=0.5))

        assert theirs["stats"]["atk"] == pytest.approx(
            WT_ATK + WT_EHR_CONV, rel=REL_TOL), "对方 EHR 0.5 档 +0.2×base 回显"
        assert theirs["hits"][0]["damage"] / ours[0] == pytest.approx(
            (WT_ATK + WT_EHR_CONV) / WT_ATK, rel=REL_TOL), (
            "R-WT3 差恰为 1.15625（EHR 转 ATK 未实现）")


# ===========================================================================
# L2 银狼 1006（对方 1000/SilverWolfB1.ts 全实现——B1 加强版套件，我方 fixture
# 同版单轨 11006xx）
# ===========================================================================

class TestSilverWolfCrosscheck:
    """银狼 E0：普攻/战技三方全等（R-TR1+R-SW3 双收官）/终结技 AoE 减防链/抗性削
    R-SW1/天赋减防缺陷 R-SW2."""

    def test_basic_closeout(self, optimizer_driver):
        """R-TR1+R-SW3 收官：普攻——我方 883.65816/量子 0.08（fixture 行迹回填
        +11006103 旁注 EHR 0.18 档 +0.1 已收）vs 对方全链同值，三方全等
        （原复合差与 R-SW3 单因子 1.19231 全消灭）."""
        eng, log = _make_logged(_solo_compiled("1006", enemies=_dummy("e1", "quantum")))
        log.clear()
        _cast(eng, "1006", "1100601")
        ours = _hit_amounts(log, source="1006")
        theirs = run_optimizer(optimizer_driver, _opt_silverwolf("basic"))

        hand = _sw(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方（fixture 全链面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"
        assert math.isclose(
            eng.pipeline.effective_stats(eng.state.actors["1006"])["atk"],
            SW_ATK_FULL, rel_tol=1e-9), "我方旁注转换面板 883.65816（0.28+0.10 加算）"
        assert theirs["stats"]["atk"] == pytest.approx(SW_ATK_FULL, rel=REL_TOL), (
            "对方钉面板 ×1.28+自算旁注 0.10×白值 回显")

    def test_basic_skill(self, optimizer_driver):
        """普攻 1.0/战技 1.96 双链全等（R-TR1+R-SW3 收官——无注入拐杖）."""
        eng, log = _make_logged(_solo_compiled("1006", enemies=_dummy("e1", "quantum")))
        log.clear()
        _cast(eng, "1006", "1100601")
        _cast(eng, "1006", "1100602")
        ours = _hit_amounts(log, source="1006")
        theirs_basic = run_optimizer(optimizer_driver, _opt_silverwolf("basic"))
        theirs_skill = run_optimizer(optimizer_driver, _opt_silverwolf("skill"))

        assert ours[0] == pytest.approx(_sw(1.0), rel=REL_TOL), "普攻 vs 手算"
        assert ours[1] == pytest.approx(_sw(1.96), rel=REL_TOL), "战技 vs 手算"
        assert ours[0] == pytest.approx(theirs_basic["hits"][0]["damage"], rel=REL_TOL)
        assert ours[1] == pytest.approx(theirs_skill["hits"][0]["damage"], rel=REL_TOL)
        assert theirs_skill["hits"][0]["atk_scaling"] == pytest.approx(1.96, rel=REL_TOL)

    def test_ult_def_shred_chain(self, optimizer_driver):
        """终结技 3.8 AoE：先挂 SW_DEF_DOWN（def −0.45）后伤——本发双方同吃比等
        （≡DEF_PEN 0.45；官方 B1「all enemies」AoE 双源核实——复核②）."""
        eng, log = _make_logged(_solo_compiled("1006", enemies=_dummy("e1", "quantum")))
        st = eng.state.actors["1006"]
        log.clear()
        _fire_ult(eng, "1006", "1100603", energy=110.0)
        ours = _hit_amounts(log, source="1006")
        theirs = run_optimizer(optimizer_driver, _opt_silverwolf(
            "ult", cond={"ultDefShredDebuff": True}))

        hand = _sw(3.8, defz=SW_DEFZ_ULT)
        assert ours == pytest.approx([hand], rel=REL_TOL), (
            "终结技本发（先挂后伤吃自身减防）vs 手算")
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"
        assert theirs["hits"][0]["atk_scaling"] == pytest.approx(3.8, rel=REL_TOL)
        assert theirs["hits"][0]["breakdown"]["defMulti"] == pytest.approx(
            SW_DEFZ_ULT, rel=REL_TOL)
        assert "SW_DEF_DOWN" in eng.state.actors["e1"].modifiers
        assert math.isclose(st.current_energy, 5.0), "110 全扣 + 回 5"

    def test_res_shred_r_sw1_divergence(self, optimizer_driver):
        """R-SW1：战技全抗削 13% 我方未实现（res_pen 挂敌方死键摘除）——钉
        skillResShredDebuff=true 场 对方抗区 ×1.13."""
        eng, log = _make_logged(_solo_compiled("1006", enemies=_dummy("e1", "quantum")))
        log.clear()
        _cast(eng, "1006", "1100601")
        ours = _hit_amounts(log, source="1006")
        theirs = run_optimizer(optimizer_driver, _opt_silverwolf(
            "basic", cond={"skillResShredDebuff": True}))

        assert theirs["hits"][0]["damage"] == pytest.approx(
            _sw(1.0, res=1.13), rel=REL_TOL), "对方抗性削档 vs 手算"
        assert theirs["hits"][0]["damage"] / ours[0] == pytest.approx(1.13, rel=REL_TOL), (
            "R-SW1 差恰为抗区 1.13")
        assert theirs["hits"][0]["breakdown"]["resMulti"] == pytest.approx(1.13, rel=REL_TOL)

    def test_talent_def_bug_r_sw2_divergence(self, optimizer_driver):
        """R-SW2：天赋减防类缺陷我方未实现（随机三类无通道——我方第 1 类减攻承载；
        对方减防类 12% 常开折叠）——钉 talentDefShredDebuff=true 场防区比."""
        eng, log = _make_logged(_solo_compiled("1006", enemies=_dummy("e1", "quantum")))
        log.clear()
        _cast(eng, "1006", "1100601")
        ours = _hit_amounts(log, source="1006")
        theirs = run_optimizer(optimizer_driver, _opt_silverwolf(
            "basic", cond={"talentDefShredDebuff": True}))

        assert theirs["hits"][0]["damage"] == pytest.approx(
            _sw(1.0, defz=SW_DEFZ_TALENT), rel=REL_TOL), "对方减防缺陷档 vs 手算"
        assert theirs["hits"][0]["damage"] / ours[0] == pytest.approx(
            SW_DEFZ_TALENT / 0.5, rel=REL_TOL), (
            "R-SW2 差恰为防区 0.53191/0.5（随机读法双偏）")
        assert "SW_BUG_ATK" in eng.state.actors["e1"].modifiers, (
            "我方天赋缺陷按第 1 类减攻挂载（随机通道缺）")


# ---------------------------------------------------------------------------

def _sa(mult: float, *, atk: float = SA_ATK, cz: float = SA_CZ) -> float:
    """1108 期望伤害：倍率×ATK×防御区 0.5×未击破 0.9×期望暴击（增伤池 1.0）."""
    return mult * atk * 0.5 * 0.9 * cz



# ===========================================================================
# L2 桑博 1108（对方 1100/Sampo.ts 全实现）——弹射+风化 DoT 族
# ===========================================================================

class TestSampoCrosscheck:
    """桑博 E0：普攻三方全等（R-TR1 收官）/战技弹射 5 段/终结技 AoE/风化 tick
    R-SA1+R-SA2 收官（2026-09-22 双通道合并转三方全等）."""

    def test_basic(self, optimizer_driver):
        """R-TR1 收官：普攻——我方 790.272×1.0（fixture 回填）vs 对方同值，
        三方全等（原差 1.28 消灭）."""
        eng, log = _make_logged(_solo_compiled("1108", enemies=_dummy("e1", "wind")))
        log.clear()
        _cast(eng, "1108", "110801")
        ours = _hit_amounts(log, source="1108")
        theirs = run_optimizer(optimizer_driver, _opt_sampo("basic"))

        hand = _sa(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方（fixture 回填面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"

    def test_skill_and_ult(self, optimizer_driver):
        """战技主段+4 弹射 2.8（对方聚合单发——段数差）/终结技 1.6 AoE 双链
        全等（R-TR1 收官）；大行迹回能对账."""
        eng, log = _make_logged(_solo_compiled("1108", enemies=_dummy("e1", "wind")))
        st = eng.state.actors["1108"]
        log.clear()
        _cast(eng, "1108", "110802")
        _fire_ult(eng, "1108", "110803", energy=120.0)
        ours = _hit_amounts(log, source="1108")
        theirs_skill = run_optimizer(optimizer_driver, _opt_sampo("skill"))
        theirs_ult = run_optimizer(optimizer_driver, _opt_sampo("ult"))

        assert len(ours) == 6, "战技 5 段 + 终结技 1 段"
        assert sum(ours[:5]) == pytest.approx(_sa(2.8), rel=REL_TOL), "战技 5 段合计 vs 手算"
        assert ours[5] == pytest.approx(_sa(1.6), rel=REL_TOL), "终结技 vs 手算"
        assert theirs_skill["hits"][0]["atk_scaling"] == pytest.approx(2.8, rel=REL_TOL)
        assert sum(ours[:5]) == pytest.approx(
            theirs_skill["hits"][0]["damage"], rel=REL_TOL), "战技总和双方互对"
        assert ours[5] == pytest.approx(theirs_ult["hits"][0]["damage"], rel=REL_TOL), (
            "终结技双方互对（DoT 易伤双方同不伤直伤）")
        assert math.isclose(st.current_energy, 15.0), (
            "钉 120 全扣 + 终结技 5 + 大行迹 1108102 +10（战技 6 被钉值覆盖）")

    def test_wind_shear_dot_r_sa1_sa2_closeout(self, optimizer_driver):
        """R-SA1+R-SA2 收官：风化 tick（普攻 1 层档 0.52）三方全等——声明式 dot
        通道承载（不暴击+施加时刻快照+dot_base_chance 0.65×(1+EHR 0.18)=0.767
        期望权重）vs 对方 standardDot 同口径（原差 0.65/1.025 消灭）；终结技 DoT
        易伤已收（vulnerability+hit_condition dot 承伤 scoped 件）→ 易伤档亦三方
        全等（原差 1.3×0.65/1.025 消灭）."""
        eng, log = _make_logged(_solo_compiled("1108", enemies=_dummy("e1", "wind")))
        _cast(eng, "1108", "110801")
        assert "WIND_SHEAR" in eng.state.actors["e1"].modifiers, "天赋风化挂载（恒中档）"
        log.clear()
        eng._tick_dots(eng.state.actors["e1"])   # 声明式跳伤走引擎 A 类结算
        ours = [e["amount"] for e in log
                if e.get("reason") == "dot" and e.get("source") == "1108"]
        theirs_off = run_optimizer(optimizer_driver, _opt_sampo("dot"))
        theirs_on = run_optimizer(optimizer_driver, _opt_sampo(
            "dot", cond={"targetDotTakenDebuff": True}))

        hand = 0.52 * SA_ATK * 0.5 * 0.9 * 0.65 * 1.18   # 不暴击×0.767 期望权重
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方风化跳 vs 手算"
        assert theirs_off["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert theirs_on["hits"][0]["damage"] == pytest.approx(hand * 1.3, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs_off["hits"][0]["damage"], rel=REL_TOL), (
            "R-SA1 收官：双方互对（原差 0.65/1.025 消灭）")
        # R-SA2：我方易伤件已收——终结技挂 SAMPO_DOT_VULN 后 tick 吃 ×1.3 双方同值
        #（清风化回 1 层口径：对方 dot 按 1 层建模——tickCoefficient 钉 1）
        eng2, log2 = _make_logged(_solo_compiled("1108", enemies=_dummy("e1", "wind")))
        _fire_ult(eng2, "1108", "110803", energy=120.0)   # 挂易伤 + 风化 1 层
        eng2._remove_modifier(eng2.state.actors["e1"], "WIND_SHEAR", "replace")
        _cast(eng2, "1108", "110801")   # 重新挂风化 1 层
        log2.clear()
        eng2._tick_dots(eng2.state.actors["e1"])
        ours_on = [e["amount"] for e in log2
                   if e.get("reason") == "dot" and e.get("source") == "1108"]
        assert ours_on == pytest.approx([hand * 1.3], rel=REL_TOL), (
            "我方风化跳（易伤档）vs 手算")
        assert ours_on[0] == pytest.approx(theirs_on["hits"][0]["damage"], rel=REL_TOL), (
            "R-SA2 收官：双方互对（原差 1.3×0.65/1.025 消灭）")


# ---------------------------------------------------------------------------
# 卢卡 1111（物理；行迹 atk 0.28——B-TR① 已回填 fixture；EHR/DEF 节点不伤）
LK_ATK_W, LK_HP, LK_DEF, LK_SPD = 582.12, 917.28, 485.1, 103
LK_ATK = LK_ATK_W * 1.28                        # 745.1136
LK_CZ = 1 + 0.05 * 0.5                          # 1.025
LK_BLEED = 3.38                                 # 裂伤上限支（min(24% Max, 338% ATK)——假人走上限）
LK_DETONATE = 0.85 * LK_BLEED                   # 2.873（天赋引爆 lv10）


def _lk(mult: float, *, atk: float = LK_ATK, vuln: float = 0.0) -> float:
    """1111 期望伤害：倍率×ATK×防御区 0.5×未击破 0.9×期望暴击×易伤区（增伤池 1.0）."""
    return mult * atk * 0.5 * 0.9 * LK_CZ * (1 + vuln)


def _opt_luka(action: str, *, cond: dict | None = None):
    c = {"tickCoefficient": 1, "basicEnhanced": False, "targetUltDebuffed": False,
         "e1TargetBleeding": True, "basicEnhancedExtraHits": 3, "e4TalentStacks": 4}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1111", "eidolon": 0,
            "action": action, "element": "physical", "conditionals": c,
            "base": {"atk": LK_ATK_W, "hp": LK_HP, "def": LK_DEF, "spd": LK_SPD},
            "attacker": {"atk": LK_ATK, "hp": LK_HP, "def": LK_DEF, "spd": LK_SPD,
                         "cr": 0.05, "cd": 0.5},
            "self_path": "Nihility",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


# ===========================================================================
# L2 卢卡 1111（对方 1100/Luka.ts 全实现）——战意循环+裂伤引爆族
# ===========================================================================

class TestLukaCrosscheck:
    """卢卡 E0：普攻三方全等（R-TR1 收官）/战技/裂伤 tick 三方全等（R-LK2 已收官）/
    终结技易伤 R-LK3 时序差/强化普攻 2.0 聚合比等+引爆段 R-LK1."""

    def test_basic(self, optimizer_driver):
        """R-TR1 收官：普攻——我方 745.1136×1.0（fixture 回填）vs 对方同值，
        三方全等（原差 1.28 消灭）."""
        eng, log = _make_logged(_solo_compiled("1111", enemies=_dummy("e1", "physical")))
        log.clear()
        _cast(eng, "1111", "111101")
        ours = _hit_amounts(log, source="1111")
        theirs = run_optimizer(optimizer_driver, _opt_luka("basic"))

        hand = _lk(1.0)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方（fixture 回填面板）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"

    def test_skill_and_bleed_dot(self, optimizer_driver):
        """战技 1.2 比等（裂伤挂载双方同构）；裂伤跳 R-LK2 已收官（2026-09-23 迁声明式
        dot 通道——不暴击+施加时刻快照+EHR 命中区截 1.0 中性）——三方全等."""
        eng, log = _make_logged(_solo_compiled("1111", enemies=_dummy("e1", "physical")))
        log.clear()
        _cast(eng, "1111", "111102")
        ours_skill = _hit_amounts(log, source="1111")
        assert "LUKA_BLEED" in eng.state.actors["e1"].modifiers
        log.clear()
        eng._tick_dots(eng.state.actors["e1"])   # 声明式跳伤走引擎 A 类结算（非 on_turn_start 事件）
        ours_dot = [e["amount"] for e in log
                    if e.get("reason") == "dot" and e.get("source") == "1111"]
        theirs_skill = run_optimizer(optimizer_driver, _opt_luka("skill"))
        theirs_dot = run_optimizer(optimizer_driver, _opt_luka("dot"))

        assert ours_skill == pytest.approx([_lk(1.2)], rel=REL_TOL), "战技 vs 手算"
        assert ours_skill[0] == pytest.approx(
            theirs_skill["hits"][0]["damage"], rel=REL_TOL), "战技双方互对"
        hand_dot = LK_BLEED * LK_ATK * 0.5 * 0.9   # 上限支×防御区×未击破（DoT 不暴击）
        assert ours_dot == pytest.approx([hand_dot], rel=REL_TOL), (
            "我方裂伤跳（声明式 dot 通道·上限支不暴击）vs 手算")
        assert theirs_dot["hits"][0]["damage"] == pytest.approx(
            hand_dot, rel=REL_TOL), "对方 dot vs 手算"
        assert ours_dot[0] == pytest.approx(
            theirs_dot["hits"][0]["damage"], rel=REL_TOL), (
            "R-LK2 收官：双方互对（原差 1/1.025 消灭——旧事件承载 tick 期望暴击区随迁移摘除）")

    def test_ult_r_lk3_and_post_ult_vuln(self, optimizer_driver):
        """R-LK3：终结技易伤时序——我方伤后挂（本发 3.3 裸）vs 对方常开折叠进本发
        （×1.2）；后续普攻双方同吃 0.2 比等；战意 +2 与循环制动回能对账."""
        eng, log = _make_logged(_solo_compiled("1111", enemies=_dummy("e1", "physical")))
        st = eng.state.actors["1111"]
        log.clear()
        _fire_ult(eng, "1111", "111103", energy=130.0, target="e1")
        ours_ult = _hit_amounts(log, source="1111")
        assert "LUKA_VULN" in eng.state.actors["e1"].modifiers
        assert math.isclose(st.resources["fighting_will"], 3.0), (
            "入场 1（on_battle_start）+ 终结技战意 +2")
        log.clear()
        _cast(eng, "1111", "111101")
        ours_basic = _hit_amounts(log, source="1111")
        theirs_off = run_optimizer(optimizer_driver, _opt_luka("ult"))
        theirs_on = run_optimizer(optimizer_driver, _opt_luka(
            "ult", cond={"targetUltDebuffed": True}))
        theirs_basic = run_optimizer(optimizer_driver, _opt_luka(
            "basic", cond={"targetUltDebuffed": True}))

        assert ours_ult == pytest.approx([_lk(3.3)], rel=REL_TOL), (
            "终结技本发（伤后挂不吃易伤）vs 手算")
        assert ours_ult[0] == pytest.approx(theirs_off["hits"][0]["damage"], rel=REL_TOL), (
            "钉 false 双方互对")
        assert theirs_on["hits"][0]["damage"] / ours_ult[0] == pytest.approx(
            1.2, rel=REL_TOL), "R-LK3 差恰为 1.2（时序差——对方折叠进本发）"
        assert ours_basic == pytest.approx([_lk(1.0, vuln=0.2)], rel=REL_TOL), (
            "后续普攻吃易伤 vs 手算")
        assert ours_basic[0] == pytest.approx(
            theirs_basic["hits"][0]["damage"], rel=REL_TOL), "后续攻击双方同吃比等"
        assert math.isclose(st.current_energy, 34.0), (
            "130 全扣 + 终结技 5 + 战意 +2×循环制动 6 + 普攻 20 + 普攻战意 +1×循环制动 3")

    def test_enhanced_basic_and_detonation(self, optimizer_driver):
        """强化普攻：直冲 3 段+碎天+粉碎 3 段=2.0 与对方聚合单发比等（段数差）；
        引爆段 R-LK1——对方无落点，我方 0.85×正典跳伤值（2026-10-12 落地 trigger_dot
        声明式：reason='dot' 不暴击，绕路钩 hit 链期望暴击 ×1.025 偏差消灭）vs 手算钉."""
        eng, log = _make_logged(_solo_compiled("1111", enemies=_dummy("e1", "physical")))
        st = eng.state.actors["1111"]
        _cast(eng, "1111", "111102")               # 入场 1+战技 1=2 层 + 裂伤挂载
        log.clear()
        _cast(eng, "1111", "111108")
        ours = _hit_amounts(log, source="1111")
        ours_det = [e["amount"] for e in log
                    if e.get("reason") == "dot" and e.get("source") == "1111"
                    and e.get("target") == "e1"]
        theirs = run_optimizer(optimizer_driver, _opt_luka(
            "basic", cond={"basicEnhanced": True}))

        # 段序：直冲×3（instances）→ 碎天 hook → 粉碎×3 hook（引爆走正典 dot 通道不入 hit 列）
        assert len(ours) == 7, "直冲 3+碎天 1+粉碎 3（引爆改 reason='dot' 正典通道——下行钉）"
        direct = sum(ours)
        assert direct == pytest.approx(_lk(2.0), rel=REL_TOL), (
            "直冲 0.6+碎天 0.8+粉碎 0.6=2.0 vs 手算")
        assert theirs["hits"][0]["atk_scaling"] == pytest.approx(2.0, rel=REL_TOL), (
            "对方聚合 0.2×3+0.8+3×0.2=2.0 单发")
        assert direct == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), (
            "直伤总和双方互对（段数差）")
        assert ours_det == pytest.approx([LK_DETONATE * LK_ATK * 0.5 * 0.9], rel=REL_TOL), (
            "R-LK1 引爆段 0.85×正典跳伤值（上限支×防御区×未击破——DoT 不暴击；"
            "快照基数与自然跳伤同单漏斗；对方无落点）")
        assert math.isclose(st.resources["fighting_will"], 0.0), "强化普攻耗 2 层"
