"""敌人模板测试：calc_enemy_stats 公式链对轴 + 特殊怪容错 + 模板形状.

对轴方式：测试独立从 json 重算 base×HardLevel×Elite×Modify（测公式链装配，不依赖数据快照值）。
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from hsr_nous.adapters.template_generator import generate_enemy_template
from hsr_nous.pipeline.enemies.loader import calc_enemy_stats

from tests._data_env import data_skip_reason, stage_data_available

pytestmark = pytest.mark.skipif(not stage_data_available(), reason=data_skip_reason())

_ROOT = Path(__file__).parent.parent / "data" / "stages" / "hakushin"


def _independent_calc(enemy_id: str, level: int) -> dict:
    """独立重算（与实现不同路径：直接读三张表）."""
    mv = json.loads((_ROOT / "monstervalue.json").read_text(encoding="utf-8"))
    hard = json.loads((_ROOT / "HardLevelGroup.json").read_text(encoding="utf-8"))
    elite = json.loads((_ROOT / "EliteGroup.json").read_text(encoding="utf-8"))
    d = mv[enemy_id]
    child = next((c for c in d.get("child") or [] if str(c["Id"]) == enemy_id),
                 (d.get("child") or [{}])[0] if d.get("child") else {})
    g = {e["Level"]: e for e in hard if e["HardLevelGroup"] == child.get("HardLevelGroup", 1)}
    h = g[min(level, max(g))]
    e = next((x for x in elite if x["EliteGroup"] == child.get("EliteGroup", 1)), {})
    el = lambda k: float(e.get(k, 1) or 1)
    return {
        "hp": d["HPBase"] * h["HPRatio"] * el("HPRatio") * float(child.get("HPModifyRatio", 1) or 1),
        "atk": d["AttackBase"] * h["AttackRatio"] * el("AttackRatio") * float(child.get("AttackModifyRatio", 1) or 1),
        "spd": d["SpeedBase"] * h["SpeedRatio"] * el("SpeedRatio") * float(child.get("SpeedModifyRatio", 1) or 1)
        + float(child.get("SpeedModifyValue") or 0),
    }


class TestCalcEnemyStats:
    def test_formula_chain_matches_independent_calc(self):
        """公式链装配对轴：hp/atk/spd 与独立重算逐字段相等（rel_tol 1e-6——两源
        dump 浮点精度差异：tbgd HPRatio 148.01102 vs hakushin 148.011024）."""
        s = calc_enemy_stats("1002011", 80)
        ref = _independent_calc("1002011", 80)
        assert math.isclose(s["hp"], ref["hp"], rel_tol=1e-6)
        assert math.isclose(s["atk"], ref["atk"], rel_tol=1e-6)
        assert math.isclose(s["spd"], ref["spd"], rel_tol=1e-6)

    def test_effect_res_level_bonus(self):
        """效果抗性 = base + min((level-50)×0.4%, 10%)（Lv80 → +10% 上限）."""
        s = calc_enemy_stats("1002011", 80)  # base 0.2
        assert math.isclose(s["effect_res"], 0.2 + 0.10, rel_tol=1e-9)

    def test_elemental_resistance_from_structured_data(self):
        s = calc_enemy_stats("100401401", 80)
        expected = {"physical": 0.4, "ice": 0.6, "imaginary": 0.6}
        assert s["resistance"] == expected
        assert generate_enemy_template("100401401")["resistance"] == expected

    def test_level_clamped_beyond_table(self):
        """超出 HardLevelGroup 表级数 → 钳级并标记."""
        s = calc_enemy_stats("1002011", 999)
        assert s["_level_clamped"] is True

    def test_null_stance_base_tolerated(self):
        """StanceBase=null（无韧性条特殊怪）→ toughness 0 + 缺失名单."""
        s = calc_enemy_stats("2024020", 80)
        assert s["max_toughness"] == 0.0
        assert "StanceBase" in s["_missing_bases"]

    def test_empty_child_default_coefficients(self):
        """child=[]（无形态变体）→ 顶层 base + 默认系数，可正常生成."""
        s = calc_enemy_stats("4034020", 80)
        assert s is not None and s["hp"] > 0


class TestEnemyTemplate:
    def test_template_shape(self):
        tpl = generate_enemy_template("1002011", level=80)
        assert tpl["enemy_id"] == "1002011" and tpl["name"]  # 官方英文名（命名两态合法）
        assert tpl["weakness"] == ["fire", "thunder"]
        assert tpl["base_stats"]["hp"] > 0 and tpl["base_stats"]["spd"] > 0
        assert tpl["actions"] == [{
            "action_id": "100201101", "name": "Icy Wind", "action_type": "skill",
            "target_type": "aoe", "damage_type": "ice", "scaling": [{"atk": 2.0}],
            "toughness_dmg": 10, "energy_gain": 0, "energy_grant": 10.0,
        }]
        assert tpl["policy"]["sequence"] == ["100201101"]
        assert tpl["policy"]["cooldown"] == {"100201101": 1}
        assert tpl["policy"]["initial_cooldown"] == {"100201101": 1}
        assert tpl["policy"]["skill_ids"] == {"Skill04": "100201101"}
        assert tpl["policy"]["config"]["AIName"] == "Monster_Common_SequenceThree"
        assert any("DelayRatio" in note for note in tpl["notes"])

    def test_blast_main_and_adjacent_scaling(self):
        tpl = generate_enemy_template("4032010")
        assert tpl["actions"] == [{
            "action_id": "403201001", "name": "Tip of Destruction", "action_type": "skill",
            "target_type": "blast", "damage_type": "physical",
            "scaling": [{"atk": 3.5}], "scaling_blast": [{"atk": 2.4}],
            "toughness_dmg": 10, "energy_gain": 0, "energy_grant": 10.0,
        }]
        assert any("副目标削韧" in note for note in tpl["notes"])

    def test_blast_shared_scaling_and_purity_filter(self):
        tpl = generate_enemy_template("202301008")
        shared = next(a for a in tpl["actions"] if a["action_id"] == "202301002")
        assert shared["target_type"] == "blast" and shared["scaling"] == [{"atk": 3.0}]
        assert "scaling_blast" not in shared  # 主邻同倍率，引擎沿用主倍率
        wolf = generate_enemy_template("2032010")
        assert wolf["actions"][0]["action_id"] == "203201001"
        assert wolf["custom_resources"]["_bloodlust"]["current"] == 0
        spider = generate_enemy_template("1012020")
        assert "101202003" in {a["action_id"] for a in spider["actions"]}
        assert any(eff.get("effect_type") == "set_hp_to_percent" and eff.get("percent") == 0.0
                   for hook in spider["hooks"] for eff in hook["effects"])

    def test_positional_semantic_candidate_disambiguation(self):
        """同倍率的 AoE 语义不抢走 Wavering Bleat 的原始位次候选."""
        tpl = generate_enemy_template("2024014")
        action = next(a for a in tpl["actions"] if a["action_id"] == "202401405")
        assert action["name"] == "Wavering Bleat"
        assert action["target_type"] == "single"
        assert action["scaling"] == [{"atk": 3.5}]

    @pytest.mark.parametrize(("enemy_id", "punishment_id", "reverberating_id"), [
        ("1004011", "100401103", "100401106"),
        ("1004012", "100401203", "100401206"),
    ])
    def test_exact_direct_action_wins_semantic_owner(
            self, enemy_id, punishment_id, reverberating_id):
        """完整参数直译不被同倍率的关联参数技能抢走；重复阶段描述不干扰归属."""
        template = generate_enemy_template(enemy_id)
        actions = {action["action_id"]: action for action in template["actions"]}
        assert actions[punishment_id]["name"] == "Punishment of Endless Winter"
        assert actions[punishment_id]["scaling"] == [{"atk": 3.75}]
        assert actions[reverberating_id]["name"] == "Reverberating Ice"
        assert actions[reverberating_id]["scaling"] == [{"atk": 3.75}]
        assert actions[reverberating_id]["scaling_blast"] == [{"atk": 1.5}]
        assert template["policy"]["config"]["AIName"] == "Monster_W1_CocoliaP1_00_RL"
        assert not any("skill:Skill03" in note for note in template["notes"])

    def test_direct_action_description_element_and_purity(self):
        """TBGD 缺元素时可由纯直伤原文补足；附加效果句不得削成纯伤害."""
        from hsr_nous.adapters.template_generator import _enemy_direct_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        semantics = get_enemy_mechanics(get_monster_meta("4034013")["en"])["skills"]
        demise = _enemy_direct_action(
            get_enemy_skills("4034013")[0], next(s for s in semantics if s["name"] == "Demise's Storm"))
        assert demise["damage_type"] == "physical"
        assert demise["scaling"] == [{"atk": 3.0}]
        assert demise["scaling_blast"] == [{"atk": 1.0}]
        fading = next(s for s in semantics if s["name"] == "Fading Fate")
        assert "Converts" in fading["desc"]
        assert _enemy_direct_action(get_enemy_skills("4034013")[1], fading) is None

    def test_direct_action_empty_param_list_uses_description_ratio(self):
        """空 ParamList 不是反证：纯直伤使用 Fandom 明示倍率."""
        from hsr_nous.adapters.template_generator import _enemy_direct_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("4014010") if r["skill_id"] == "401401006")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("4014010")["en"])["skills"]
                        if s["name"] == "Pyre of High Graves")
        assert raw["param_list"] == []
        action = _enemy_direct_action(raw, semantic)
        assert action["scaling"] == [{"atk": 3.2}]
        assert action["target_type"] == "aoe"
        assert action["energy_grant"] == 10.0

    def test_direct_action_shared_blast_two_params(self):
        """Blast 文本单倍率可对应原始主/副同值双槽，不同值仍拒绝."""
        from hsr_nous.adapters.template_generator import _enemy_direct_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("4044010") if r["skill_id"] == "404401001")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("4044010")["en"])["skills"]
                        if s["name"] == "Celestial Displacement Theory")
        action = _enemy_direct_action(raw, semantic)
        assert action["target_type"] == "blast" and action["scaling"] == [{"atk": 2.0}]
        assert "scaling_blast" not in action
        assert _enemy_direct_action(dict(raw, param_list=[2.0, 1.0]), semantic) is None

    def test_special_direct_action_variants(self):
        from hsr_nous.adapters.template_generator import (
            _enemy_controlled_blasting_action, _enemy_sweeping_lance_action)
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        lance_semantics = get_enemy_mechanics(get_monster_meta("3024013")["en"])["skills"]
        lance = _enemy_sweeping_lance_action(
            get_enemy_skills("3024013")[12], next(s for s in lance_semantics if s["name"] == "Sweeping Lance"))
        assert lance["target_type"] == "aoe" and lance["scaling"] == [{"atk": 10.0}]
        assert lance["toughness_dmg"] == 40 and lance["energy_grant"] == 40.0
        arm_semantics = get_enemy_mechanics(get_monster_meta("1012040")["en"])["skills"]
        arm_semantic = next(s for s in arm_semantics if s["name"] == "Controlled Blasting")
        arm, hook = _enemy_controlled_blasting_action(get_enemy_skills("1012040")[5], arm_semantic)
        assert arm["target_type"] == "single" and arm["scaling"] == [{"atk": 15.0}]
        assert hook["effects"][0]["effect_type"] == "set_hp_to_percent"
        assert _enemy_controlled_blasting_action(get_enemy_skills("1012042")[5], arm_semantic) is None

    def test_offspring_direct_hit_split_and_semantic_routing(self):
        from hsr_nous.adapters.template_generator import _enemy_offspring_direct_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        semantics = get_enemy_mechanics(get_monster_meta("5023020")["en"])["skills"]
        by_name = {semantic["name"]: semantic for semantic in semantics}
        cases = [
            ("5023020", "502302001", "Rite of Gorging", "single", [0.6, 1.4]),
            ("5023020", "502302004", "Banquet of Beasts", "aoe", [0.3] * 8),
            ("5023021", "502302101", "Rite of Gorging", "single", [0.45, 1.05]),
            ("5023021", "502302104", "Banquet of Beasts", "aoe", [0.25] * 8),
        ]
        for enemy_id, skill_id, name, target_type, ratios in cases:
            raw = next(row for row in get_enemy_skills(enemy_id) if row["skill_id"] == skill_id)
            action, hook = _enemy_offspring_direct_action(raw, by_name[name])
            assert action["name"] == name and action["target_type"] == target_type
            assert action["instances"] == len(ratios)
            assert [variant["scaling"][0]["atk"] for variant in action["instance_variants"]] == \
                pytest.approx(ratios)
            if skill_id == "502302001":
                assert hook["effects"][0]["apply_chance"] == 0.8
                assert hook["effects"][0]["modifier"]["stat_effects"] == {"def_pct": -0.2}
            else:
                assert hook is None
        raw = next(row for row in get_enemy_skills("5023021") if row["skill_id"] == "502302104")
        assert _enemy_offspring_direct_action(raw, by_name["Rite of Gorging"]) is None

    def test_enrage_order_reads_bug_variant_chance(self):
        from hsr_nous.adapters.template_generator import _enemy_enrage_order_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("1013011") if r["skill_id"] == "101301102")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("1013011")["en"])["skills"]
                        if s["name"] == "Enrage Order")
        _action, hook = _enemy_enrage_order_action(raw, semantic)
        effect = hook["effects"][0]
        assert effect["apply_chance"] == 1.0 and effect["modifier"]["duration"] == 2
        assert _enemy_enrage_order_action(dict(raw, param_list=[0.3, 2.0, 0.5]), semantic) is None

    def test_sky_piercing_lance_fixed_bounce(self):
        from hsr_nous.adapters.template_generator import _enemy_sky_piercing_lance_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("4014013") if r["skill_id"] == "401401307")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("4014013")["en"])["skills"]
                        if s["name"] == "Sky-Piercing Lance")
        action = _enemy_sky_piercing_lance_action(raw, semantic)
        assert action["target_type"] == "bounce" and action["instances"] == 5
        assert action["scaling"] == [{"atk": 1.2}]
        assert action["toughness_dmg"] == 5 and action["energy_grant"] == 5.0
        # 上游 Ability 证明第三参数不参与段数/倍率，只允许已核对的原始 ID。
        for enemy_id, skill_id in (("4014010", "401401007"), ("4014011", "401401107")):
            extra = next(r for r in get_enemy_skills(enemy_id) if r["skill_id"] == skill_id)
            assert _enemy_sky_piercing_lance_action(extra, semantic)["instances"] == 5

    def test_frigid_waterfall_sprl_ignores_unread_third_param(self):
        from hsr_nous.adapters.template_generator import _enemy_frigid_waterfall_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("1004023") if r["skill_id"] == "100402304")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("1004023")["en"])["skills"]
                        if s["name"] == "Frigid Waterfall")
        action, hook = _enemy_frigid_waterfall_action(raw, semantic)
        assert action["scaling"] == [{"atk": 3.8}] and action["toughness_dmg"] == 15
        assert hook["effects"][0]["modifier"]["stat_exprs"] == {
            "all_dmg": "0.12 * stacks($self, 'ENEMY_FRIGID_WATERFALL')"}

    def test_bounce_empty_and_ratio_only_params(self):
        from hsr_nous.adapters.template_generator import _enemy_bounce_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        for enemy_id, skill_id, name, ratio in (
                ("4014010", "401401008", "Ruination of Night and Light", 1.2),
                ("4044010", "404401004", "Imaginary Geometric Inference Method", 0.48),
                ("4044010", "404401009", "FORMAT Malfunction_Zone", 0.6)):
            raw = next(r for r in get_enemy_skills(enemy_id) if r["skill_id"] == skill_id)
            semantic = next(s for s in get_enemy_mechanics(get_monster_meta(enemy_id)["en"])["skills"]
                            if s["name"] == name)
            action = _enemy_bounce_action(raw, semantic)
            assert action["instances"] == 10 and action["scaling"] == [{"atk": ratio}]

    def test_summon_rejects_unexplained_params(self):
        """带攻击参数的 Grizzly 普攻不得被同怪召唤语义误抢."""
        from hsr_nous.adapters.template_generator import _enemy_direct_action, _enemy_summon_action
        from hsr_nous.pipeline.enemies.loader import (
            get_enemy_detail, get_enemy_mechanics, get_enemy_skills, get_monster_meta)
        raw = get_enemy_skills("1013010")[-1]
        semantics = get_enemy_mechanics("Automaton Grizzly")["skills"]
        detonation = next(s for s in semantics if s["name"] == "Detonation Order")
        assert _enemy_summon_action(raw, detonation, get_enemy_detail("1013010"), get_monster_meta, level=80) is None
        destruction = next(s for s in semantics if s["name"] == "Destruction Order")
        assert _enemy_direct_action(raw, destruction)["scaling"] == [{"atk": 3.0}]

    def test_active_positions_exclude_passive_initiate(self):
        """Grizzly 的被动行不得挤占主动技能位次并误删 Destruction Order."""
        template = generate_enemy_template("1013010")
        assert [action["action_id"] for action in template["actions"]] == [
            "101301001", "101301002", "101301003", "101301004", "101301009"]
        assert template["policy"]["config"]["AIName"] == "Monster_RO_015"
        assert not any("未收编" in note for note in template["notes"])

    def test_omen_multi_summon_ids(self):
        from hsr_nous.adapters.template_generator import _enemy_multi_summon_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_detail, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("1004010") if r["skill_id"] == "100401002")
        semantic = {"name": "Omen of Everlasting Freeze", "type": "Summon",
                    "desc": "Summons Ice Edges."}
        _action, hook, specs = _enemy_multi_summon_action(
            raw, semantic, get_enemy_detail("1004010"), get_monster_meta, level=80)
        assert [spec["enemy_template"] for spec in specs] == ["1002011", "1002012"]
        assert len(hook["effects"]) == 2

    def test_shape_shifter_rebirth_and_vigor_ratios(self):
        """炼形者两变体读取各自采气比例；魔阴身士卒重生可解除且复活一次."""
        for enemy_id, expected in (("2023010", 0.025), ("2023011", 0.03)):
            template = generate_enemy_template(enemy_id)
            hook = next(h for h in template["hooks"] if h["event"] == "after_being_hit"
                        and "who_has('ENEMY_REBIRTH', 'enemy')" in h["condition"])
            assert hook["effects"] == [{
                "effect_type": "heal", "target": "self", "ratio": expected, "amount": 0}]
        mara = generate_enemy_template("2022010")
        start = next(h for h in mara["hooks"] if h["event"] == "on_battle_start")
        rebirth = start["effects"][0]["modifier"]
        assert rebirth["modifier_id"] == "ENEMY_REBIRTH"
        assert rebirth["revive_percent"] == 0.5 and rebirth["dispellable"] is True
        enter = next(h for h in mara["hooks"] if h["event"] == "actor_enter")
        assert enter["effects"][0]["modifier"] == rebirth

    def test_swallow_return_uses_variant_summon_ids(self):
        """彦卿变体沿用自身 SummonIDList，而不是只认基准怪的两个飞剑 ID."""
        from hsr_nous.adapters.template_generator import generate_enemy_template
        for enemy_id, sword_ids in (
                ("2004020", ("2002020", "2002021")),
                ("200402002", ("200202002", "200202102")),
                ("200402006", ("200202002", "200202102")),
                ("200402009", ("200202002", "200202102"))):
            template = generate_enemy_template(enemy_id)
            assert "200402002" in {action["action_id"] for action in template["actions"]}
            assert [spec["enemy_template"] for spec in template["summons"]] == [
                sword_ids[0], sword_ids[1], sword_ids[0], sword_ids[1]]

    def test_reverberation_wording_variants(self):
        from hsr_nous.adapters.template_generator import _enemy_reverberation_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills
        raw = get_enemy_skills("2013020")
        semantics = get_enemy_mechanics("Aurumaton Spectral Envoy")["skills"]
        subdue, hooks = _enemy_reverberation_action(raw[1], semantics[1])
        assert subdue["scaling"] == [{"atk": 3.6}] and len(hooks) == 2
        revert, _hooks = _enemy_reverberation_action(raw[2], semantics[2])
        assert revert["scaling"] == [{"atk": 3.0}]

    def test_midnight_tumult_shock_word_order(self):
        from hsr_nous.adapters.template_generator import _enemy_shock_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills
        action, hook = _enemy_shock_action(
            get_enemy_skills("2004014")[0], get_enemy_mechanics("Soulhook Sovereign")["skills"][0])
        assert action["scaling"] == [{"atk": 2.5}]
        modifier = hook["effects"][0]["modifier"]
        assert modifier["dot_ratio"] == 0.5 and modifier["duration"] == 3

    def test_def_impair_omits_explicit_chance_param_at_certainty(self):
        """银鬃近卫三项参数省略 100% 概率槽，仍与描述逐项对齐."""
        tpl = generate_enemy_template("1002040")
        assert tpl["actions"][0]["scaling"] == [{"atk": 3.0}]
        effect = tpl["hooks"][0]["effects"][0]
        assert effect["apply_chance"] == 1.0
        assert effect["target"] == "$event.target"
        assert effect["modifier"]["stat_effects"] == {"def_pct": -0.5}
        assert effect["modifier"]["duration"] == 2

    def test_def_impair_reduces_wording_variant(self):
        """Alloy Pommy 的 reduces 描述省略概率槽，按确定减防收编."""
        tpl = generate_enemy_template("5012120")
        assert [a["action_id"] for a in tpl["actions"]] == ["501212001", "501212002"]
        assert tpl["policy"]["config"]
        action = tpl["actions"][1]
        assert action["scaling"] == [{"atk": 2.0}] and action["target_type"] == "single"
        effect = tpl["hooks"][0]["effects"][0]
        assert effect["apply_chance"] == 1.0
        assert effect["modifier"]["stat_effects"] == {"def_pct": -0.5}
        assert effect["modifier"]["duration"] == 2

    def test_rite_of_gorging_attacked_target_and_ratio_only(self):
        from hsr_nous.adapters.template_generator import _enemy_def_impair_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("5023020") if str(r["skill_id"]) == "502302001")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("5023020")["en"])["skills"]
                        if s["name"] == "Rite of Gorging")
        action, hook = _enemy_def_impair_action(raw, semantic)
        assert action["scaling"] == [{"atk": 2.0}]
        effect = hook["effects"][0]
        assert effect["apply_chance"] == 0.8
        assert effect["modifier"]["stat_effects"] == {"def_pct": -0.2}
        assert effect["modifier"]["duration"] == 1
        mismatched = next(r for r in get_enemy_skills("5023021") if str(r["skill_id"]) == "502302101")
        assert _enemy_def_impair_action(mismatched, semantic) is None

    def test_distribute_text_variants(self):
        from hsr_nous.adapters.template_generator import _enemy_distribute_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        action = _enemy_distribute_action(
            get_enemy_skills("3003030")[3],
            get_enemy_mechanics(get_monster_meta("3003030")["en"])["skills"][3])
        assert action["scaling"] == [{"atk": 15.0}]
        assert action["target_type"] == "aoe" and action["split"] == "even"
        raw = next(r for r in get_enemy_skills("4014015") if r["skill_id"] == "401401510")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("4014015")["en"])["skills"]
                        if s["name"] == "All Realms Leveled, All Legions to Dust")
        action = _enemy_distribute_action(raw, semantic)
        assert action["scaling"] == [{"atk": 18.0}] and action["split"] == "even"

    def test_biting_obituary_enhance_and_break_hook(self):
        from hsr_nous.adapters.template_generator import _enemy_biting_obituary_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        action, hooks = _enemy_biting_obituary_action(
            get_enemy_skills("3014020")[2],
            get_enemy_mechanics(get_monster_meta("3014020")["en"])["skills"][2])
        assert action["target_type"] == "self"
        modifier = hooks[0]["effects"][0]["modifier"]
        assert modifier["stat_effects"] == {"all_dmg": 1.0}
        assert modifier["duration"] == 2
        assert hooks[1]["event"] == "on_break"
        assert hooks[1]["effects"][0]["modifier_id"] == modifier["modifier_id"]

    def test_allargando_shield_buff_and_toughness_lock(self):
        from hsr_nous.adapters.template_generator import _enemy_allargando_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        action, hook = _enemy_allargando_action(
            get_enemy_skills("3025010")[8],
            next(s for s in get_enemy_mechanics(get_monster_meta("3025010")["en"])["skills"]
                 if s["name"] == "Allargando"))
        assert action["target_type"] == "self"
        modifier = hook["effects"][0]["modifier"]
        assert modifier["shield"] == {"scaling": {"hp": 0.125}}
        assert modifier["stat_effects"] == {"all_dmg": 0.3, "dmg_dmg_reduction": 0.75}
        assert modifier["toughness_lock"] is True

    def test_living_eternal_flame_passive(self):
        from hsr_nous.adapters.template_generator import _enemy_convert_passive
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        hooks = _enemy_convert_passive(
            get_enemy_skills("4012023")[1],
            get_enemy_mechanics(get_monster_meta("4012023")["en"])["skills"][2])
        assert hooks[0]["event"] == "on_kill"
        effect = hooks[0]["effects"][0]
        assert effect["target"] == "$event.source"
        assert effect["modifier"]["stat_effects"] == {"spd_pct": 0.3, "all_dmg": 0.3}
        assert effect["modifier"]["duration"] == 2

    def test_dot_stack_caps_and_omitted_max_stack_param(self):
        shock = generate_enemy_template("2004010")["hooks"][0]["effects"][0]
        assert shock["apply_chance"] == 1.0
        assert shock["modifier"]["max_stack"] == 1  # 非叠层 Shock 重挂不得放大 DoT
        wind = generate_enemy_template("8001050")["hooks"][0]["effects"][0]
        assert wind["modifier"]["dot_ratio"] == 0.8
        assert wind["modifier"]["max_stack"] == 5  # 原始四项省略上限槽，文本 Max 5 对齐

    def test_aoe_dot_layouts(self):
        from hsr_nous.adapters.template_generator import _enemy_burn_action, _enemy_wind_shear_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        burn_action, burn_hook = _enemy_burn_action(
            get_enemy_skills("3024020")[4],
            next(s for s in get_enemy_mechanics(get_monster_meta("3024020")["en"])["skills"]
                 if s["name"] == "DHGDR: Supernova Overload"))
        assert burn_action["target_type"] == "aoe" and burn_action["scaling"] == [{"atk": 2.7}]
        burn = burn_hook["effects"][0]
        assert burn["target"] == "all_allies" and burn["apply_chance"] == 1.2
        assert burn["modifier"]["dot_ratio"] == 0.8 and burn["modifier"]["duration"] == 3

        wind_action, wind_hook = _enemy_wind_shear_action(
            get_enemy_skills("8024010")[2],
            next(s for s in get_enemy_mechanics(get_monster_meta("8024010")["en"])["skills"]
                 if s["name"] == "Cyclonic Swarm"))
        assert wind_action["target_type"] == "aoe" and wind_action["scaling"] == [{"atk": 1.5}]
        wind = wind_hook["effects"][0]
        assert wind["target"] == "all_allies"
        assert wind["modifier"]["dot_ratio"] == 0.5 and wind["modifier"]["max_stack"] == 5

    def test_wind_shear_direct_stack_layout(self):
        from hsr_nous.adapters.template_generator import _enemy_wind_shear_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        _action, hook = _enemy_wind_shear_action(
            get_enemy_skills("8024010")[0],
            next(s for s in get_enemy_mechanics(get_monster_meta("8024010")["en"])["skills"]
                 if s["name"] == "Time to Battle"))
        modifier = hook["effects"][0]["modifier"]
        assert modifier["stacks"] == 2 and modifier["duration"] == 3
        assert modifier["dot_ratio"] == 0.5 and modifier["max_stack"] == 5

    def test_bleed_uses_explicit_tick_expression(self):
        effect = generate_enemy_template("3001020")["hooks"][0]["effects"][0]
        assert effect["apply_chance"] == 0.5
        assert effect["modifier"]["dot_ratio_expr"] == "0.2 * $self.max_hp"
        assert "dot_ratio" not in effect["modifier"]

    def test_shock_reversed_params_and_certainty_slot(self):
        effect = generate_enemy_template("2022051")["hooks"][0]["effects"][0]
        assert effect["apply_chance"] == 1.0
        assert effect["modifier"]["dot_ratio"] == 1.5
        assert effect["modifier"]["duration"] == 3

    def test_crimson_blade_burn_omits_chance_param(self):
        from hsr_nous.adapters.template_generator import _enemy_burn_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        action, hook = _enemy_burn_action(
            get_enemy_skills("1023010")[0],
            get_enemy_mechanics("Searing Prowler")["skills"][0])
        assert action["scaling"] == [{"atk": 3.0}]
        modifier = hook["effects"][0]["modifier"]
        assert modifier["dot_ratio"] == 0.5 and modifier["duration"] == 3
        raw = next(r for r in get_enemy_skills("1023011") if r["skill_id"] == "102301101")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("1023011")["en"])["skills"]
                        if s["name"] == "Crimson Blade")
        action, hook = _enemy_burn_action(raw, semantic)
        assert action["scaling"] == [{"atk": 3.0}]
        assert hook["effects"][0]["modifier"]["dot_ratio"] == 0.5

    def test_bellowing_inferno_enkindle_is_stackable(self):
        from hsr_nous.adapters.template_generator import _enemy_burn_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("8003021") if r["skill_id"] == "800302101")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("8003021")["en"])["skills"]
                        if s["name"] == "Bellowing Inferno")
        action, hook = _enemy_burn_action(raw, semantic)
        assert action["scaling"] == [{"atk": 2.5}]
        modifier = hook["effects"][0]["modifier"]
        assert modifier["name"] == "Enkindle" and modifier["stacks"] == 1
        assert modifier["dot_ratio"] == 0.5 and modifier["duration"] == 2
        assert "max_stack" not in modifier

    def test_wind_shear_layouts_and_initial_stacks(self):
        from hsr_nous.adapters.template_generator import _enemy_wind_shear_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        juvenile = generate_enemy_template("8022010")["hooks"][0]["effects"][0]["modifier"]
        assert juvenile["stacks"] == 1 and juvenile["duration"] == 3
        assert juvenile["dot_ratio"] == 0.5
        mara = generate_enemy_template("2022010")["hooks"][0]["effects"][0]["modifier"]
        assert mara["stacks"] == 2 and mara["duration"] == 3
        assert mara["dot_ratio"] == 0.5
        action, hook = _enemy_wind_shear_action(
            get_enemy_skills("8003050")[0],
            next(s for s in get_enemy_mechanics("Stormbringer")["skills"]
                 if s["name"] == "Watchful Meteor"))
        assert action["scaling"] == [{"atk": 3.0}]
        modifier = hook["effects"][0]["modifier"]
        assert modifier["stacks"] == 1 and modifier["max_stack"] == 5
        assert modifier["dot_ratio"] == 0.75 and modifier["duration"] == 2
        raw = next(r for r in get_enemy_skills("2023031") if r["skill_id"] == "202303103")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("2023031")["en"])["skills"]
                        if s["name"] == "Arboreal Thorns")
        action, hook = _enemy_wind_shear_action(raw, semantic)
        assert action["scaling"] == [{"atk": 3.0}]
        modifier = hook["effects"][0]["modifier"]
        assert modifier["dot_ratio"] == 1.0 and modifier["duration"] == 3
        assert modifier["max_stack"] == 5

    def test_cloud_edge_alternate_vulnerability_layout(self):
        effect = generate_enemy_template("2002010")["hooks"][0]["effects"][0]
        assert effect["modifier"]["stat_effects"] == {"vulnerability": 0.25}
        assert effect["modifier"]["duration"] == 2

    def test_great_ax_weaken_explicit_layout(self):
        from hsr_nous.adapters.template_generator import _enemy_weaken_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills
        raw = next(r for r in get_enemy_skills("2005010") if r["skill_id"] == "200501002")
        semantic = next(s for s in get_enemy_mechanics("Maddened Feixiao")["skills"]
                        if s["name"] == "Great Ax: Irontalon")
        action, hook = _enemy_weaken_action(raw, semantic)
        assert action["scaling"] == [{"atk": 4.0}]
        effect = hook["effects"][0]
        assert effect["apply_chance"] == 1.0
        assert effect["modifier"]["stat_effects"] == {"all_dmg": -0.2}
        assert effect["modifier"]["duration"] == 2

    def test_enchainment_single_imprison_without_spd_down(self):
        from hsr_nous.adapters.template_generator import _enemy_imprison_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("2013010") if r["skill_id"] == "201301004")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("2013010")["en"])["skills"]
                        if s["name"] == "Enchainment")
        action, hook = _enemy_imprison_action(raw, semantic)
        assert action["target_type"] == "single" and action["scaling"] == [{"atk": 5.0}]
        assert action["instances"] == 2
        assert action["instance_variants"] == [
            {"scaling": [{"atk": 1.0}], "toughness_dmg": 3.0},
            {"scaling": [{"atk": 4.0}], "toughness_dmg": 12.0},
        ]
        effect = hook["effects"][0]
        assert effect["target"] == "$event.target" and effect["apply_chance"] == 1.0
        modifier = effect["modifier"]
        assert modifier["control_kind"] == "imprison" and modifier["duration"] == 1
        assert modifier["stat_effects"] == {}
        assert modifier["on_apply"] == [{"effect_type": "delay_action", "target": "self", "amount": 50.0}]

    def test_hoarfrost_freeze_omits_duration_text(self):
        from hsr_nous.adapters.template_generator import _enemy_ironthorn_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("1004011") if r["skill_id"] == "100401104")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("1004011")["en"])["skills"]
                        if s["name"] == "Hoarfrost of Eternal Isolation")
        _action, hooks = _enemy_ironthorn_action(raw, semantic)
        assert hooks[0]["effects"][0]["modifier"]["duration"] == 1
        assert hooks[1]["effects"][0]["scaling_atk"] == 1.125

    def test_combat_redeployment_boost_precedes_immediate_action(self):
        from hsr_nous.adapters.template_generator import _enemy_combat_redeployment_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("1004031") if r["skill_id"] == "100403102")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("1004031")["en"])["skills"]
                        if s["name"] == "Combat Redeployment")
        _action, hook = _enemy_combat_redeployment_action(raw, semantic)
        assert [effect["effect_type"] for effect in hook["effects"]] == [
            "remove_modifier", "apply_modifier", "immediate_action"]
        modifier = hook["effects"][1]["modifier"]
        assert modifier["stat_effects"] == {"all_dmg": 0.2}
        assert modifier["duration"] == 1

    def test_oversaturated_bombardment_stackable_def_down(self):
        from hsr_nous.adapters.template_generator import _enemy_shrewd_bombing_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("1014011") if r["skill_id"] == "101401104")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("1014011")["en"])["skills"]
                        if s["name"] == "Oversaturated Bombardment")
        action, hook = _enemy_shrewd_bombing_action(raw, semantic)
        assert action["instances"] == 12 and action["scaling"] == [{"atk": 0.15}]
        modifier = hook["effects"][0]["modifier"]
        assert modifier["stat_effects"] == {"def_pct": -0.2}
        assert modifier["duration"] == 3 and modifier["stacks"] == 1
        assert "max_stack" not in modifier

    def test_daybreak_dispersal_element_variants(self):
        from hsr_nous.adapters.template_generator import _enemy_daybreak_dispersal_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        for enemy_id, element in (("5013050", "fire"), ("5013060", "imaginary"), ("5013070", "physical")):
            raw = next(r for r in get_enemy_skills(enemy_id) if str(r["skill_id"]).endswith("005"))
            semantic = next(s for s in get_enemy_mechanics(get_monster_meta(enemy_id)["en"])["skills"]
                            if s["name"] == "Daybreak Dispersal")
            _action, hook = _enemy_daybreak_dispersal_action(raw, semantic)
            modifier = hook["effects"][1]["modifier"]
            assert modifier["stat_effects"] == {"vulnerability": 0.3, f"res_{element}": -0.4}

    def test_special_ai_path_requires_full_sequence_coverage(self):
        baryon = generate_enemy_template("8011010")
        assert baryon["actions"][0]["action_id"] == "801101001"
        assert baryon["policy"]["sequence"] == ["801101001"]
        kafka = generate_enemy_template("2004010")
        assert kafka["actions"][0]["action_id"] == "200401001"
        assert kafka["policy"]["sequence"] == ["200401001"]
        grizzly = generate_enemy_template("1013010")
        assert grizzly["actions"][-1]["action_id"] == "101301009"
        assert grizzly["policy"]["config"]  # 主动位次排除被动行后，专属序列覆盖完整
        trampler = generate_enemy_template("8013010")
        assert trampler["policy"]["config"]["AIName"] == "Monster_AML_Elite01_00"
        assert not any("initial:no-executable-decision" in note for note in trampler["notes"])
        fortune_if = generate_enemy_template("3002022")
        assert fortune_if["actions"] == [] and "policy" not in fortune_if  # config-only 无可执行覆盖同样不留空 policy

    def test_timed_charge_action_text_variants(self):
        from hsr_nous.adapters.template_generator import _enemy_timed_charge_action
        descriptions = [
            ("Charge", "The next action uses Self-Exploding Module."),
            ("Charge", "Enters the Charging state. Uses Work Culture Shock in the next action."),
            ("Charging", 'Enters the Charging state. Uses "Drowned in the Crimson Sea" in the next turn.'),
            ("Charge", "Enters the Charging state. Casts Liberation in the next action."),
            ("Charge", "Enters the Charging state. Cast Cascading Laceration on all targets in the next action."),
            ("Charge", 'Enters Japa. Cast "Black Prana\'s Snare" on all targets during the next action.'),
            ("Charging", 'This unit enters the "Ominous Degeneration" state. Uses "Torrential Surge" in the next action.'),
        ]
        for index, (skill_type, desc) in enumerate(descriptions):
            action = _enemy_timed_charge_action(
                {"skill_id": f"T{index}", "param_list": []},
                {"name": "Charge", "type": skill_type, "desc": desc})
            assert action["action_id"] == f"T{index}" and action["target_type"] == "self"
        assert _enemy_timed_charge_action(
            {"skill_id": "BAD", "param_list": [1.0]},
            {"name": "Charge", "type": "Charge", "desc": descriptions[1][1]}) is None
        for desc in (
            "Enters the Charging state and gains Toughness Protection. Uses X in the next action.",
            "Enters the Nightfall state and locks onto 2 characters. Uses X in the next action.",
        ):
            assert _enemy_timed_charge_action(
                {"skill_id": "BAD", "param_list": []},
                {"name": "Charge", "type": "Charge", "desc": desc}) is None
        yanqing = generate_enemy_template("2004020")
        assert next(a for a in yanqing["actions"] if a["action_id"] == "200402005")["target_type"] == "self"

    def test_charge_buff_without_duration_covers_next_action(self):
        from hsr_nous.adapters.template_generator import _enemy_charge_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills
        raw = next(s for s in get_enemy_skills("1004014") if s["skill_id"] == "100401405")
        semantic = next(s for s in get_enemy_mechanics("Annihilator of Desolation Mistral")["skills"]
                        if s["name"] == "Wrath of Winterland Saints")
        action, hook = _enemy_charge_action(raw, semantic)
        assert action["action_id"] == "100401405"
        modifier = hook["effects"][0]["modifier"]
        assert modifier["stat_effects"] == {"all_dmg": 0.3}
        assert modifier["duration"] == 2
        with_extra_effect = dict(semantic, desc=semantic["desc"] + " Gains a Shield.")
        assert _enemy_charge_action(raw, with_extra_effect) is None
        # 未核实的其他技能不得把关联参数槽误当蓄力比例。
        assert _enemy_charge_action(dict(raw, skill_id="OTHER", param_list=[3.0]), semantic) is None

    def test_charge_buff_empty_params_uses_description(self):
        from hsr_nous.adapters.template_generator import _enemy_charge_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(s for s in get_enemy_skills("8013145") if s["skill_id"] == "801314505")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("8013145")["en"])["skills"]
                        if s["name"] == "Cataclysm Precursor")
        assert raw["param_list"] == []
        _action, hook = _enemy_charge_action(raw, semantic)
        modifier = hook["effects"][0]["modifier"]
        assert modifier["stat_effects"] == {"atk_pct": 0.4}
        assert modifier["duration"] == 2

    def test_antimatter_engine_instance_values_and_impending_doom(self):
        """普通反物质引擎按实例参数转换；终结技严格直译 Ability 的八段交替伤害."""
        for enemy_id, boost_ratio, total_ratio, doom_ratio in (
            ("8013141", 0.6, 4.8, 3.6),
            ("8013144", 0.2, 2.8, 3.4),
        ):
            template = generate_enemy_template(enemy_id)
            actions = {action["action_id"]: action for action in template["actions"]}
            assert set(actions) == {f"{enemy_id}0{index}" for index in range(1, 7)}
            assert template["policy"]["config"]
            modifiers = {
                effect["modifier"]["modifier_id"]: effect["modifier"]
                for hook in template["hooks"] for effect in hook["effects"]
                if effect.get("effect_type") == "apply_modifier"
            }
            for suffix in ("01", "02", "03"):
                modifier = modifiers[f"ENEMY_{enemy_id}{suffix}_ENHANCED"]
                assert modifier["stat_effects"] == {"atk_pct": boost_ratio}
                assert modifier["duration"] == 2
            assert actions[f"{enemy_id}04"]["scaling"] == [{"atk": total_ratio}]
            charge = modifiers[f"ENEMY_{enemy_id}05_CHARGE"]
            assert charge["stat_effects"] == {"atk_pct": boost_ratio}
            doom_hook = next(
                hook for hook in template["hooks"] if f"'{enemy_id}06'" in hook["condition"])
            effects = doom_hook["effects"]
            assert [effect["damage_type"] for effect in effects] == ["quantum", "imaginary"] * 4
            assert [effect["scaling_atk"] for effect in effects] == [doom_ratio * 0.125] * 8
            assert {effect["toughness_dmg"] for effect in effects} == {1.875}
            assert {effect["energy_grant"] for effect in effects} == {15.0}
            assert {effect["action_type"] for effect in effects} == {"skill"}

    def test_lesser_sting_outrage_detonation(self):
        tpl = generate_enemy_template("8022020")
        assert [a["action_id"] for a in tpl["actions"]] == ["802202001", "802202002"]
        assert tpl["policy"]["config"]["AIName"] == "WMonster_TY_Elite01_03"
        action = tpl["actions"][1]
        assert action["scaling"] == [{"atk": 3.0}]
        assert "scaling_blast" not in action  # 主邻同倍率，引擎沿用主倍率
        effects = [effect for hook in tpl["hooks"] for effect in hook["effects"]]
        outrage = next(effect for effect in effects
                       if (effect.get("modifier") or {}).get("control_kind") == "outrage")
        assert outrage["modifier"]["duration"] == 2
        assert any(effect.get("effect_type") == "set_hp_to_percent" for effect in effects)

    def test_shield_reflect_complete_variant(self):
        from hsr_nous.adapters.template_generator import _enemy_shield_reflect_action
        from hsr_nous.pipeline.enemies.loader import get_enemy_ai_config, get_enemy_mechanics, get_enemy_skills, get_monster_meta
        raw = next(r for r in get_enemy_skills("1003012") if r["skill_id"] == "100301203")
        semantic = next(s for s in get_enemy_mechanics(get_monster_meta("1003012")["en"])["skills"]
                        if s["name"] == "Shield Reflect")
        config = get_enemy_ai_config("Config/ConfigAI/Monster_W1_Soldier03_00_AI_RL.json")
        action, hooks = _enemy_shield_reflect_action(raw, semantic, config)
        assert action["action_id"] == "100301203"
        assert len(hooks) == 3
        assert "100301202" in hooks[2]["condition"]

    def test_silvermane_rl_alias_and_one_more(self):
        """普通/RL 增援都有 OneMore；RL Skill09 复用 Assault 并条件追加回合."""
        for enemy_id in ("1003010", "1003012", "1003013"):
            template = generate_enemy_template(enemy_id)
            assert [action["action_id"] for action in template["actions"]] == [
                f"{enemy_id}01", f"{enemy_id}02", f"{enemy_id}03", f"{enemy_id}04"]
            assert template["policy"]["config"]
            reinforcement = next(
                hook for hook in template["hooks"] if hook["condition"].endswith(f"'{enemy_id}04'"))
            assert [effect["effect_type"] for effect in reinforcement["effects"]] == [
                "summon", "summon", "grant_extra_turn"]
            assert [spec["enemy_template"] for spec in template["summons"]] == ["1002040"] * 2
            assault_extra = [
                hook for hook in template["hooks"]
                if f"'{enemy_id}01'" in hook["condition"]
                and any(effect["effect_type"] == "grant_extra_turn" for effect in hook["effects"])
            ]
            if enemy_id == "1003010":
                assert not assault_extra
            else:
                assert template["policy"]["skill_ids"]["Skill09"] == f"{enemy_id}01"
                assert len(assault_extra) == 1
                assert "MW1_Soldier03_00_RL_AIFlag" in assault_extra[0]["condition"]

    def test_direwolf_felling_order_and_instance_roster(self):
        """五个普通齿狼实例均生成完整技能；Felling 按 Ability 为 10×40%."""
        for enemy_id in ("1013020", "101302002", "101302017", "101302028", "101302032"):
            template = generate_enemy_template(enemy_id)
            assert [action["action_id"] for action in template["actions"]] == [
                "101302001", "101302002", "101302003", "101302004"]
            assert template["policy"]["config"]
            felling = template["actions"][0]
            assert felling["scaling"] == [{"atk": 0.4}]
            assert felling["instances"] == 10 and felling["toughness_dmg"] == 2.0
            insert_hook = next(hook for hook in template["hooks"] if hook["event"] == "on_become_target")
            assert "not has_shield($event.target)" in insert_hook["condition"]
            insert_effects = [effect for hook in template["hooks"]
                              if hook["event"] == "on_become_target" for effect in hook["effects"]]
            assert {"set_dynamic_value", "grant_extra_turn"} <= {
                effect["effect_type"] for effect in insert_effects}

    def test_trotter_giant_scared_text_variant(self):
        tpl = generate_enemy_template("8002109")
        assert [a["action_id"] for a in tpl["actions"]] == [
            "800210901", "800210902", "800210903"]
        assert tpl["policy"]["config"]["AIName"] == "Monster_XP_Minion04_01"
        modifiers = [hook["effects"][0]["modifier"] for hook in tpl["hooks"]
                     if hook["effects"][0].get("effect_type") == "apply_modifier"]
        assert [m["modifier_id"] for m in modifiers] == [
            "MMonster_XP_Minion04_01_EscapingCharge01",
            "MMonster_XP_Minion04_01_EscapingCharge02",
        ]

    def test_end_of_bow_omits_explicit_base_chance(self):
        tpl = generate_enemy_template("8013011")
        action = next(a for a in tpl["actions"] if a["action_id"] == "801301105")
        assert action["scaling"] == [{"atk": 8.0}]
        effect = next(eff for hook in tpl["hooks"] for eff in hook["effects"]
                      if eff.get("modifier", {}).get("control_kind") == "entangle")
        assert effect["apply_chance"] == 1.0
        assert effect["modifier"]["dot_ratio"] == 0.8
        assert effect["modifier"]["on_apply"][0]["amount"] == 100.0

    def test_trotter_charge_markers_come_from_config(self):
        hooks = generate_enemy_template("8002050")["hooks"]
        modifiers = [hook["effects"][0]["modifier"] for hook in hooks
                     if hook["effects"][0].get("effect_type") == "apply_modifier"]
        assert [m["modifier_id"] for m in modifiers] == [
            "MMonster_XP_Minion04_01_EscapingCharge01",
            "MMonster_XP_Minion04_01_EscapingCharge02",
        ]
        assert all(m["singleton_group"] == "escape_charge" for m in modifiers)

    def test_numbered_fandom_variant_disambiguated_by_weakness(self):
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics
        matched = get_enemy_mechanics("Ice Edge", weakness=["fire", "thunder"])
        assert matched and matched["_page_title"] == "Ice Edge (1)"
        assert get_enemy_mechanics("Ice Edge") is None
        assert get_enemy_mechanics("Ice Edge", weakness=["fire", "ice"]) is None

    def test_boss_title_alias(self):
        from hsr_nous.pipeline.enemies.loader import get_enemy_mechanics
        matched = get_enemy_mechanics("Cocolia")
        assert matched and matched["_page_title"] == "Cocolia (Boss)"
        assert get_enemy_mechanics("Gepard")["_page_title"] == "Gepard (Boss)"

    def test_full_smoke_all_monsters(self):
        """全量冒烟：模板花名册 + Hakushin 关卡实例花名册生成不炸."""
        from hsr_nous.pipeline.stages.loader import list_hakushin_monster_ids
        mv = json.loads((_ROOT / "monstervalue.json").read_text(encoding="utf-8"))
        enemy_ids = set(mv)
        for mode in ("moc", "pf", "as"):
            enemy_ids.update(list_hakushin_monster_ids(mode))
        for eid in sorted(enemy_ids):
            tpl = generate_enemy_template(eid, level=80)
            assert tpl["base_stats"]["hp"] >= 0


class TestMonsterMetaQuery:
    """A2：monster.json 读取下沉 pipeline 查询函数（生成器不拼数据路径）."""

    def test_get_monster_meta_default(self):
        from hsr_nous.pipeline.enemies.loader import get_monster_meta
        meta = get_monster_meta("1002011")
        assert meta and meta["en"] == "Ice Edge"
        assert get_monster_meta("9999999_不存在") is None

    def test_instance_meta_resolves_template_name(self):
        from hsr_nous.pipeline.enemies.loader import get_monster_meta
        instance = get_monster_meta("100401401")
        template = get_monster_meta("1004014")
        assert instance and template and instance["en"] == template["en"]


class TestEnemyAIConfig:
    def test_load_missing_and_path_guard(self, tmp_path):
        from hsr_nous.pipeline.enemies.loader import get_enemy_ai_config
        path = tmp_path / "Config" / "ConfigAI"
        path.mkdir(parents=True)
        (path / "demo.json").write_text('{"AIName": "demo"}', encoding="utf-8")
        assert get_enemy_ai_config(
            "Config/ConfigAI/demo.json", tbgd_dir=str(tmp_path)) == {"AIName": "demo"}
        assert get_enemy_ai_config("Config/ConfigAI/missing.json", tbgd_dir=str(tmp_path)) is None
        with pytest.raises(ValueError, match="非法 AIPath"):
            get_enemy_ai_config("../demo.json", tbgd_dir=str(tmp_path))

    def test_update_downloads_referenced_config_ai(self, tmp_path, monkeypatch):
        from hsr_nous.pipeline.enemies import update as enemies_update
        tables = {
            "MonsterTemplateConfig.json": [{
                "MonsterTemplateID": 1, "AIPath": "Config/ConfigAI/A.json",
            }],
            "MonsterConfig.json": [{
                "MonsterID": 1, "MonsterTemplateID": 1,
                "OverrideAIPath": "Config/ConfigAI/B.json",
            }],
            "MonsterSkillConfig.json": [],
            "EliteGroup.json": [],
            "HardLevelGroup.json": [],
            "BattleTargetConfig.json": [],
        }
        configs = {
            "Config/ConfigAI/A.json": {"AIName": "A"},
            "Config/ConfigAI/B.json": {"AIName": "B"},
        }
        for filename in (*enemies_update.GLOBAL_MODIFIER_FILES,
                         *enemies_update.GLOBAL_TASK_LIST_FILES):
            configs[filename] = {}
        contents = {name: json.dumps(value).encode() for name, value in
                    {**tables, **configs}.items()}
        calls = []

        class FakeArchive:
            def __init__(self, timeout):
                pass

            def read(self, filename):
                if filename in contents:
                    calls.append(filename)
                    return contents[filename]
                raise FileNotFoundError(filename)

            def list_files(self, prefix):
                return set()

            def close(self):
                pass

        monkeypatch.setattr(enemies_update, "_Archive", FakeArchive)
        monkeypatch.setattr(enemies_update, "_head_sha", lambda timeout: "fake-sha")
        assert enemies_update.run_update(data_dir=str(tmp_path)) == 0
        assert (tmp_path / "Config" / "ConfigAI" / "A.json").exists()
        assert (tmp_path / "Config" / "ConfigAI" / "B.json").exists()
        assert max(calls.index(name) for name in enemies_update.TBGD_FILES) < min(
            calls.index("Config/ConfigAI/A.json"), calls.index("Config/ConfigAI/B.json"))
        manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
        assert manifest["failed"] == []


class TestEnemyDataDirInjection:
    """A2：data_dir 注入——生成器读注入根的 tbgd/monster/fandom 数据（缺省走缺省根）."""

    @pytest.fixture()
    def mini_data(self, tmp_path):
        import json as j
        tbgd = tmp_path / "turnbasedgamedata"
        tbgd.mkdir(parents=True)
        (tbgd / "MonsterTemplateConfig.json").write_text(j.dumps([{
            "MonsterTemplateID": 9001, "AttackBase": {"Value": 100.0},
            "DefenceBase": {"Value": 50.0}, "HPBase": {"Value": 1000.0},
            "SpeedBase": {"Value": 100.0}, "StanceBase": {"Value": 30.0},
            "StatusResistanceBase": {"Value": 0.1}}]), encoding="utf-8")
        (tbgd / "MonsterConfig.json").write_text(j.dumps([{
            "MonsterID": 9001, "MonsterTemplateID": 9001,
            "HardLevelGroup": 1, "EliteGroup": 1,
            "StanceWeakList": ["Fire"]}]), encoding="utf-8")
        (tbgd / "HardLevelGroup.json").write_text(j.dumps([{
            "HardLevelGroup": 1, "Level": 80, "HPRatio": {"Value": 1.0},
            "AttackRatio": {"Value": 1.0}, "DefenceRatio": {"Value": 1.0},
            "SpeedRatio": {"Value": 1.0}, "StanceRatio": {"Value": 1.0}}]), encoding="utf-8")
        (tbgd / "EliteGroup.json").write_text(j.dumps([{
            "EliteGroup": 1, "HPRatio": {"Value": 1.0}, "AttackRatio": {"Value": 1.0},
            "DefenceRatio": {"Value": 1.0}, "SpeedRatio": {"Value": 1.0},
            "StanceRatio": {"Value": 1.0}}]), encoding="utf-8")
        (tbgd / "MonsterSkillConfig.json").write_text("[]", encoding="utf-8")
        hak = tmp_path / "stages" / "hakushin"
        hak.mkdir(parents=True)
        (hak / "monster.json").write_text(j.dumps({
            "9001": {"en": "Test Dummy"}}), encoding="utf-8")
        (tmp_path / "fandom_enemy_data.json").write_text(j.dumps({
            "Test Dummy": {"skills": [{"name": "Slap", "type": "Basic ATK",
                                       "desc": "Deals damage."}]}}), encoding="utf-8")
        return str(tmp_path)

    def test_generate_reads_injected_data_dir(self, mini_data):
        tpl = generate_enemy_template("9001", level=80, data_dir=mini_data)
        assert tpl["name"] == "Test Dummy"          # monster.json 来自注入根
        assert tpl["base_stats"]["hp"] == 1000.0    # tbgd 公式链来自注入根
        assert tpl["weakness"] == ["fire"]
        assert any("Slap" in n for n in tpl["notes"])  # fandom 技能 notes 来自注入根

    def test_default_data_dir_unchanged(self):
        """缺省行为不变：生产根读真数据（命名两态——官方英文名）."""
        tpl = generate_enemy_template("1002011", level=80)
        assert tpl["name"] == "Ice Edge"
