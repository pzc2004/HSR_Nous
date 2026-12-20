"""L3 装备级对拍·残部续波（扩展②续三）：首批 6+4（equipment.py）、 批量波 25+14（equipment_batch.py）、专光扫荡 22（equipment_batch2.py）之后的 残部续波—…。

三方比对口径见 `tests/_crosscheck_kit.py` 与 `scripts/crosscheck/crosscheck.mts`。
"""
from __future__ import annotations


import pytest

from hsr_nous.sim.state import Modifier, ShieldInstance

from tests._crosscheck_kit import (AC_ATK, BREAK_BASE_10_WIND, CA_ATK, CA_CD, CA_CR, CA_HP, CA_Q, CY_ATK_W, CY_WIND, GP_ATK_W, GP_CZ, GP_DEF_W, GP_HP, GP_ICE, HT_ATK, LC_ATK_W, LC_CZ, PH_ATK, PH_CD, PH_CR, PH_HP, REL_TOL, RT_ATK, RT_CD, RT_CR, Z, ZR, Z_CA_CRIT, Z_CY, Z_PH, _POLICY, _acheron_opt, _break_amounts, _ca_opt, _cast, _clean_knots, _compiled, _cy_opt, _eff, _emit, _fragile_toughness, _gp_opt, _herta_opt, _hit_amounts, _hits_of, _inject, _inject_debuffs, _lc, _lc55_opt, _make_logged, _member_build, _pha_opt, _ratio_opt, _rt_panel, _summon_nw, _team_build2, _ult, _ult_at, optimizer_driver, run_optimizer)
# ---------------------------------------------------------------------------
# 口径常数（本批新增；载体既有常数从各波文件复用）
# ---------------------------------------------------------------------------

# 光锥白值（fixture base_stats 终审值；仅 atk 进手算锚，hp/def 本波不进伤害式）
LC20000_ATK = 317.52
LC20002_ATK = 370.44000000000005
LC20005_ATK = 317.52
LC20018_ATK = 317.52
LC20022_ATK = 423.36
LC20022_HP = 635.04
LC21005_ATK = 476.28
LC21011_ATK = 423.36
LC21024_ATK = 476.28
LC21026_ATK = 476.28
LC21029_ATK = 529.2
LC21031_ATK = 529.2
LC21034_ATK = 529.2
LC21036_ATK = 423.36
LC21038_ATK = 476.28
LC21039_ATK = 370.44000000000005
LC21040_ATK = 476.28
LC21041_ATK = 476.28
LC21042_ATK = 476.28
LC21043_ATK, LC21043_DEF = 370.44000000000005, 463.04999999999995
LC21044_ATK = 476.28
LC21046_ATK = 423.36
LC21051_ATK = 476.28
LC21051_HP = 952.56
LC21052_ATK = 529.2
LC21052_HP = 1058.4
LC21055_ATK = 476.28
LC21056_ATK = 476.28
LC21060_ATK = 529.2
LC21061_ATK = 529.2
LC21062_ATK = 529.2
LC22002_ATK = 476.28
LC22003_ATK = 476.28
LC22004_ATK = 476.28
LC22005_ATK = 476.28
LC23011_ATK = 423.36
LC23027_ATK = 582.1199999999999
LC23029_ATK = 582.1199999999999
LC23037_ATK = 635.04
LC23056_ATK = 635.04


# ---------------------------------------------------------------------------
# 对方侧场景模子（装备/队友扩展版；载体本体条件开关从各波文件复用）
# ---------------------------------------------------------------------------






# ===========================================================================
# 光锥对拍——智识载体（黑塔 1013）
# ===========================================================================

class TestLC21034PeacefulDay:
    """今日亦是和平的一日 S1（黑塔）：常驻增伤 min(能量上限,160)×0.2%/点 = 22%."""

    def test_max_energy_dmg(self, optimizer_driver):
        """黑塔能量上限 110 → 增伤 22%（min(110,160)×0.2%——对方读 base_energy
        场景槽同式）."""
        eng, log = _make_logged(_compiled(_member_build("1013", lc="21034"), "ice"))
        _cast(eng, "1013", "101301")
        ours = _hit_amounts(log, source="1013")
        white = HT_ATK + LC21034_ATK
        sc = _herta_opt(
            "basic", atk=white,
            equipment=_lc("21034", "Erudition", {"maxEnergyDmgBoost": True}))
        sc["base_energy"] = 110.0
        theirs = run_optimizer(optimizer_driver, sc)

        hand = 1.0 * white * Z * 1.22
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 22%（110 点×0.2%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21040CosmosFell:
    """银河沦陷日 S1（黑塔）：常驻攻击 16%（属性段）+ 暴伤 20%（未实现——施放攻击后
    ≥2 被击目标带弱点才挂，has_weakness 双缺口）."""

    def test_permanent_atk(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1013", lc="21040"), "ice"))
        _cast(eng, "1013", "101301")
        ours = _hit_amounts(log, source="1013")
        white = HT_ATK + LC21040_ATK
        atk = white * 1.16                       # LC 属性段（对方钉面板）
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "basic", atk=white, extra_attacker={"atk": atk},
            equipment=_lc("21040", "Erudition", {"cdBuffActive": False})))

        hand = 1.0 * atk * Z
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻攻击 16% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_cd_divergence(self, optimizer_driver):
        """S12 结构差：暴伤 20%（我方未实现）→ 钉 true：对方/我方 =
        (1+0.05×0.7)/1.025 = 1.035/1.025 ≈ 1.009756."""
        eng, log = _make_logged(_compiled(_member_build("1013", lc="21040"), "ice"))
        _cast(eng, "1013", "101301")
        ours = _hit_amounts(log, source="1013")[0]
        white = HT_ATK + LC21040_ATK
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "basic", atk=white, extra_attacker={"atk": white * 1.16},
            equipment=_lc("21040", "Erudition", {"cdBuffActive": True})))

        assert ours == pytest.approx(1.0 * white * 1.16 * Z, rel=REL_TOL), (
            "我方无暴伤段 vs 手算")
        assert theirs["hits"][0]["damage"] / ours == pytest.approx(1.035 / 1.025, rel=REL_TOL)


class TestLC21060WheatDream:
    """氤氲麦香的梦 S1（黑塔）：常驻 CR 12%（属性段）+ 终结技/追击增伤 24%."""

    def test_ult_fua_dmg(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1013", lc="21060"), "ice"))
        _ult(eng, "1013", "101303", 120.0)
        ours = _hit_amounts(log, source="1013")
        white = HT_ATK + LC21060_ATK
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "ult", atk=white, extra_attacker={"cr": 0.17},
            equipment=_lc("21060", "Erudition", {"ultFuaDmgBoost": True})))

        hand = 2.0 * white * 0.5 * 0.9 * (1 + 0.17 * 0.5) * 1.24
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方大招（+24%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC22004CosmicEnterprise:
    """宇宙大生意 S1（黑塔）：常驻攻击 8%（属性段）+ 弱点种类增伤 4%/种（未实现）."""

    def test_permanent_atk(self, optimizer_driver):
        """常驻攻击 8% + 1 弱点增伤 4%（2026-09-23 落地后常驻件按假人现场弱点计数
        ——匹配弱点假人=1 种 → 1.04 池，对方 weaknessTypes=1 同钉）."""
        eng, log = _make_logged(_compiled(_member_build("1013", lc="22004"), "ice"))
        _cast(eng, "1013", "101301")
        ours = _hit_amounts(log, source="1013")
        white = HT_ATK + LC22004_ATK
        atk = white * 1.08
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "basic", atk=white, extra_attacker={"atk": atk},
            equipment=_lc("22004", "Erudition", {"weaknessTypes": 1})))

        hand = 1.0 * atk * Z * 1.04
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 8%+1 弱点 4% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_weakness_types_divergence(self, optimizer_driver):
        """S1 已收官（2026-09-23）：弱点种类增伤——weakness_count 宿主函数 +
        hit_stat_exprs 命中域表达式值槽落地（LC_22004_WEAKNESS 常驻件
        all_dmg=param_2×min(weakness_count,7)）。7 弱点假人场双方同池 1.28，三方全等."""
        seven = [{"actor_id": "e1", "name": "假人", "hp": 1e9, "spd": 100, "atk": 1000,
                  "def": 1000, "max_toughness": 9999,
                  "weakness": ["physical", "fire", "ice", "thunder", "wind",
                               "quantum", "imaginary"]}]
        eng, log = _make_logged(_compiled(_member_build("1013", lc="22004"), "ice",
                                          enemies=seven))
        _cast(eng, "1013", "101301")
        ours = _hit_amounts(log, source="1013")[0]
        white = HT_ATK + LC22004_ATK
        theirs = run_optimizer(optimizer_driver, _herta_opt(
            "basic", atk=white, extra_attacker={"atk": white * 1.08},
            equipment=_lc("22004", "Erudition", {"weaknessTypes": 7})))

        hand = 1.0 * white * 1.08 * Z * 1.28
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方 7 弱点场（1.28 池）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"


# ===========================================================================
# 光锥对拍——虚无载体（黄泉 1308）
# ===========================================================================

class TestLC20018HiddenShadow:
    """匿影 S1（黄泉）：战技闩 → 下一次普攻首段附加 0.6×ATK."""

    def test_skill_latch_additional(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1308", lc="20018"), "thunder"))
        _clean_knots(eng)
        _cast(eng, "1308", "130802")               # 战技 → 闩
        log.clear()
        _cast(eng, "1308", "130801")               # 普攻 → 1.0 + 附加 0.6
        ours = _hit_amounts(log, source="1308")
        white = AC_ATK + LC20018_ATK
        theirs = run_optimizer(optimizer_driver, _acheron_opt(
            "basic", atk=white,
            equipment=_lc("20018", "Nihility", {"basicAtkBuff": True})))

        hand = [1.0 * white * Z, 0.6 * white * Z]
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方普攻+附加段 vs 手算"
        assert [h["damage"] for h in theirs["hits"]] == pytest.approx(hand, rel=REL_TOL)
        assert ours == pytest.approx(
            [h["damage"] for h in theirs["hits"]], rel=REL_TOL), "双方逐段互对"


class TestLC21044BoundlessChoreo:
    """无边曼舞 S1（黄泉）：常驻 CR 8%（属性段）+ 对减速/降防敌暴伤 24%（未实现）."""

    def test_permanent_crit(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1308", lc="21044"), "thunder"))
        _clean_knots(eng)
        _cast(eng, "1308", "130801")
        ours = _hit_amounts(log, source="1308")
        white = AC_ATK + LC21044_ATK
        theirs = run_optimizer(optimizer_driver, _acheron_opt(
            "basic", atk=white, extra_attacker={"cr": 0.13},
            equipment=_lc("21044", "Nihility", {"enemyDefReducedSlowed": False})))

        hand = 1.0 * white * 0.5 * 0.9 * (1 + 0.13 * 0.5)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CR 8% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_debuffed_cd_divergence(self, optimizer_driver):
        """S2 已收官（2026-09-23）：对减速/降防敌暴伤 24%——has_stat_penalty 宿主函数
        （stat_effects 负值扫描非 buff 件）+ scoped crit_dmg 落地（LC_21044_CRIT_DMG
        hit_condition 四键析取）。减速假人（spd_pct -20% 注入件——防御区不动隔离
        单因子）双方 CD 池同 +24%，三方全等."""
        eng, log = _make_logged(_compiled(_member_build("1308", lc="21044"), "thunder"))
        _clean_knots(eng)
        eng.state.actors["e1"].modifiers["XC_SLOW"] = Modifier(
            modifier_id="XC_SLOW", name="对拍减速", modifier_type="debuff",
            duration=0, dispellable=False, stat_effects={"spd_pct": -0.2})
        _cast(eng, "1308", "130801")
        ours = _hit_amounts(log, source="1308")[0]
        white = AC_ATK + LC21044_ATK
        theirs = run_optimizer(optimizer_driver, _acheron_opt(
            "basic", atk=white, extra_attacker={"cr": 0.13},
            equipment=_lc("21044", "Nihility", {"enemyDefReducedSlowed": True})))

        hand = 1.0 * white * 0.5 * 0.9 * (1 + 0.13 * 0.74)
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方降防场（CD 0.5+0.24）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"


class TestLC21061HolidayThermae:
    """假日浴场大冒险 S1（黄泉）：常驻增伤 16%（属性段）+ 首段挂易伤 10%."""

    def test_vulnerability_window(self, optimizer_driver):
        """首击钉 S3（我方挂标在命中后=首击不吃；对方 VULNERABILITY 恒开）→
        首击 1.10；第 2 击双方比等."""
        eng, log = _make_logged(_compiled(_member_build("1308", lc="21061"), "thunder"))
        _clean_knots(eng)
        _cast(eng, "1308", "130801")
        first = _hit_amounts(log, source="1308")[0]
        white = AC_ATK + LC21061_ATK
        theirs = run_optimizer(optimizer_driver, _acheron_opt(
            "basic", atk=white, extra_attacker={"dmg_boost": 0.16},
            equipment=_lc("21061", "Nihility", {"vulnerability": True})))

        assert first == pytest.approx(1.0 * white * Z * 1.16, rel=REL_TOL), (
            "我方首击（无易伤）vs 手算")
        assert theirs["hits"][0]["damage"] / first == pytest.approx(1.10, rel=REL_TOL)
        assert theirs["hits"][0]["breakdown"]["vulnMulti"] == pytest.approx(
            1.10, rel=REL_TOL)

        _cast(eng, "1308", "130801")
        second = _hit_amounts(log, source="1308")[1]
        hand = 1.0 * white * Z * 1.16 * 1.10
        assert second == pytest.approx(hand, rel=REL_TOL), "我方第 2 击（易伤自吃）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21041ItsShowtime:
    """好戏开演 S1（黄泉）：减益叠层增伤 6%×3 + EHR≥80% 攻击 20%."""

    def test_trick_stacks_and_ehr_atk(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1308", lc="21041"), "thunder"))
        _clean_knots(eng)
        _inject(eng, "1308", "XC_EHR", {"effect_hit": 0.9})   # EHR 闸两侧同挂（列注）
        _inject_debuffs(eng, "e1", 3, source="1308", via_engine=True)
        assert "LC_21041_TRICK" in eng.state.actors["1308"].modifiers
        _cast(eng, "1308", "130801")
        ours = _hit_amounts(log, source="1308")
        white = AC_ATK + LC21041_ATK
        theirs = run_optimizer(optimizer_driver, _acheron_opt(
            "basic", atk=white, extra_attacker={"effect_hit": 0.9},
            equipment=_lc("21041", "Nihility", {"trickStacks": 3})))

        hand = 1.0 * white * 1.2 * Z * 1.18
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方 3 层戏法+20% 攻击 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21029WeWillMeetAgain:
    """后会有期 S1（黄泉）：普攻/战技附加 0.48×ATK."""

    def test_additional_on_basic(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1308", lc="21029"), "thunder"))
        _clean_knots(eng)
        _cast(eng, "1308", "130801")
        ours = _hit_amounts(log, source="1308")
        white = AC_ATK + LC21029_ATK
        theirs = run_optimizer(optimizer_driver, _acheron_opt(
            "basic", atk=white,
            equipment=_lc("21029", "Nihility", {"extraDmgProc": True})))

        hand = [1.0 * white * Z, 0.48 * white * Z]
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方普攻+附加段 vs 手算"
        assert [h["damage"] for h in theirs["hits"]] == pytest.approx(hand, rel=REL_TOL)
        assert ours == pytest.approx(
            [h["damage"] for h in theirs["hits"]], rel=REL_TOL), "双方逐段互对"


class TestLC23029ThoseManySprings:
    """那无数个春天 S1（黄泉）：常驻 EHR 60%（属性段）+ 首段挂【卸甲】易伤 10%."""

    def test_unarmored_window(self, optimizer_driver):
        """首击钉 S4（同 S3 族——60% 固定概率 expected ≥0.5 恒生效）；第 2 击比等."""
        eng, log = _make_logged(_compiled(_member_build("1308", lc="23029"), "thunder"))
        _clean_knots(eng)
        _cast(eng, "1308", "130801")
        first = _hit_amounts(log, source="1308")[0]
        white = AC_ATK + LC23029_ATK
        theirs = run_optimizer(optimizer_driver, _acheron_opt(
            "basic", atk=white,
            equipment=_lc("23029", "Nihility",
                          {"unarmoredVulnerability": True,
                           "corneredVulnerability": False})))

        assert first == pytest.approx(1.0 * white * Z, rel=REL_TOL), (
            "我方首击（无卸甲）vs 手算")
        assert theirs["hits"][0]["damage"] / first == pytest.approx(1.10, rel=REL_TOL)

        _cast(eng, "1308", "130801")
        second = _hit_amounts(log, source="1308")[1]
        hand = 1.0 * white * Z * 1.10
        assert second == pytest.approx(hand, rel=REL_TOL), "我方第 2 击（卸甲自吃）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


# ===========================================================================
# 光锥对拍——巡猎载体（真理医生 1305；面板 = 白值×1.28 行迹）
# ===========================================================================

class TestLC20000Arrows:
    """锋镝 S1（真理医生）：常驻暴击率 12%（3 回合——无回合流逝恒在）."""

    def test_crit_buff(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1305", lc="20000"), "imaginary"))
        _cast(eng, "1305", "130501")
        ours = _hit_amounts(log, source="1305")
        theirs = run_optimizer(optimizer_driver, _ratio_opt(
            "basic", lc_atk=LC20000_ATK,
            equipment=_lc("20000", "Hunt", {"critBuff": True})))

        hand = 1.0 * _rt_panel(LC20000_ATK) * 0.5 * 0.9 * (1 + 0.29 * 0.5)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CR 12% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1305")["crit_rate"] == pytest.approx(0.29, rel=REL_TOL)


class TestLC21031ReturnToDarkness:
    """重返幽冥 S1（真理医生）：常驻暴击率 12%（对方控制器全空=未建模，我方 vs
    手算单钉；暴击驱散 1 增益无伤害读出随挂不测）."""

    def test_crit_ours_vs_hand(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1305", lc="21031"), "imaginary"))
        _cast(eng, "1305", "130501")
        ours = _hit_amounts(log, source="1305")
        theirs = run_optimizer(optimizer_driver, _ratio_opt(
            "basic", lc_atk=LC21031_ATK,
            equipment=_lc("21031", "Hunt", {})))

        hand = 1.0 * _rt_panel(LC21031_ATK) * 0.5 * 0.9 * (1 + 0.29 * 0.5)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 CR 12% vs 手算"
        assert _eff(eng, "1305")["crit_rate"] == pytest.approx(0.29, rel=REL_TOL)
        base = 1.0 * _rt_panel(LC21031_ATK) * ZR
        assert theirs["hits"][0]["damage"] == pytest.approx(base, rel=REL_TOL), (
            "对方控制器全空——基线（无暴击段）非病（21033 先例）")
        assert ours[0] / theirs["hits"][0]["damage"] == pytest.approx(
            (1 + 0.29 * 0.5) / (1 + 0.17 * 0.5), rel=REL_TOL)


class TestLC21024RiverFlowsInSpring:
    """春水初生 S1（真理医生）：常驻速度 8%+增伤 12%；耗血摘除/回合结束恢复."""

    def test_dmg_buff(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1305", lc="21024"), "imaginary"))
        _cast(eng, "1305", "130501")
        ours = _hit_amounts(log, source="1305")
        theirs = run_optimizer(optimizer_driver, _ratio_opt(
            "basic", lc_atk=LC21024_ATK,
            equipment=_lc("21024", "Hunt", {"spdDmgBuff": True})))

        hand = 1.0 * _rt_panel(LC21024_ATK) * ZR * 1.12
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 12% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_drain_break_window(self, optimizer_driver):
        """S5 结构差：耗血摘除（对方开关恒开=无断档概念）→ 耗血后普攻 1.12；
        回合结束恢复后回等."""
        eng, log = _make_logged(_compiled(_member_build("1305", lc="21024"), "imaginary"))
        _emit(eng, "on_hp_decrease", {"target": "1305", "reason": "drain"})
        assert "LC_21024_SPRING_WATER" not in eng.state.actors["1305"].modifiers
        _cast(eng, "1305", "130501")
        ours = _hit_amounts(log, source="1305")[0]
        theirs = run_optimizer(optimizer_driver, _ratio_opt(
            "basic", lc_atk=LC21024_ATK,
            equipment=_lc("21024", "Hunt", {"spdDmgBuff": True})))

        assert ours == pytest.approx(1.0 * _rt_panel(LC21024_ATK) * ZR, rel=REL_TOL), (
            "我方断档期普攻（无增伤）vs 手算")
        assert theirs["hits"][0]["damage"] / ours == pytest.approx(1.12, rel=REL_TOL)

        _emit(eng, "on_turn_end", {"actor": "1305"})   # 恢复重挂
        _cast(eng, "1305", "130501")
        restored = _hit_amounts(log, source="1305")[1]
        assert restored == pytest.approx(
            1.0 * _rt_panel(LC21024_ATK) * ZR * 1.12, rel=REL_TOL), "恢复后回等"


class TestLC21062SeeYouAtTheEnd:
    """于那终点再见 S1（真理医生）：常驻 CD 24%（属性段）+ 战技/追击增伤 24%."""

    def test_skill_fua_dmg(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1305", lc="21062"), "imaginary"))
        _cast(eng, "1305", "130502")
        ours = _hits_of(log, source="1305", action_type="skill")
        theirs = run_optimizer(optimizer_driver, _ratio_opt(
            "skill", lc_atk=LC21062_ATK, cd=RT_CD + 0.24,
            equipment=_lc("21062", "Hunt", {"skillFuaDmgBoost": True})))

        hand = 1.5 * _rt_panel(LC21062_ATK) * 0.5 * 0.9 * (1 + RT_CR * 0.74) * 1.24
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方战技（+24%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC23056FinaleOfALie:
    """一场谎言的终幕 S1（真理医生）：常驻 CR 18%（属性段）+【影噬】攻击 40%+
    全体易伤 20%（常驻无窗口；追击计数重挂段 3 回合内不可达列注）."""

    def test_umbra_devourer(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1305", lc="23056"), "imaginary"))
        _cast(eng, "1305", "130501")
        ours = _hit_amounts(log, source="1305")
        white = RT_ATK + LC23056_ATK
        theirs = run_optimizer(optimizer_driver, _ratio_opt(
            "basic", lc_atk=LC23056_ATK, cr=RT_CR + 0.18,
            equipment=_lc("23056", "Hunt", {"umbraDevourerBuff": True})))

        hand = (1.0 * white * (1.28 + 0.40) * 0.5 * 0.9
                * (1 + (RT_CR + 0.18) * RT_CD) * 1.2)
        assert ours == pytest.approx([hand], rel=REL_TOL), (
            "我方影噬+易伤普攻 vs 手算")
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert theirs["hits"][0]["breakdown"]["vulnMulti"] == pytest.approx(
            1.2, rel=REL_TOL)


# ===========================================================================
# 光锥对拍——毁灭载体（白厄 1408；行迹 atk_pct 0.5 白值换算两侧同）
# ===========================================================================

class TestLC20002CollapsingSky:
    """天倾 S1（白厄）：常驻普攻/战技增伤 20%."""

    def test_basic_skill_dmg(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1408", lc="20002"), "physical"))
        _cast(eng, "1408", "140801")
        ours = _hit_amounts(log, source="1408")
        theirs = run_optimizer(optimizer_driver, _pha_opt(
            "basic", lc_atk=LC20002_ATK,
            equipment=_lc("20002", "Destruction", {"basicSkillDmgBuff": True})))

        hand = 1.0 * (PH_ATK + LC20002_ATK) * 1.5 * Z_PH * 1.2
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 20% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21005MolesWelcomeYou:
    """鼹鼠党欢迎你 S1（白厄）：普攻/战技/终结技各叠攻击 12%（分别计层）."""

    def test_atk_stacks(self, optimizer_driver):
        """第 1 发当次不吃（0 层双方比等）；第 2 发 @1 / 技能后第 3 发 @2 比等."""
        eng, log = _make_logged(_compiled(_member_build("1408", lc="21005"), "physical"))
        white = PH_ATK + LC21005_ATK
        z = 0.5 * 0.9 * (1 + PH_CR * PH_CD)
        _cast(eng, "1408", "140801")           # 第 1 发：当次无层（对方滑条 0）
        _cast(eng, "1408", "140801")           # 第 2 发：@1
        _cast(eng, "1408", "140802")           # 战技（挂层用，伤害不比对）
        _cast(eng, "1408", "140801")           # 第 3 发：@2
        basics = _hits_of(log, source="1408", action_type="basic")
        assert len(basics) == 3

        for n, got in ((0, basics[0]), (1, basics[1]), (2, basics[2])):
            theirs = run_optimizer(optimizer_driver, _pha_opt(
                "basic", lc_atk=LC21005_ATK,
                equipment=_lc("21005", "Destruction", {"atkBuffStacks": n})))
            hand = 1.0 * white * (1.5 + 0.12 * n) * z
            assert got == pytest.approx(hand, rel=REL_TOL), f"我方普攻 @{n} 层 vs 手算"
            assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
            assert got == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), (
                f"双方互对 @{n} 层")


class TestLC21038FlamesAfar:
    """在火的远处 S1（白厄）：单次耗血超 25% 上限 → 增伤 25% 2 回合+治疗 15%+
    3 回合冷却锁."""

    def test_threshold_dmg_buff(self, optimizer_driver):
        """事件前钉 S6（对方 BOOST 恒开=无阈值/冷却概念）→ 1.25；事件后比等+
        治疗锚（治疗=上限×15%，我方状态锚单钉——对方未建模）."""
        eng, log = _make_logged(_compiled(_member_build("1408", lc="21038"), "physical"))
        mh = _eff(eng, "1408")["hp"]
        eng.state.actors["1408"].current_hp = 1000.0
        _cast(eng, "1408", "140801")
        first = _hit_amounts(log, source="1408")[0]
        white = PH_ATK + LC21038_ATK
        z = 0.5 * 0.9 * (1 + PH_CR * PH_CD)
        theirs = run_optimizer(optimizer_driver, _pha_opt(
            "basic", lc_atk=LC21038_ATK,
            equipment=_lc("21038", "Destruction", {"dmgBuff": True})))

        assert first == pytest.approx(1.0 * white * 1.5 * z, rel=REL_TOL), (
            "我方阈值前普攻（无增伤）vs 手算")
        assert theirs["hits"][0]["damage"] / first == pytest.approx(1.25, rel=REL_TOL)

        _emit(eng, "on_hp_decrease",
              {"target": "1408", "reason": "drain", "amount": 0.3 * mh})
        assert "LC_21038_DMG_BOOST" in eng.state.actors["1408"].modifiers
        assert eng.state.actors["1408"].current_hp == pytest.approx(
            1000.0 + 0.15 * mh, rel=REL_TOL), "治疗锚：上限×15%"
        _cast(eng, "1408", "140801")
        second = _hit_amounts(log, source="1408")[1]
        hand = 1.0 * white * 1.5 * z * 1.25
        assert second == pytest.approx(hand, rel=REL_TOL), "我方事件后普攻（+25%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21042IndeliblePromise:
    """铭记于心的约定 S1（白厄）：常驻 BE 40%（属性段面板锚）+ 终结技后暴击 15%."""

    def test_ult_crit_buff(self, optimizer_driver):
        """合成大招事件（140803 变身链重不实打——wave-1 合成先例）→ 暴击比等；
        事件前钉 S7（对方 CR 恒开）→ (1+0.32×0.873)/(1+0.17×0.873) ≈ 1.114032."""
        eng, log = _make_logged(_compiled(_member_build("1408", lc="21042"), "physical"))
        _cast(eng, "1408", "140801")
        first = _hit_amounts(log, source="1408")[0]
        white = PH_ATK + LC21042_ATK
        z = 0.5 * 0.9
        theirs = run_optimizer(optimizer_driver, _pha_opt(
            "basic", lc_atk=LC21042_ATK, extra_attacker={"be": 0.28},
            equipment=_lc("21042", "Destruction", {"crBuff": True})))

        assert first == pytest.approx(
            1.0 * white * 1.5 * z * (1 + PH_CR * PH_CD), rel=REL_TOL), (
            "我方事件前普攻（无暴击段）vs 手算")
        assert theirs["hits"][0]["damage"] / first == pytest.approx(
            (1 + (PH_CR + 0.15) * PH_CD) / (1 + PH_CR * PH_CD), rel=REL_TOL)

        _emit(eng, "on_ultimate", {"source": "1408", "action": "140803"})
        assert "LC_21042_CRIT_RATE_MOD" in eng.state.actors["1408"].modifiers
        _cast(eng, "1408", "140801")
        second = _hit_amounts(log, source="1408")[1]
        hand = 1.0 * white * 1.5 * z * (1 + (PH_CR + 0.15) * PH_CD)
        assert second == pytest.approx(hand, rel=REL_TOL), "我方事件后普攻（+15% 暴击）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC22003NinjaRecord:
    """忍事录•音律狩猎 S1（白厄）：常驻 HP 12%（属性段面板锚）+ 耗血/回血后暴伤
    18%（每回合触发锁）."""

    def test_hp_change_cd_buff(self, optimizer_driver):
        """事件前钉 S8（对方 CD 恒开）→ (1+0.17×1.053)/(1+0.17×0.873) ≈ 1.026644；
        事件后比等."""
        eng, log = _make_logged(_compiled(_member_build("1408", lc="22003"), "physical"))
        _cast(eng, "1408", "140801")
        first = _hit_amounts(log, source="1408")[0]
        white = PH_ATK + LC22003_ATK
        z = 0.5 * 0.9
        theirs = run_optimizer(optimizer_driver, _pha_opt(
            "basic", lc_atk=LC22003_ATK, extra_attacker={"hp": PH_HP * 1.12},
            equipment=_lc("22003", "Destruction", {"cdBuff": True})))

        assert first == pytest.approx(
            1.0 * white * 1.5 * z * (1 + PH_CR * PH_CD), rel=REL_TOL), (
            "我方事件前普攻（无暴伤段）vs 手算")
        assert theirs["hits"][0]["damage"] / first == pytest.approx(
            (1 + PH_CR * (PH_CD + 0.18)) / (1 + PH_CR * PH_CD), rel=REL_TOL)

        _emit(eng, "on_hp_decrease", {"target": "1408", "reason": "drain"})
        assert "LC_22003_CRIT_DMG" in eng.state.actors["1408"].modifiers
        _cast(eng, "1408", "140801")
        second = _hit_amounts(log, source="1408")[1]
        hand = 1.0 * white * 1.5 * z * (1 + PH_CR * (PH_CD + 0.18))
        assert second == pytest.approx(hand, rel=REL_TOL), "我方事件后普攻（+18% 暴伤）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21026WoofWalkTime:
    """汪！散步时间！S1（白厄）：常驻攻击 10%（属性段）+ 对灼烧/裂伤敌增伤 16%
    （未实现——命中域无目标 DoT 状态通道）."""

    def test_permanent_atk(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1408", lc="21026"), "physical"))
        _cast(eng, "1408", "140801")
        ours = _hit_amounts(log, source="1408")
        white = PH_ATK + LC21026_ATK
        theirs = run_optimizer(optimizer_driver, _pha_opt(
            "basic", lc_atk=LC21026_ATK, extra_attacker={"atk": white * 1.1},
            equipment=_lc("21026", "Destruction", {"enemyBurnedBleeding": False})))

        hand = 1.0 * white * 1.6 * Z_PH
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻攻击 10% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_burn_bleed_divergence(self, optimizer_driver):
        """S9 已收官（2026-09-23）：灼烧/裂伤增伤 16%——dot_count 宿主函数（dot 件
        严口径）+ scoped all_dmg 落地（LC_21026_DOT_DMG）。灼烧假人（dot 件注入）
        双方增伤池同 1.16，三方全等."""
        eng, log = _make_logged(_compiled(_member_build("1408", lc="21026"), "physical"))
        eng.state.actors["e1"].modifiers["XC_BURN"] = Modifier(
            modifier_id="XC_BURN", name="对拍灼烧", modifier_type="dot",
            duration=0, dispellable=False, dot_element="fire", dot_ratio=0.0)
        _cast(eng, "1408", "140801")
        ours = _hit_amounts(log, source="1408")[0]
        white = PH_ATK + LC21026_ATK
        theirs = run_optimizer(optimizer_driver, _pha_opt(
            "basic", lc_atk=LC21026_ATK, extra_attacker={"atk": white * 1.1},
            equipment=_lc("21026", "Destruction", {"enemyBurnedBleeding": True})))

        hand = 1.0 * white * 1.6 * Z_PH * 1.16
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方灼烧场（1.16 池）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"


# ===========================================================================
# 光锥对拍——同谐载体（刻律德菈 1412；面板 = 白值×1.18 行迹；
# CR 1.05 封顶 1.0 → 期望恒 1.5；双人队队友=星期日 1313 同谐占位）
# ===========================================================================


class TestLC20005Chorus:
    """齐颂 S1（刻律德菈）：常驻全队攻击 8%（含自身）."""

    def test_team_atk(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1412", lc="20005"), "wind"))
        _cast(eng, "1412", "141201")
        ours = _hit_amounts(log, source="1412")
        white = CY_ATK_W + LC20005_ATK
        theirs = run_optimizer(optimizer_driver, _cy_opt(
            "basic", lc_atk=LC20005_ATK,
            equipment=_lc("20005", "Harmony", {"inBattleAtkBuff": True})))

        hand = 1.0 * white * 1.26 * (1 + CY_WIND) * Z_CY
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方全队攻击 8% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert theirs["stats"]["atk"] == pytest.approx(white * 1.26, rel=REL_TOL)


class TestLC21036DreamvilleAdventure:
    """美梦小镇大冒险 S1（刻律德菈）：行动后全队对应类型增伤 12%（童心唯一）."""

    def test_basic_dmg_window(self, optimizer_driver):
        """当次普攻钉 S10（我方结算后挂=当次不吃；对方恒开）→ 1.12；第 2 发比等."""
        eng, log = _make_logged(_compiled(_member_build("1412", lc="21036"), "wind"))
        white = CY_ATK_W + LC21036_ATK
        theirs = run_optimizer(optimizer_driver, _cy_opt(
            "basic", lc_atk=LC21036_ATK,
            equipment=_lc("21036", "Harmony", {"basicDmgBuff": True,
                                               "skillDmgBuff": False,
                                               "ultDmgBuff": False})))
        _cast(eng, "1412", "141201")
        first = _hit_amounts(log, source="1412")[0]
        assert first == pytest.approx(1.0 * white * 1.18 * (1 + CY_WIND) * Z_CY,
                                      rel=REL_TOL), "我方当次普攻（无童心）vs 手算"
        # S10：对方 12% 与我方行迹风伤同池加算 → 1.344/1.224（空池才是 1.12）
        assert theirs["hits"][0]["damage"] / first == pytest.approx(
            (1 + CY_WIND + 0.12) / (1 + CY_WIND), rel=REL_TOL)

        _cast(eng, "1412", "141201")
        second = _hit_amounts(log, source="1412")[1]
        hand = 1.0 * white * 1.18 * (1 + CY_WIND + 0.12) * Z_CY
        assert second == pytest.approx(hand, rel=REL_TOL), "我方第 2 发（童心·普攻）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC22002ForTomorrowsJourney:
    """为了明日的旅途 S1（刻律德菈）：常驻攻击 16%（属性段）+ 终结技后增伤 18%."""

    def test_ult_dmg_window(self, optimizer_driver):
        """当次大招钉 S11（同 S7 族）→ 1.18；大招后普攻比等."""
        eng, log = _make_logged(_compiled(_member_build("1412", lc="22002"), "wind"))
        white = CY_ATK_W + LC22002_ATK
        theirs = run_optimizer(optimizer_driver, _cy_opt(
            "ult", lc_atk=LC22002_ATK, extra_attacker={"atk": white * 1.34},
            equipment=_lc("22002", "Harmony", {"ultDmgBuff": True})))
        _ult_at(eng, "1412", "141203", 130.0, "1412")
        ours = _hit_amounts(log, source="1412")
        assert ours[0] == pytest.approx(
            2.4 * white * 1.34 * (1 + CY_WIND) * Z_CY, rel=REL_TOL), (
            "我方当次大招（无增伤段）vs 手算")
        # S11：对方 18% 与我方行迹风伤同池加算 → 1.404/1.224（空池才是 1.18）
        assert theirs["hits"][0]["damage"] / ours[0] == pytest.approx(
            (1 + CY_WIND + 0.18) / (1 + CY_WIND), rel=REL_TOL)

        _cast(eng, "1412", "141201")
        basic = _hit_amounts(log, source="1412")[1]
        hand = 1.0 * white * 1.34 * (1 + CY_WIND + 0.18) * Z_CY
        assert basic == pytest.approx(hand, rel=REL_TOL), "我方大招后普攻（+18%）vs 手算"
        theirs_basic = run_optimizer(optimizer_driver, _cy_opt(
            "basic", lc_atk=LC22002_ATK, extra_attacker={"atk": white * 1.34},
            equipment=_lc("22002", "Harmony", {"ultDmgBuff": True})))
        assert theirs_basic["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert basic == pytest.approx(theirs_basic["hits"][0]["damage"], rel=REL_TOL)


class TestLC21056InPursuitOfTheWind:
    """追逐风的时候 S1（刻律德菈）：常驻全队击破增伤 16%（击破池）."""

    def test_break_dmg_boost(self, optimizer_driver):
        """击破段 vs 手算 ×1.16（dmg_break_dmg_boost 击破池——双方常驻件）；
        直伤段比等列注（对方 FullTeam BREAK 标签 BOOST 对直伤不可见）."""
        eng, log = _make_logged(_compiled(
            _member_build("1412", lc="21056"), "wind",
            enemies=_fragile_toughness("wind")))
        _cast(eng, "1412", "141201")
        breaks = _break_amounts(log, "1412")
        hits = _hit_amounts(log, source="1412")
        white = CY_ATK_W + LC21056_ATK
        theirs = run_optimizer(optimizer_driver, _cy_opt(
            "basic", lc_atk=LC21056_ATK,
            equipment=_lc("21056", "Harmony", {"breakDmgBoost": True})))

        assert breaks[0] == pytest.approx(BREAK_BASE_10_WIND * 1.16, rel=REL_TOL), (
            "我方击破段（×1.16 池）vs 手算")
        hand = 1.0 * white * 1.18 * (1 + CY_WIND) * Z_CY
        assert hits[0] == pytest.approx(hand, rel=REL_TOL), "我方直伤段 vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), (
            "对方 BREAK 标签 BOOST 对直伤不可见（双方互对）")


class TestLC22005ForeverVictual:
    """永远的迷境饭 S1（刻律德菈）：常驻攻击 16%（属性段）+ 战技叠层攻击 8%×3."""

    def test_atk_stacks(self, optimizer_driver):
        """战技对友（星期日）叠层——第 1 次后普攻 @1 / 第 2 次后普攻 @2 比等."""
        eng, log = _make_logged(_compiled(
            _team_build2("1412", "22005", "1313"), "wind"))
        white = CY_ATK_W + LC22005_ATK
        _cast(eng, "1412", "141202", target="1313")   # 战技①（对友）
        _cast(eng, "1412", "141201")
        _cast(eng, "1412", "141202", target="1313")   # 战技②
        _cast(eng, "1412", "141201")
        basics = _hits_of(log, source="1412", action_type="basic")
        assert len(basics) == 2

        for n, got in ((1, basics[0]), (2, basics[1])):
            theirs = run_optimizer(optimizer_driver, _cy_opt(
                "basic", lc_atk=LC22005_ATK, extra_attacker={"atk": white * 1.34},
                equipment=_lc("22005", "Harmony", {"atkStacks": n})))
            hand = 1.0 * white * (1.34 + 0.08 * n) * (1 + CY_WIND) * Z_CY
            assert got == pytest.approx(hand, rel=REL_TOL), f"我方普攻 @{n} 层 vs 手算"
            assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
            assert got == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), (
                f"双方互对 @{n} 层")


class TestLC21011PlanetaryRendezvous:
    """与行星相会 S1（刻律德菈）：同元素友方增伤 12%（单人队自吃）."""

    def test_same_element_dmg(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1412", lc="21011"), "wind"))
        _cast(eng, "1412", "141201")
        ours = _hit_amounts(log, source="1412")
        white = CY_ATK_W + LC21011_ATK
        theirs = run_optimizer(optimizer_driver, _cy_opt(
            "basic", lc_atk=LC21011_ATK,
            equipment=_lc("21011", "Harmony", {"alliesSameElement": True})))

        hand = 1.0 * white * 1.18 * (1 + CY_WIND + 0.12) * Z_CY
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方同元素增伤 12% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21046PoisedToBloom:
    """芳华待灼 S1（刻律德菈）：常驻攻击 16%（属性段）+ 同命途≥2 时全队暴伤 16%."""

    def test_cd_buff(self, optimizer_driver):
        """双人同谐队（星期日占位）——count_team 同命途≥2 两侧同闸开."""
        eng, log = _make_logged(_compiled(
            _team_build2("1412", "21046", "1313"), "wind"))
        _cast(eng, "1412", "141201")
        ours = _hit_amounts(log, source="1412")
        white = CY_ATK_W + LC21046_ATK
        theirs = run_optimizer(optimizer_driver, _cy_opt(
            "basic", lc_atk=LC21046_ATK, extra_attacker={"atk": white * 1.34},
            teammates=[{"path": "Harmony"}],
            equipment=_lc("21046", "Harmony", {"cdBuff": True})))

        hand = 1.0 * white * 1.34 * (1 + CY_WIND) * 0.5 * 0.9 * (1 + 1.0 * 0.66)
        assert ours == pytest.approx([hand], rel=REL_TOL), (
            "我方全队暴伤 16%（CR 封顶后期望 1.66）vs 手算")
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1412")["crit_dmg"] == pytest.approx(0.66, rel=REL_TOL)


# ===========================================================================
# 光锥对拍——记忆载体（遐蝶 1407；普攻 0.5×HP；死龙链 140703 新蕊钉满实打——
# 遗世冥域 res_pen 0.2 + 怒啸 0.1 两侧同挂）
# ===========================================================================


class TestLC20022Reminiscence:
    """溯忆 S1（遐蝶）：忆灵回合开始叠层增伤 8%/层（至多 4；忆灵退场摘除）."""

    def test_dmg_stacks(self, optimizer_driver):
        """合成 on_turn_start（忆灵独立行动链重不驱动）→ 普攻 @1/@4 层比等."""
        eng, log = _make_logged(_compiled(_member_build("1407", lc="20022"), "quantum"))
        _summon_nw(eng)
        hp_panel = CA_HP + LC20022_HP          # LC 生命白值并入（0.5×HP 基数消费）

        def hand(n):
            return (0.5 * hp_panel * 0.5 * 0.9 * Z_CA_CRIT
                    * (1 + CA_Q + 0.1 + 0.08 * n) * 1.2)

        for n in (1, 4):
            while True:
                mods = eng.state.actors["1407"].modifiers
                if "LC_20022_REMEMBRANCE" in mods and mods["LC_20022_REMEMBRANCE"].stacks >= n:
                    break
                _emit(eng, "on_turn_start", {"actor": "1407_netherwing"})
            log.clear()
            _cast(eng, "1407", "140701")
            ours = _hit_amounts(log, source="1407")
            theirs = run_optimizer(optimizer_driver, _ca_opt(
                "basic", lc_hp=LC20022_HP,
                equipment=_lc("20022", "Remembrance", {"dmgStacks": n})))
            assert ours == pytest.approx([hand(n)], rel=REL_TOL), (
                f"我方普攻 @{n} 层 vs 手算")
            assert theirs["hits"][0]["damage"] == pytest.approx(hand(n), rel=REL_TOL)
            assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), (
                f"双方互对 @{n} 层")


class TestLC21051GeniusesGreetings:
    """天才们的问候 S1（遐蝶）：常驻攻击 16%（属性段）+ 终结技后普攻增伤 20%."""

    def test_ult_basic_dmg(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1407", lc="21051"), "quantum"))
        _summon_nw(eng)                        # 大招同事件挂【普攻增伤 20% 3回合】
        assert "LC_21051_BASIC_DMG" in eng.state.actors["1407"].modifiers
        _cast(eng, "1407", "140701")
        ours = _hit_amounts(log, source="1407")
        theirs = run_optimizer(optimizer_driver, _ca_opt(
            "basic", lc_hp=LC21051_HP,
            extra_attacker={"atk": (CA_ATK + LC21051_ATK) * 1.16},
            equipment=_lc("21051", "Remembrance", {"basicDmgBoost": True})))

        hand = (0.5 * (CA_HP + LC21051_HP) * 0.5 * 0.9 * Z_CA_CRIT
                * (1 + CA_Q + 0.1 + 0.2) * 1.2)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方大招后普攻（+20%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


class TestLC21052SweatNowCryLess:
    """多流汗，少流泪 S1（遐蝶）：常驻 CR 12%（属性段）+ 忆灵在场增伤 24%."""

    def test_summon_dmg_buff(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1407", lc="21052"), "quantum"))
        _summon_nw(eng)
        assert "LC_21052_SELF_DMG" in eng.state.actors["1407"].modifiers
        _cast(eng, "1407", "140701")
        ours = _hit_amounts(log, source="1407")
        theirs = run_optimizer(optimizer_driver, _ca_opt(
            "basic", lc_hp=LC21052_HP, extra_attacker={"cr": CA_CR + 0.12},
            equipment=_lc("21052", "Remembrance", {"dmgBoost": True})))

        hand = (0.5 * (CA_HP + LC21052_HP) * 0.5 * 0.9 * (1 + (CA_CR + 0.12) * CA_CD)
                * (1 + CA_Q + 0.1 + 0.24) * 1.2)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方召死龙后普攻（+24%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert theirs["stats"]["cr"] == pytest.approx(CA_CR + 0.12, rel=REL_TOL)


# ===========================================================================
# 光锥对拍——丰饶载体（罗刹 1203；面板 = 白值×1.28 行迹；普攻 1.0 虚数 lv6）
# ===========================================================================

class TestLC21055UntoTomorrowsMorrow:
    """直到明天的明天 S1（罗刹）：治疗量段（无伤害读出随挂不测）+ 自身 HP≥50%
    时全队增伤 12%."""

    def test_hp50_dmg_buff(self, optimizer_driver):
        """满血双方开（对方 FullTeam BOOST 开关=状态钉——比等）；半血双方同灭."""
        eng, log = _make_logged(_compiled(_member_build("1203", lc="21055"), "imaginary"))
        _cast(eng, "1203", "120301")
        ours = _hit_amounts(log, source="1203")
        white = LC_ATK_W + LC21055_ATK
        theirs = run_optimizer(optimizer_driver, _lc55_opt(
            "basic", lc_atk=LC21055_ATK,
            equipment=_lc("21055", "Abundance", {"hp50DmgBoost": True})))

        hand = 1.0 * white * 1.28 * 0.5 * 0.9 * LC_CZ * 1.12
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方满血普攻（+12%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)

    def test_hp50_gate_off(self, optimizer_driver):
        """半血：我方 enable_if 灭件；对方钉 false——两侧同灭比等."""
        eng, log = _make_logged(_compiled(_member_build("1203", lc="21055"), "imaginary"))
        eng.state.actors["1203"].current_hp = 0.4 * _eff(eng, "1203")["hp"]
        _cast(eng, "1203", "120301")
        ours = _hit_amounts(log, source="1203")
        white = LC_ATK_W + LC21055_ATK
        theirs = run_optimizer(optimizer_driver, _lc55_opt(
            "basic", lc_atk=LC21055_ATK,
            equipment=_lc("21055", "Abundance", {"hp50DmgBoost": False})))

        hand = 1.0 * white * 1.28 * 0.5 * 0.9 * LC_CZ
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方半血普攻（灭件）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)


# ===========================================================================
# 光锥对拍——存护载体（杰帕德 1104；Grit 防转攻 0.35×DEF 经 on_turn_start 活读）
# ===========================================================================

LC21039_DEF = 463.04999999999995
LC21043_DEF = 463.04999999999995
LC23011_DEF = 529.2


class TestLC21039DestinysThreads:
    """织造命运之线 S1（杰帕德）：常驻效果抵抗（无伤害读出）+ 防御转增伤
    min(DEF/100×0.8%, 32%)（我方连续 vs 对方 floor 阶梯）."""

    def test_def_scaling_dmg_round(self, optimizer_driver):
        """DEF 1200 整百档双方同值 9.6% 比等（注入 def flat 压到整百——对方 floor
        阶梯与我方连续式在整百点交汇）."""
        eng, log = _make_logged(_compiled(_member_build("1104", lc="21039"), "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})   # Grit 挂载
        white_def = GP_DEF_W + LC21039_DEF
        def_panel = white_def * 1.125
        _inject(eng, "1104", "XC_DEF_FLAT", {"def_": 1200.0 - def_panel})  # 压 1200 整百
        white_atk = GP_ATK_W + LC21039_ATK
        atk = white_atk + 0.35 * 1200.0
        theirs = run_optimizer(optimizer_driver, _gp_opt(
            "basic", extra_base={"atk": white_atk, "def": white_def},
            extra_attacker={"atk": white_atk, "def": 1200.0},
            equipment=_lc("21039", "Preservation", {})))
        _cast(eng, "1104", "110401")
        ours = _hit_amounts(log, source="1104")

        hand = 1.0 * atk * 0.5 * 0.9 * GP_CZ * (1 + GP_ICE + 0.096)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方 DEF 1200 档（9.6%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert theirs["stats"]["atk"] == pytest.approx(atk, rel=REL_TOL), (
            "对方 dynamic conversion（Grit）面板回显")

    def test_def_scaling_floor_divergence(self, optimizer_driver):
        """S12 结构差：自然 DEF 1257.677 档——对方 floor(12.577)=12 → 9.6% 阶梯
        vs 我方连续 10.061%：对方/我方 = 1.32/1.32461416 ≈ 0.996517."""
        eng, log = _make_logged(_compiled(_member_build("1104", lc="21039"), "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})
        white_atk = GP_ATK_W + LC21039_ATK
        white_def = GP_DEF_W + LC21039_DEF
        def_panel = white_def * 1.125
        theirs = run_optimizer(optimizer_driver, _gp_opt(
            "basic", extra_base={"atk": white_atk, "def": white_def},
            extra_attacker={"atk": white_atk, "def": def_panel},
            equipment=_lc("21039", "Preservation", {})))
        _cast(eng, "1104", "110401")
        ours = _hit_amounts(log, source="1104")[0]

        ours_hand = (1.0 * (white_atk + 0.35 * def_panel) * 0.5 * 0.9 * GP_CZ
                     * (1 + GP_ICE + def_panel / 100 * 0.008))
        assert ours == pytest.approx(ours_hand, rel=REL_TOL), (
            "我方连续式（10.061%）vs 手算")
        assert theirs["hits"][0]["damage"] / ours == pytest.approx(
            (1 + GP_ICE + 0.096) / (1 + GP_ICE + def_panel / 100 * 0.008),
            rel=REL_TOL)


class TestLC21043ConcertForTwo:
    """两个人的演唱会 S1（杰帕德）：常驻 DEF 16%（属性段）+ 持盾角色增伤 4%/层
    （未实现——持盾角色计数无查询通道）."""

    def test_permanent_def(self, optimizer_driver):
        eng, log = _make_logged(_compiled(_member_build("1104", lc="21043"), "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})
        white_atk = GP_ATK_W + LC21043_ATK
        white_def = GP_DEF_W + LC21043_DEF
        def_panel = white_def * (1.125 + 0.16)        # DEF_P 池加算（行迹 12.5%+LC 16%）
        atk = white_atk + 0.35 * def_panel
        theirs = run_optimizer(optimizer_driver, _gp_opt(
            "basic", extra_base={"atk": white_atk, "def": white_def},
            extra_attacker={"atk": white_atk, "def": def_panel},
            equipment=_lc("21043", "Preservation", {"teammateShieldStacks": 0})))
        _cast(eng, "1104", "110401")
        ours = _hit_amounts(log, source="1104")

        hand = 1.0 * atk * 0.5 * 0.9 * GP_CZ * (1 + GP_ICE)
        assert ours == pytest.approx([hand], rel=REL_TOL), "我方常驻 DEF 16% vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert ours[0] == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
        assert _eff(eng, "1104")["def_"] == pytest.approx(def_panel, rel=REL_TOL)

    def test_shield_stacks_divergence(self, optimizer_driver):
        """S13 已收官（2026-09-23）：持盾角色增伤 4%/名——shielded_count 宿主函数
        （场上持盾角色计数）+ hit_stat_exprs per-hit 值槽落地。4 人全持盾场双方
        0.16 池（与行迹冰伤同池加算），三方全等."""
        team = [{"character_template": "1104", "level": 80,
                 "light_cone_template": "21043", "light_cone": {"superimposition": 1}}]
        for i in range(3):
            team.append({"character_template": "inline", "actor_id": f"ally{i}",
                         "name": f"队友{i}", "level": 80, "path": "preservation",
                         "base_stats": {"hp": 4000, "atk": 1000, "spd": 100, "max_energy": 100},
                         "actions": [{"action_id": f"ally{i}_basic", "name": "普攻",
                                      "action_type": "basic", "target_type": "single",
                                      "damage_type": "ice", "scaling": [{"atk": 1.0}]}]})
        eng, log = _make_logged(_compiled({"build": {"team": team, "policy": _POLICY}}, "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})   # Grit 挂载
        for aid in ("1104", "ally0", "ally1", "ally2"):
            eng.state.actors[aid].shields.append(ShieldInstance(
                shield_id=f"S_{aid}", name="对拍盾", remaining=100.0,
                source_id=aid, modifier_id=""))
        white_atk = GP_ATK_W + LC21043_ATK
        white_def = GP_DEF_W + LC21043_DEF
        def_panel = white_def * (1.125 + 0.16)        # DEF_P 池加算（行迹 12.5%+LC 16%）
        atk = white_atk + 0.35 * def_panel
        theirs = run_optimizer(optimizer_driver, _gp_opt(
            "basic", extra_base={"atk": white_atk, "def": white_def},
            extra_attacker={"atk": white_atk, "def": def_panel},
            equipment=_lc("21043", "Preservation", {"teammateShieldStacks": 4})))
        _cast(eng, "1104", "110401")
        ours = _hit_amounts(log, source="1104")[0]

        hand = 1.0 * atk * 0.5 * 0.9 * GP_CZ * (1 + GP_ICE + 0.16)
        assert ours == pytest.approx(hand, rel=REL_TOL), "我方 4 持盾场（+16% 池）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL), "对方 vs 手算"
        assert ours == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL), "双方互对"


class TestLC23011SheShutHerEyes:
    """她已闭上双眼 S1（杰帕德）：常驻 HP 24%/回能（属性段面板锚）+ 耗血后
    全队增伤 9%（2 回合）."""

    def test_hp_lost_team_dmg(self, optimizer_driver):
        """事件前钉 S14（对方 FullTeam BOOST 恒开）→ 1.09；事件后比等."""
        eng, log = _make_logged(_compiled(_member_build("1104", lc="23011"), "ice"))
        _emit(eng, "on_turn_start", {"actor": "1104"})
        _cast(eng, "1104", "110401")
        first = _hit_amounts(log, source="1104")[0]
        white_atk = GP_ATK_W + LC23011_ATK
        white_def = GP_DEF_W + LC23011_DEF
        def_panel = white_def * 1.125
        atk = white_atk + 0.35 * def_panel
        theirs = run_optimizer(optimizer_driver, _gp_opt(
            "basic", extra_base={"atk": white_atk, "def": white_def},
            extra_attacker={"atk": white_atk, "def": def_panel, "hp": GP_HP * 1.24},
            equipment=_lc("23011", "Preservation", {"hpLostDmgBuff": True})))

        assert first == pytest.approx(
            1.0 * atk * 0.5 * 0.9 * GP_CZ * (1 + GP_ICE), rel=REL_TOL), (
            "我方事件前普攻（无增伤段）vs 手算")
        # S14：对方 9% 与我方行迹冰伤同池加算 → 1.314/1.224（空池才是 1.09）
        assert theirs["hits"][0]["damage"] / first == pytest.approx(
            (1 + GP_ICE + 0.09) / (1 + GP_ICE), rel=REL_TOL)

        _emit(eng, "on_hp_decrease", {"target": "1104", "reason": "drain"})
        assert "LC_23011_TEAM_DMG" in eng.state.actors["1104"].modifiers
        _cast(eng, "1104", "110401")
        second = _hit_amounts(log, source="1104")[1]
        hand = 1.0 * atk * 0.5 * 0.9 * GP_CZ * (1 + GP_ICE + 0.09)
        assert second == pytest.approx(hand, rel=REL_TOL), "我方事件后普攻（+9%）vs 手算"
        assert theirs["hits"][0]["damage"] == pytest.approx(hand, rel=REL_TOL)
        assert second == pytest.approx(theirs["hits"][0]["damage"], rel=REL_TOL)
