"""编译层测试：DSL 模板(YAML inline) → CompiledEncounter → 引擎 → 对轴 golden case.

v0.1 的 4050 手算基准必须经"模板→编译→执行"的正式路径复现——
这才叫"引擎能吃 DSL 模板"。
"""
from __future__ import annotations

import math

import pytest

from hsr_nous.sim.compile import compile_encounter, desugar, list_sugars
from hsr_nous.sim.compile.sugar import SugarError
from hsr_nous.sim.engine import CombatEngine
from hsr_nous.sim.pipeline import MODE_EXPECTED

HERO_YAML = {
    "build": {
        "team": [{
            "character_template": "inline",
            "actor_id": "hero",
            "name": "黄泉",
            "level": 80,
            "base_stats": {
                "atk": 3000, "spd": 134, "hp": 1200, "max_energy": 110,
                "crit_rate": 0.5, "crit_dmg": 1.0,
            },
            "actions": [{
                "action_id": "hero_basic", "name": "普攻", "action_type": "basic",
                "target_type": "single", "damage_type": "thunder",
                "scaling": [{"atk": 1.0}],
            }],
        }],
        "policy": {
            "name": "default",
            "action_rules": [
                {"condition": "energy >= max_energy", "action": "ultimate", "priority": 90},
                {"condition": "true", "action": "basic", "priority": 0},
            ],
            "target_rules": [],
            "parameters": {},
        },
    }
}

STAGE_YAML = {
    "stage": {
        "stage_id": "dummy_150",
        "enemies": [{
            "actor_id": "enemy", "name": "假人", "level": 80,
            "hp": 1_000_000_000, "spd": 100, "weakness": ["thunder"],
        }],
        "termination": {"mode": "fixed_av", "max_action_value": 150},
    }
}


class TestCompileEndToEnd:
    def test_template_to_battle_hand_calc(self):
        """模板→编译→执行：134 速两动 × 2025 = 4050（与手写对象路径全等）."""
        compiled = compile_encounter(HERO_YAML, STAGE_YAML)
        engine = CombatEngine.from_compiled(compiled, mode=MODE_EXPECTED, initial_energy_ratio=0.0)
        state = engine.run()
        hits = [l for l in state.log if "黄泉" in l and "伤害" in l]
        assert len(hits) == 2, f"134 速 150AV 应两动：{hits}"
        assert math.isclose(state.total_damage, 4050.0, rel_tol=1e-6)

    def test_compiled_is_frozen(self):
        """编译产物不可变（纯净不变量前提）."""
        compiled = compile_encounter(HERO_YAML, STAGE_YAML)
        with pytest.raises(Exception):
            compiled.stage.enemies = ()  # type: ignore

    def test_initial_modifiers_copied_per_engine(self):
        """同一 compiled 重建引擎不得继承上局残骸：初始 modifier 逐引擎拷贝挂载——
        第一台 tick 耗尽初始件后，第二台开局 duration 仍为原值."""
        from dataclasses import replace
        from hsr_nous.sim.state import Modifier
        compiled = compile_encounter(HERO_YAML, STAGE_YAML)
        # 顶层容器只读——"改"编译产物 = replace 产新实例（冻结产物标准手法，
        # __post_init__ 重新包装顶层容器）
        compiled = replace(compiled, modifiers_by_actor={"hero": [Modifier(
            modifier_id="INIT_BUF", name="初始增益", modifier_type="buff",
            duration=2, dispellable=False)]})
        eng1 = CombatEngine.from_compiled(compiled, mode=MODE_EXPECTED, initial_energy_ratio=0.0)
        eng1.setup()
        st1 = eng1.state.actors["hero"]
        assert st1.modifiers["INIT_BUF"] is not compiled.modifiers_by_actor["hero"][0], \
            "挂载的必须是拷贝，不是 compiled 资产本体"
        eng1._tick_modifiers(st1)  # 2→1
        eng1._tick_modifiers(st1)  # 1→0 到期移除
        assert "INIT_BUF" not in st1.modifiers, "第一台已 tick 耗尽初始件"
        eng2 = CombatEngine.from_compiled(compiled, mode=MODE_EXPECTED, initial_energy_ratio=0.0)
        eng2.setup()
        st2 = eng2.state.actors["hero"]
        assert st2.modifiers["INIT_BUF"].duration == 2, \
            "第二台引擎开局 duration 必须为原值 2（不是第一台 tick 残骸）"

    def test_initial_modifier_mutable_containers_isolated(self):
        """初始 modifier 的 instances/dynamic_values 也逐引擎拷贝——旧 replace 浅拷
        致两容器与 compiled 资产共享，一局叠层/动态值流入另一局同 compiled 引擎。"""
        from dataclasses import replace
        from hsr_nous.sim.state import Modifier
        compiled = compile_encounter(HERO_YAML, STAGE_YAML)
        compiled = replace(compiled, modifiers_by_actor={"hero": [Modifier(
            modifier_id="INIT_BUF", name="初始增益", modifier_type="buff",
            duration=99, dispellable=False, stack_mode="multiple")]})
        asset = compiled.modifiers_by_actor["hero"][0]
        eng1 = CombatEngine.from_compiled(compiled, mode=MODE_EXPECTED, initial_energy_ratio=0.0)
        eng1.setup()
        m1 = eng1.state.actors["hero"].modifiers["INIT_BUF"]
        assert m1.instances is not asset.instances, "instances 容器须逐引擎拷贝"
        assert m1.dynamic_values is not asset.dynamic_values, "dynamic_values 容器须逐引擎拷贝"
        m1.instances.append(Modifier(modifier_id="EXTRA", name="x", modifier_type="buff"))
        m1.dynamic_values["k"] = 1.0
        assert not asset.instances and not asset.dynamic_values, "编译资产不得被就地改"
        eng2 = CombatEngine.from_compiled(compiled, mode=MODE_EXPECTED, initial_energy_ratio=0.0)
        eng2.setup()
        m2 = eng2.state.actors["hero"].modifiers["INIT_BUF"]
        assert not m2.instances and not m2.dynamic_values, "第二局不带第一局 phantom 叠层/动态值"


class TestSugarDesugar:
    """v0.3 糖 API 三用例（per_turn/custom_reset/未知窗口）已随 51993a1 糖重写退役——
    现役四联件形态的语义覆盖在 tests/sim/test_sugar.py（含 reset_on 须总线契约事件新闸）。
    此处仅留与 API 变迁无关的注册表闭合计律。"""

    def test_unregistered_sugar_rejected(self):
        with pytest.raises(SugarError):
            desugar("my_custom_sugar", {})

    def test_registry_closed(self):
        assert "trigger_limit" in list_sugars()


class TestCompiledPolicyRuntime:
    def test_ult_rule_fires_when_full(self):
        """action_rule 'energy >= max_energy → ultimate'：满能时选 ultimate."""
        build = {
            "build": {
                "team": [{
                    "character_template": "inline", "actor_id": "h", "name": "h", "level": 80,
                    "base_stats": {"atk": 100, "spd": 300, "max_energy": 100},
                    "actions": [
                        {"action_id": "b", "name": "b", "action_type": "basic", "target_type": "single", "damage_type": "fire", "scaling": [{"atk": 1.0}]},
                        {"action_id": "u", "name": "u", "action_type": "ultimate", "target_type": "single", "damage_type": "fire", "scaling": [{"atk": 3.0}], "energy_cost": 100},
                    ],
                }],
                "policy": {
                    "name": "p",
                    "action_rules": [
                        {"condition": "energy >= max_energy", "action": "ultimate", "priority": 90},
                        {"condition": "true", "action": "basic", "priority": 0},
                    ],
                },
            }
        }
        stage = {"stage": {"stage_id": "s", "enemies": [{"actor_id": "e", "hp": 1e9, "spd": 100, "weakness": ["fire"]}]}}
        compiled = compile_encounter(build, stage)
        engine = CombatEngine.from_compiled(compiled, mode=MODE_EXPECTED, initial_energy_ratio=1.0)
        state = engine.run()
        assert any("u" in l.split("使用")[1].split("造成")[0] for l in state.log if "使用" in l), f"满能应开大：{state.log[:5]}"


class TestRelicComputation:
    def test_relic_stats_accumulate(self):
        """精确对账：返回词条池 {hp: 705.6, def_pct: 0.702, spd: 5.2}——stats 不烘焙。

        head 主 hp(+705.6)、副 def_pct×3(+0.162)、副 spd×2(+5.2)；body 主 def_pct(+0.54)。
        词条一律经 RELIC 初始 modifier 通道进面板（与行迹/套装同通道；编译期烘焙会
        污染 Layer 1.5 白值基数双重计，2026-09-23 对拍试点实证）。
        """
        from hsr_nous.sim.compile.build_compiler import BuildCompiler
        from hsr_nous.sim_schema.actor import StatBlock
        stats = StatBlock(hp=1000, def_=500)
        affixes = BuildCompiler().apply_relics(stats, {
            "head": {"main": "hp", "subs": {"def_pct": 3, "spd": 2}},
            "body": {"main": "def_pct", "subs": {}},
        })
        assert stats.hp == 1000 and stats.def_ == 500, "词条不烘焙（白值保持纯净）"
        assert affixes == {"hp": pytest.approx(705.6, rel=1e-6),
                           "def_pct": pytest.approx(0.702, rel=1e-6),
                           "spd": pytest.approx(5.2, rel=1e-6)}

    def test_relic_affix_panel_via_modifier(self):
        """词条经 RELIC 初始件进面板（引擎层精确对账：hp=1000+705.6 / def=500×1.702）."""
        build = {
            "build": {
                "team": [{
                    "inline": True, "actor_id": "u", "name": "测试员", "level": 80,
                    "base_stats": {"hp": 1000, "def": 500},
                    "actions": [{"action_id": "u1", "name": "普攻", "action_type": "basic",
                                 "target_type": "single", "damage_type": "physical",
                                 "scaling": [{"atk": 1.0}]}],
                    "relics": {"head": {"main": "hp", "subs": {"def_pct": 3, "spd": 2}},
                               "body": {"main": "def_pct", "subs": {}}},
                }],
                "policy": {"mode": "rule_based"},
            },
        }
        stage = {"stage": {"stage_id": "s", "enemies": [
            {"actor_id": "e", "hp": 1e9, "spd": 100, "weakness": ["physical"]}]}}
        eng = CombatEngine.from_compiled(compile_encounter(build, stage),
                                         mode=MODE_EXPECTED, initial_energy_ratio=0.0)
        eng.setup()
        eff = eng.pipeline.effective_stats(eng.state.actors["u"])
        assert math.isclose(eff["hp"], 1705.6, rel_tol=1e-6)
        assert math.isclose(eff["def_"], 851.0, rel_tol=1e-6)
        assert math.isclose(eff["def_pct"], 0.702, rel_tol=1e-6)
        assert math.isclose(eff["spd"], 105.2, rel_tol=1e-6)

    def test_unknown_affix_raises(self):
        """A3：不在词表的词条（错拼）编译期炸，报错带词条名（旧版静默吞）."""
        from hsr_nous.sim.compile.build_compiler import BuildCompiler
        from hsr_nous.sim_schema.actor import StatBlock
        import pytest
        with pytest.raises(ValueError, match="atkk"):
            BuildCompiler().apply_relics(StatBlock(), {"head": {"main": "hp", "subs": {"atkk": 1}}})
        with pytest.raises(ValueError, match="hpp"):
            BuildCompiler().apply_relics(StatBlock(), {"body": {"main": "hpp"}})

    def test_affix_wrong_position_raises(self):
        """A3：用错主副位置的词条编译期炸——def_ 只存在副词条表（主词条无小防御）."""
        from hsr_nous.sim.compile.build_compiler import BuildCompiler
        from hsr_nous.sim_schema.actor import StatBlock
        import pytest
        with pytest.raises(ValueError, match="def_"):
            BuildCompiler().apply_relics(StatBlock(), {"body": {"main": "def_"}})

    def test_effect_res_main_rejected(self):
        """A3：effect_res 主词条拒绝——5★ 数据不存在该主词条（旧硬编码表的编造值已清除）."""
        from hsr_nous.sim.compile.build_compiler import BuildCompiler
        from hsr_nous.sim_schema.actor import StatBlock
        import pytest
        with pytest.raises(ValueError, match="effect_res"):
            BuildCompiler().apply_relics(StatBlock(), {"body": {"main": "effect_res"}})

    def test_affix_values_match_old_subset(self):
        """A3：rulebook 词条值与旧硬编码子集在舍入容差内一致（旧表为 3 位舍入值）."""
        from hsr_nous.sim_schema.rulebook import get_rulebook
        tables = get_rulebook().relic_affixes
        old_main = {"hp": 705.6, "atk": 352.8, "hp_pct": 0.432, "atk_pct": 0.432,
                    "def_pct": 0.54, "spd": 25.032, "crit_rate": 0.324, "crit_dmg": 0.648,
                    "effect_hit": 0.432, "break_effect": 0.648, "energy_regen": 0.194,
                    "heal_bonus": 0.345, "ice_dmg": 0.388, "fire_dmg": 0.388,
                    "thunder_dmg": 0.388, "wind_dmg": 0.388, "physical_dmg": 0.388,
                    "quantum_dmg": 0.388, "imaginary_dmg": 0.388}  # effect_res 系编造已除名
        old_sub = {"hp": 42.34, "atk": 21.17, "def_": 21.17, "hp_pct": 0.0432,
                   "atk_pct": 0.0432, "def_pct": 0.054, "spd": 2.6, "crit_rate": 0.0324,
                   "crit_dmg": 0.0648, "effect_hit": 0.0432, "effect_res": 0.0432,
                   "break_effect": 0.0648}
        for k, v in old_main.items():
            assert math.isclose(tables["main"][k], v, abs_tol=3e-3), f"main.{k}"
        for k, v in old_sub.items():
            assert math.isclose(tables["sub"][k], v, abs_tol=3e-3), f"sub.{k}"
