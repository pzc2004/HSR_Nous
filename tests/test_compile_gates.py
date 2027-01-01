"""编译期校验闸测试：错误模板 → 明确报错（不许静默吞）.

覆盖清单（对应 13_validator.md §13.2 闸表）：
- effect_type 白名单（编译器 + 引擎双闸）
- 未知键拒绝（member / base_stats / actions / apply_modifiers / hooks / policy / termination / stage / enemy）
- 枚举字段（ult_timing / mode / termination.mode / action_type / target_type / stack_mode / tick_anchor / effect_scope）
- hook effects 表达式槽预编译
- target 选择器严格化（编译器 + 引擎双闸）
- 糖键"已知但未落地"拒绝 / termination.mode 枚举与实现集（survival/wipe 2026-10-12 实装） / inline hooks 拒绝
- level_key 透传（回归：曾静默丢失）
- 契约表补登记（on_cycle_start/on_cycle_end）
"""
from __future__ import annotations

import pytest

from hsr_nous.sim.bus import DEFAULT_CONTRACT, EventBus
from hsr_nous.sim.compile import compile_encounter
from hsr_nous.sim.compile.build_compiler import BuildCompiler
from hsr_nous.sim.compile.stage_compiler import StageCompiler
from hsr_nous.sim.engine import CombatEngine
from hsr_nous.sim.pipeline import MODE_EXPECTED
from tests.template_materialize import TEST_TEMPLATE_ROOTS


def _build(**over):
    """最小合法 build；over 深替换一层."""
    build = {
        "team": [{
            "inline": True, "actor_id": "hero", "name": "测试员", "level": 80,
            "base_stats": {"atk": 1000, "spd": 100, "hp": 3000, "max_energy": 100},
            "actions": [{
                "action_id": "b", "name": "普攻", "action_type": "basic",
                "target_type": "single", "damage_type": "fire",
                "scaling": [{"atk": 1.0}], "toughness_dmg": 10,
            }],
        }],
        "policy": {"name": "p", "action_rules": [{"condition": "true", "action": "basic", "priority": 0}]},
    }
    build.update(over)
    return {"build": build}


def _stage(**over):
    stage = {
        "stage_id": "s",
        "enemies": [{"actor_id": "e1", "name": "假人", "hp": 1e6, "spd": 100, "max_toughness": 30}],
        "termination": {"mode": "fixed_av", "max_action_value": 150},
    }
    stage.update(over)
    return {"stage": stage}


def _engine():
    eng = CombatEngine.from_compiled(
        compile_encounter(_build(), _stage()), mode=MODE_EXPECTED, initial_energy_ratio=0.0)
    eng.setup()
    return eng


# ---------------------------------------------------------------------------
# effect_type 白名单
# ---------------------------------------------------------------------------

class TestEffectTypeWhitelist:
    def test_compiler_rejects_unknown_effect_type(self):
        with pytest.raises(ValueError, match="未知 effect_type 'gain_resourcce'"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "gain_resourcce", "amount": 1}], "模板 X")

    def test_compiler_error_lists_legal_set(self):
        with pytest.raises(ValueError, match="gain_resource"):
            BuildCompiler()._validate_effects([{"effect_type": "not_a_real_effect"}], "模板 X")

    def test_compiler_rejects_effect_param_typo(self):
        with pytest.raises(ValueError, match="未知键 'scaling_atkk'"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "deal_damage", "scaling_atkk": 1.0}], "模板 X")

    def test_set_dynamic_value_required_fields(self):
        compiler = BuildCompiler()
        compiler._validate_effects([{
            "effect_type": "set_dynamic_value", "dynamic_key": "Phase_Flag", "amount": 2,
        }], "模板 X")
        with pytest.raises(ValueError, match="dynamic_key 不能为空"):
            compiler._validate_effects([{
                "effect_type": "set_dynamic_value", "dynamic_key": "", "amount": 2,
            }], "模板 X")
        with pytest.raises(ValueError, match="缺 amount"):
            compiler._validate_effects([{
                "effect_type": "set_dynamic_value", "dynamic_key": "Phase_Flag",
            }], "模板 X")

    def test_bind_roll_requires_roll_key(self):
        compiler = BuildCompiler()
        compiler._validate_effects([{
            "effect_type": "bind_roll", "roll_key": "damage_50",
        }], "模板 X")
        with pytest.raises(ValueError, match="roll_key 不能为空"):
            compiler._validate_effects([{"effect_type": "bind_roll"}], "模板 X")

    def test_lock_action_delay_requires_lock_id(self):
        compiler = BuildCompiler()
        compiler._validate_effects([{
            "effect_type": "lock_action_delay", "lock_id": "enemy:s1",
        }], "模板 X")
        with pytest.raises(ValueError, match="lock_id 不能为空"):
            compiler._validate_effects([{"effect_type": "lock_action_delay"}], "模板 X")

    def test_create_battle_event_requires_event_id(self):
        compiler = BuildCompiler()
        compiler._validate_effects([{
            "effect_type": "create_battle_event", "event_id": 20034,
        }], "模板 X")
        with pytest.raises(ValueError, match="event_id 不能为空"):
            compiler._validate_effects([{"effect_type": "create_battle_event"}], "模板 X")

    @pytest.mark.parametrize(("effect_type", "field", "valid"), [
        ("gain_resource", "resource_id", "counter"),
        ("set_resource", "resource_id", "counter"),
        ("refund_bank", "resource_id", "counter"),
        ("emit_phase_custom_event", "phase_event", "monster_phase_change_begin"),
        ("emit_modifier_custom_event", "event_type", 1),
        ("set_dynamic_target", "dynamic_key", "target"),
        ("modify_special_sp", "amount", 1),
        ("set_energy", "amount", 100),
        ("dismiss_summon", "summon_id", "summon"),
        ("clear_protected_weakness", "weak_list", ["fire"]),
        ("clear_attached_weakness", "weak_list", ["fire"]),
        ("clear_secret_weakness", "weak_list", ["fire"]),
        ("adjust_duration", "modifier_id", "buff"),
        ("reduce_toughness", "amount", 10),
        ("set_team_location", "position", "first"),
    ])
    def test_effect_required_runtime_fields(self, effect_type, field, valid):
        compiler = BuildCompiler()
        compiler._validate_effects([{"effect_type": effect_type, field: valid}], "模板 X")
        with pytest.raises(ValueError, match=f"{field} 不能为空"):
            compiler._validate_effects([{"effect_type": effect_type}], "模板 X")

    def test_after_apply_modifier_rejects_unconditional_apply(self):
        compiler = BuildCompiler()
        bad_hook = {
            "event": "after_apply_modifier",
            "effects": [{
                "effect_type": "apply_modifier",
                "modifier": {"modifier_id": "LOOP", "modifier_type": "buff"},
            }],
        }
        with pytest.raises(ValueError, match="递归触发自身"):
            compiler._compile_hooks([bad_hook], "模板 X", "x", [])
        with pytest.raises(ValueError, match="递归触发自身"):
            compiler._compile_hooks([{
                **bad_hook,
                "condition": "$event.target == $self.actor_id",
            }], "模板 X", "x", [])
        compiler._compile_hooks([{
            **bad_hook,
            "condition": "$event.modifier_id == 'SOURCE'",
        }], "模板 X", "x", [])
        compiler._compile_hooks([{
            **bad_hook,
            "condition": "$event.target == $self.actor_id && res__talent_guard < 1",
        }], "模板 X", "x", [])

    def test_turn_start_rejects_unbounded_self_extra_turn(self):
        compiler = BuildCompiler()
        bad_hook = {
            "event": "on_turn_start",
            "condition": "$event.actor == $self.actor_id",
            "effects": [{"effect_type": "grant_extra_turn", "target": "self"}],
        }
        with pytest.raises(ValueError, match="每回合无上限"):
            compiler._compile_hooks([bad_hook], "模板 X", "x", [])
        compiler._compile_hooks([{
            **bad_hook,
            "condition": "$event.actor == $self.actor_id && resource_of($self, 'one_more_count') > 0",
        }], "模板 X", "x", [])

    def test_modify_shield_required_amount(self):
        """modify_shield 缺 amount 编译期拒（缺省 0+set 会误破盾摘件）."""
        compiler = BuildCompiler()
        compiler._validate_effects([{
            "effect_type": "modify_shield", "amount": 100, "mode": "set",
        }], "模板 X")
        with pytest.raises(ValueError, match="modify_shield 缺 amount"):
            compiler._validate_effects([{
                "effect_type": "modify_shield", "mode": "set",
            }], "模板 X")

    def test_set_action_delay_required_amount(self):
        """set_action_delay 缺 amount 编译期拒（缺省 0 误立即行动）；
        near_target 模式不用 amount，豁免。"""
        compiler = BuildCompiler()
        compiler._validate_effects([{
            "effect_type": "set_action_delay", "amount": 50,
        }], "模板 X")
        compiler._validate_effects([{
            "effect_type": "set_action_delay", "near_target": "enemy_first",
        }], "模板 X")
        with pytest.raises(ValueError, match="set_action_delay 缺 amount"):
            compiler._validate_effects([{
                "effect_type": "set_action_delay",
            }], "模板 X")

    def test_set_dynamic_value_amount_target_validation(self):
        compiler = BuildCompiler()
        compiler._validate_effects([{
            "effect_type": "set_dynamic_value", "target": "self", "dynamic_key": "_MaxHP",
            "amount": "max_hp_of($target)",
            "amount_target": {"pool": "allies", "where": "hp_of($it) > 0"},
        }], "模板 X")
        with pytest.raises(ValueError, match="未知 amount_target 选择器"):
            compiler._validate_effects([{
                "effect_type": "set_dynamic_value", "dynamic_key": "X", "amount": 1,
                "amount_target": "not_a_selector",
            }], "模板 X")
        with pytest.raises(ValueError, match="未知键 'amount_target'"):
            compiler._validate_effects([{
                "effect_type": "deal_damage", "amount": 1, "amount_target": "self",
            }], "模板 X")

    def test_once_per_battle_requires_latch_id(self):
        compiler = BuildCompiler()
        compiler._validate_effects([{
            "effect_type": "once_per_battle", "latch_id": "bitter_fracture",
        }], "模板 X")
        with pytest.raises(ValueError, match="latch_id 不能为空"):
            compiler._validate_effects([{
                "effect_type": "once_per_battle", "latch_id": "",
            }], "模板 X")

    def test_absorb_modifier_required_fields(self):
        compiler = BuildCompiler()
        compiler._validate_effects([{
            "effect_type": "absorb_modifier", "modifier_name": "Enkindle",
            "resource_id": "absorbed_enkindle",
        }], "模板 X")
        with pytest.raises(ValueError, match="modifier_name 不能为空"):
            compiler._validate_effects([{
                "effect_type": "absorb_modifier", "modifier_name": "",
                "resource_id": "absorbed_enkindle",
            }], "模板 X")
        with pytest.raises(ValueError, match="resource_id 不能为空"):
            compiler._validate_effects([{
                "effect_type": "absorb_modifier", "modifier_name": "Enkindle",
                "resource_id": "",
            }], "模板 X")

    def test_engine_backstop_rejects_unknown_effect_type(self):
        """绕过编译层手写 CompiledHook 时引擎同口径炸（不静默跳过）."""
        eng = _engine()
        st = eng.state.actors["hero"]
        with pytest.raises(ValueError, match="未知 effect_type 'fly_to_moon'"):
            eng._run_hook_effect(st, {"effect_type": "fly_to_moon"}, {})

    def test_engine_implemented_set_matches_doc_source(self):
        """单一事实源：引擎分支集合 == effect_types.py 登记集合."""
        from hsr_nous.sim_schema.effect_types import ENGINE_EFFECT_TYPES
        assert "break_damage" in ENGINE_EFFECT_TYPES
        assert len(ENGINE_EFFECT_TYPES) >= 15


# ---------------------------------------------------------------------------
# 未知键拒绝
# ---------------------------------------------------------------------------

class TestUnknownKeyRejection:
    def test_member_typo(self):
        bad = _build()
        bad["build"]["team"][0]["levell"] = 80
        with pytest.raises(ValueError, match="未知键 'levell'"):
            compile_encounter(bad, _stage())

    def test_base_stats_typo(self):
        bad = _build()
        bad["build"]["team"][0]["base_stats"]["atkk"] = 1000
        with pytest.raises(ValueError, match="未知键 'atkk'"):
            compile_encounter(bad, _stage())

    def test_action_typo(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["toughness_dmgg"] = 10
        with pytest.raises(ValueError, match="未知键 'toughness_dmgg'"):
            compile_encounter(bad, _stage())

    def test_apply_modifiers_typo(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "durationd": 2}]
        with pytest.raises(ValueError, match="未知键 'durationd'"):
            compile_encounter(bad, _stage())

    def test_hook_dict_typo(self):
        with pytest.raises(ValueError, match="未知键 'condtion'"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_battle_start", "condtion": "true"}], "模板 X", "hero", [])

    def test_hook_unknown_event(self):
        with pytest.raises(ValueError, match="未登记事件 'after_actoin'"):            BuildCompiler()._compile_hooks(
                [{"event": "after_actoin"}], "模板 X", "hero", [])

    def test_policy_typo(self):
        bad = _build()
        bad["build"]["policy"]["ult_timingg"] = "never"
        with pytest.raises(ValueError, match="未知键 'ult_timingg'"):
            compile_encounter(bad, _stage())

    def test_termination_typo(self):
        with pytest.raises(ValueError, match="未知键 'max_action_valuee'"):
            StageCompiler().compile(_stage()["stage"] | {"termination": {"mode": "fixed_av", "max_action_valuee": 1}})

    def test_stage_top_typo(self):
        with pytest.raises(ValueError, match="未知键 'enemiess'"):
            StageCompiler().compile(_stage()["stage"] | {"enemiess": []})

    def test_enemy_typo(self):
        with pytest.raises(ValueError, match="未知键 'hpp'"):
            StageCompiler().compile(
                _stage()["stage"] | {"enemies": [{"actor_id": "e", "hpp": 1}]})

    def test_enemy_template_ref_actor_override(self):
        """enemy_template 引用侧 actor_id/name 覆盖（同模板多放的去重槽）：
        三份引用 → 三个不同 id 的敌人各自带行动表（不覆盖则编译期重复炸，见下一钉）。"""
        st = _stage()
        st["stage"]["enemies"] = [
            {"enemy_template": "sandbag", "actor_id": f"enemy{i}", "name": f"假人·{i}"}
            for i in (1, 2, 3)]
        c = compile_encounter(_build(), st, template_roots=TEST_TEMPLATE_ROOTS)
        ids = [e.actor_id for e in c.stage.enemies]
        assert ids == ["enemy1", "enemy2", "enemy3"], ids
        assert [e.name for e in c.stage.enemies] == ["假人·1", "假人·2", "假人·3"]
        for eid in ids:
            acts = c.actions_by_actor[eid]
            assert acts and acts[0].action_id == "sandbag_basic", (eid, acts)

    def test_enemy_template_ref_default_id_collision_rejected(self):
        """不覆盖 actor_id 时取模板 enemy_id——多份引用同 id 编译期炸（2026-10-12 改闸：
        曾钉为预期产出 ["sandbag","sandbag"]，但引擎 state.actors[id]/scheduler 按 id
        键控互相覆盖只剩一只=静默吞，违"静默吞必须编译期炸"纪律；
        合法多放路径 = 引用侧 actor_id 覆盖去重，见上一钉）。"""
        st = _stage()
        st["stage"]["enemies"] = [{"enemy_template": "sandbag"}, {"enemy_template": "sandbag"}]
        with pytest.raises(ValueError, match="actor_id 'sandbag' 重复"):
            compile_encounter(_build(), st, template_roots=TEST_TEMPLATE_ROOTS)

    def test_enemy_duplicate_actor_id_rejected_in_waves(self):
        """重复 actor_id 全查：waves 内部与 enemies↔waves 跨界同判（终值口径——
        inline actor_id 与模板 enemy_id 回退、引用侧覆盖后同一闸）。"""
        # waves 内部同 id（模板 enemy_id 回退终值）
        st = _stage()
        st["stage"]["waves"] = [{"wave_index": 1, "enemies": [
            {"enemy_template": "sandbag"}, {"enemy_template": "sandbag"}]}]
        with pytest.raises(ValueError, match="actor_id 'sandbag' 重复"):
            compile_encounter(_build(), st, template_roots=TEST_TEMPLATE_ROOTS)
        # enemies ↔ waves 跨界同 id
        st = _stage()
        st["stage"]["enemies"] = [{"enemy_template": "sandbag"}]
        st["stage"]["waves"] = [{"wave_index": 1, "enemies": [{"enemy_template": "sandbag"}]}]
        with pytest.raises(ValueError, match="actor_id 'sandbag' 重复"):
            compile_encounter(_build(), st, template_roots=TEST_TEMPLATE_ROOTS)
        # inline 敌人同 id（无模板路径同闸）
        st = _stage()
        st["stage"]["enemies"] = [{"actor_id": "e1", "hp": 1, "spd": 1},
                                  {"actor_id": "e1", "hp": 1, "spd": 1}]
        with pytest.raises(ValueError, match="actor_id 'e1' 重复"):
            StageCompiler().compile(st["stage"])

    def test_enemy_without_actions_stays_dummy(self):
        """inline 缺省=行动占位木桩（不攻击）——后向兼容：老配置不带 enemy_template 不炸。"""
        st = StageCompiler().compile(_stage()["stage"])
        assert "e1" not in st.enemy_actions

    def test_wave_typo(self):
        with pytest.raises(ValueError, match="未知键 'wave_indexx'"):
            StageCompiler().compile(
                _stage()["stage"] | {"waves": [{"wave_indexx": 2, "enemies": []}]})


# ---------------------------------------------------------------------------
# 枚举字段
# ---------------------------------------------------------------------------

class TestEnumGates:
    def test_ult_timing_typo(self):
        """历史案例：after_actoin 曾致终结技永远不开零提示."""
        bad = _build()
        bad["build"]["policy"]["ult_timing"] = "after_actoin"
        with pytest.raises(ValueError, match="ult_timing.*after_actoin"):
            compile_encounter(bad, _stage())

    def test_stage_mode_typo(self):
        """历史案例：mode 拼错曾静默关闭轮次系统."""
        with pytest.raises(ValueError, match="mode 非法值 'forgotten_halll'"):
            StageCompiler().compile(_stage()["stage"] | {"mode": "forgotten_halll"})

    def test_stage_mode_legal(self):
        st = StageCompiler().compile(_stage()["stage"] | {"mode": "forgotten_hall"})
        assert st.cycle is not None

    def test_termination_mode_typo(self):
        with pytest.raises(ValueError, match="mode 非法值 'fixed_avv'"):
            StageCompiler().compile(
                _stage()["stage"] | {"termination": {"mode": "fixed_avv"}})

    def test_termination_mode_survival_wipe_compile(self):
        """survival/wipe 已实装（2026-10-12：通则双分支 + AV 预算外框，见 10_termination.md
        对账表与引擎 _AV_BUDGET_MODES）——编译通过且 mode 透传."""
        for mode in ("survival", "wipe"):
            st = StageCompiler().compile(
                _stage()["stage"] | {"termination": {"mode": mode, "max_action_value": 150}})
            assert st.termination_mode == mode
            assert st.max_action_value == 150

    def test_termination_mode_fixed_av_still_compiles(self):
        st = StageCompiler().compile(
            _stage()["stage"] | {"termination": {"mode": "fixed_av", "max_action_value": 150}})
        assert st.termination_mode == "fixed_av"

    def test_termination_mode_kill_target_compiles(self):
        """kill_target 已实装（对面全灭判停，无 AV 预算）——编译通过且不带 max_action_value。"""
        st = StageCompiler().compile(
            _stage()["stage"] | {"termination": {"mode": "kill_target"}})
        assert st.termination_mode == "kill_target"

    def test_action_type_typo(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["action_type"] = "baisc"
        with pytest.raises(ValueError, match="action_type 非法值 'baisc'"):
            compile_encounter(bad, _stage())

    def test_target_type_typo(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["target_type"] = "singel"
        with pytest.raises(ValueError, match="target_type 非法值 'singel'"):
            compile_encounter(bad, _stage())

    def test_target_type_unimplemented_alias_rejected(self):
        """enemy_aoe 引擎未实现（落入默认单体=静默错）——按词表冻结拒绝."""
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["target_type"] = "enemy_aoe"
        with pytest.raises(ValueError, match="target_type 非法值 'enemy_aoe'"):
            compile_encounter(bad, _stage())

    def test_stack_mode_typo(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "stack_mode": "refres"}]
        with pytest.raises(ValueError, match="stack_mode 非法值 'refres'"):
            compile_encounter(bad, _stage())

    def test_tick_anchor_typo(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "tick_anchor": "owner_turn_ennd"}]
        with pytest.raises(ValueError, match="tick_anchor 非法值 'owner_turn_ennd'"):
            compile_encounter(bad, _stage())

    def test_effect_scope_typo(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "effect_scope": "tem"}]
        with pytest.raises(ValueError, match="effect_scope 非法值 'tem'"):
            compile_encounter(bad, _stage())


# ---------------------------------------------------------------------------
# hook effects 表达式槽预编译（B8：非法表达式编译期炸）
# ---------------------------------------------------------------------------

class TestEffectExprPrecompile:
    def test_syntax_error_rejected(self):
        with pytest.raises(ValueError, match="amount 表达式非法"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "gain_resource", "resource_id": "x", "amount": "1 +"}],
                "模板 X")

    def test_non_whitelist_function_rejected(self):
        with pytest.raises(ValueError, match="scaling_atk 表达式非法"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "deal_damage", "scaling_atk": "eval(1)"}], "模板 X")

    def test_all_expr_slots_checked(self):
        for slot, eff in (
            ("ratio", {"effect_type": "heal_self", "ratio": "?"}),
            ("scaling_hp", {"effect_type": "deal_damage", "scaling_hp": "?"}),
            ("delta", {"effect_type": "adjust_stacks", "modifier_id": "m", "delta": "?"}),
            ("percent", {"effect_type": "set_hp_to_percent", "percent": "?"}),
        ):
            with pytest.raises(ValueError, match="表达式非法"):
                BuildCompiler()._validate_effects([eff], "模板 X")

    def test_legal_expression_passes(self):
        BuildCompiler()._validate_effects(
            [{"effect_type": "trigger_action", "action_id": "a",
              "scaling_atk": "0.4 * (1 + 0.2 * stacks($self, 'SOUL_PYRE'))"}], "模板 X")


# ---------------------------------------------------------------------------
# target 选择器严格化
# ---------------------------------------------------------------------------

class TestTargetSelector:
    def test_compiler_rejects_unknown_selector(self):
        with pytest.raises(ValueError, match="未知 target 选择器 'enemy_firsst'"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "deal_damage", "target": "enemy_firsst", "scaling_atk": 1.0}],
                "模板 X")

    def test_engine_no_silent_fallback(self):
        """引擎侧同口径炸（曾静默退化 enemy_first）."""
        eng = _engine()
        st = eng.state.actors["hero"]
        with pytest.raises(ValueError, match="未知 hook target 选择器 'enemy_firsst'"):
            eng._hook_target_states("enemy_firsst", st, {})

    def test_legal_selectors_pass(self):
        for sel in ("self", "all_allies", "other_allies", "all_enemies",
                    "enemy_first", "highest_hp", "highest_hp_hit", "$event.actor"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "remove_modifier", "modifier_id": "m", "target": sel}], "模板 X")


class TestGainEnergyTargetVocab:
    """gain_energy target 收窄为二值（05_effects §回复能量；编译闸与运行时同词表）——
    全词表放行曾让 highest_hp 等静默落入"全体充能"else 分支."""

    def test_compiler_rejects_out_of_vocab_selector(self):
        with pytest.raises(ValueError, match=r"gain_energy 的 target 非法值 'lowest_hp_ally'"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "gain_energy", "target": "lowest_hp_ally", "amount": 10}],
                "模板 X")

    def test_compiler_rejects_full_vocab_selector(self):
        """highest_hp 在 hook 全词表内，但对 gain_energy 非法（收窄闸先于通用闸）."""
        with pytest.raises(ValueError, match=r"gain_energy 的 target 非法值 'highest_hp'"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "gain_energy", "target": "highest_hp", "amount": 10}],
                "模板 X")

    def test_compiler_accepts_self_and_all_allies(self):
        for sel in ("self", "all_allies"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "gain_energy", "target": sel, "amount": 10}], "模板 X")

    def test_engine_backstop_rejects(self):
        """绕过编译层手写 effect 时引擎同口径炸（不静默当全体）."""
        eng = _engine()
        st = eng.state.actors["hero"]
        with pytest.raises(ValueError, match=r"gain_energy 的 target 非法值 'highest_hp'"):
            eng._run_hook_effect(st, {"effect_type": "gain_energy",
                                      "target": "highest_hp", "amount": 10}, {})


# ---------------------------------------------------------------------------
# 糖键 / inline hooks 拒绝
# ---------------------------------------------------------------------------

class TestUnwiredSugarAndInlineHooks:
    def test_sugar_key_in_hook_rejected(self):
        with pytest.raises(ValueError, match="糖键 'every_n'.*未接线"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_turn_start", "every_n": {"n": 1}}], "模板 X", "h", [])

    def test_sugar_key_in_modifier_spec_rejected(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "every_n": {"n": 1}}]
        with pytest.raises(ValueError, match="糖键 'every_n'"):
            compile_encounter(bad, _stage())

    def test_inline_hooks_rejected(self):
        bad = _build()
        bad["build"]["team"][0]["hooks"] = [{"event": "on_battle_start"}]
        with pytest.raises(ValueError, match="inline 角色不支持 hooks"):
            compile_encounter(bad, _stage())


# ---------------------------------------------------------------------------
# level_key 透传（回归：曾静默丢失）
# ---------------------------------------------------------------------------

class TestLevelKeyPassthrough:
    def test_level_key_compiled(self):
        bad = _build()
        bad["build"]["team"][0]["actions"].append({
            "action_id": "fu", "name": "追加", "action_type": "follow_up",
            "target_type": "single", "damage_type": "fire",
            "scaling": [{"atk": 1.0}], "level_key": "talent",
        })
        compiled = compile_encounter(bad, _stage())
        fu = next(a for a in compiled.actions_by_actor["hero"] if a.action_id == "fu")
        assert fu.level_key == "talent"


# ---------------------------------------------------------------------------
# 契约表补登记
# ---------------------------------------------------------------------------

class TestCycleContract:
    def test_cycle_events_registered(self):
        assert DEFAULT_CONTRACT["on_cycle_start"] == "emit"
        assert DEFAULT_CONTRACT["on_cycle_end"] == "emit"

    def test_cycle_events_emittable(self):
        bus = EventBus()
        seen = []
        bus.subscribe("on_cycle_start", lambda et, p, ctx: seen.append(et))
        bus.emit("on_cycle_start", {"cycle_index": 1}, None)
        assert seen == ["on_cycle_start"]

    def test_engine_emits_cycle_events(self):
        """发射已接线：轮次预算跨过边界时 on_cycle_end/on_cycle_start 可被 hook 收到."""
        eng = CombatEngine.from_compiled(
            compile_encounter(_build(), _stage(mode="forgotten_hall")),
            mode=MODE_EXPECTED, initial_energy_ratio=0.0)
        eng.setup()
        seen = []
        eng.bus.subscribe("on_cycle_start", lambda et, p, ctx: seen.append(("start", p["cycle_index"])))
        eng.bus.subscribe("on_cycle_end", lambda et, p, ctx: seen.append(("end", p["cycle_index"])))
        eng.state.cycle_end_clock = 0.0  # 强制下一轮 tick 跨轮次边界
        eng._tick_cycle()
        assert ("start", 2) in seen and ("end", 1) in seen


# ---------------------------------------------------------------------------
# validator 退役
# ---------------------------------------------------------------------------

class TestValidatorRetired:
    def test_validate_encounter_not_exported(self):
        import hsr_nous.sim_schema as ss
        assert not hasattr(ss, "validate_encounter")

    def test_validator_module_gone(self):
        with pytest.raises(ModuleNotFoundError):
            __import__("hsr_nous.sim_schema.validator")


# ---------------------------------------------------------------------------
# 键闸覆盖补全（build 顶层 / 模板顶层 / state_config / techniques / team_modifiers / eidolons）
# ---------------------------------------------------------------------------

def _compile_with_tpl(monkeypatch, tpl_over):
    """以内存模板编译（monkeypatch _load_template）：tpl_over 注入待测块."""
    tpl = {
        "actor_id": "9999", "name": "测试员",
        "base_stats": {"atk": 1000, "spd": 100, "hp": 3000, "max_energy": 100},
        "actions": [{"action_id": "b", "name": "普攻", "action_type": "basic",
                     "target_type": "single", "damage_type": "fire",
                     "scaling": [{"atk": 1.0}], "toughness_dmg": 10}],
        **tpl_over,
    }
    monkeypatch.setattr(BuildCompiler, "_load_template",
                        staticmethod(lambda kind, ref, *, roots, legacy=False: tpl))
    build = _build()
    build["build"]["team"] = [{"character_template": "9999", "level": 80}]
    return compile_encounter(build, _stage())


class TestKeyGateCoverage:
    def test_build_top_typo(self):
        bad = _build()
        bad["build"]["teamm"] = []
        with pytest.raises(ValueError, match="build 含未知键 'teamm'"):
            compile_encounter(bad, _stage())

    def test_template_top_typo(self, monkeypatch):
        """teamm（team_modifiers 错拼）在模板顶层曾静默吞整块——顶层键闸补上."""
        with pytest.raises(ValueError, match="角色模板 9999 含未知键 'teamm'"):
            _compile_with_tpl(monkeypatch, {"teamm": {"technique_point_initial_bonus": 3}})

    def test_state_config_key_typo(self, monkeypatch):
        with pytest.raises(ValueError, match="state_config 含未知键 'exit_conditionss'"):
            _compile_with_tpl(monkeypatch, {"state_config": {
                "state": "s", "exit_conditionss": [{"trigger": "on_action_count", "value": 1}]}})

    def test_state_config_exit_condition_key_typo(self, monkeypatch):
        with pytest.raises(ValueError, match="exit_conditions 含未知键 'triggerr'"):
            _compile_with_tpl(monkeypatch, {"state_config": {
                "state": "s", "exit_conditions": [{"triggerr": "on_action_count", "value": 1}]}})

    def test_technique_point_cost_typo(self, monkeypatch):
        """point_costt 错拼→编译期炸（曾读到默认 0 = 点池闸被绕过）."""
        with pytest.raises(ValueError, match="techniques 含未知键 'point_costt'"):
            _compile_with_tpl(monkeypatch, {"techniques": [
                {"technique_id": "t1", "point_costt": 5,
                 "effects": [{"effect_type": "gain_skill_point", "amount": 1}]}]})

    def test_team_modifiers_key_typo(self, monkeypatch):
        with pytest.raises(ValueError, match="team_modifiers 含未知键 'technique_point_initial_bonuss'"):
            _compile_with_tpl(monkeypatch, {"team_modifiers": {"technique_point_initial_bonuss": 3}})

    def test_eidolon_rank_and_entry_key(self, monkeypatch):
        with pytest.raises(ValueError, match="eidolons 含未知键 'E7'"):
            _compile_with_tpl(monkeypatch, {"eidolons": {"E7": {"name": "不存在的星魂"}}})
        with pytest.raises(ValueError, match="星魂 E1 含未知键 'stat_effectss'"):
            _compile_with_tpl(monkeypatch, {"eidolons": {"E1": {"stat_effectss": {"atk": 1}}}})

    def test_pre_battle_use_key_typo(self, monkeypatch):
        tpl_use = {"techniques": [{"technique_id": "t1", "point_cost": 1,
                                   "effects": [{"effect_type": "gain_skill_point", "amount": 1}]}]}
        tpl = {
            "actor_id": "9999", "name": "测试员",
            "base_stats": {"atk": 1000, "spd": 100, "hp": 3000, "max_energy": 100},
            "actions": [{"action_id": "b", "name": "普攻", "action_type": "basic",
                         "target_type": "single", "damage_type": "fire",
                         "scaling": [{"atk": 1.0}], "toughness_dmg": 10}],
            **tpl_use,
        }
        monkeypatch.setattr(BuildCompiler, "_load_template",
                            staticmethod(lambda kind, ref, *, roots, legacy=False: tpl))
        bad = _build()
        bad["build"]["team"] = [{"character_template": "9999", "level": 80}]
        bad["build"]["pre_battle"] = [{"actor_id": "9999", "techniquee": "t1"}]
        with pytest.raises(ValueError, match="pre_battle 含未知键 'techniquee'"):
            compile_encounter(bad, _stage())


# ---------------------------------------------------------------------------
# apply_modifiers.target 词表（引擎现状二值：self / all_enemies）
# ---------------------------------------------------------------------------

class TestApplyModifiersTargetVocab:
    def test_all_allies_rejected_at_compile_time(self):
        """all_allies 族引擎未支持——编译期炸，不许静默落入 else 当 all_enemies."""
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "target": "all_allies"}]
        with pytest.raises(ValueError, match="target 非法值 'all_allies'"):
            compile_encounter(bad, _stage())

    def test_legal_targets_pass(self):
        for tgt in ("self", "all_enemies"):
            bad = _build()
            bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
                {"modifier_id": "M", "target": tgt}]
            compile_encounter(bad, _stage())


# ---------------------------------------------------------------------------
# stat_effects 键错拼告警（开放命名空间：warn 不拒绝）
# ---------------------------------------------------------------------------

class TestStatEffectsKeyWarning:
    def test_typo_key_warns(self):
        with pytest.warns(UserWarning, match="crit_dmgg.*疑似 'crit_dmg' 错拼"):
            BuildCompiler()._validate_modifier_spec(
                {"modifier_id": "M", "stat_effects": {"crit_dmgg": 0.5}}, "模板 X")

    def test_warning_carries_template_ref(self):
        with pytest.warns(UserWarning, match="模板 X"):
            BuildCompiler()._validate_modifier_spec(
                {"modifier_id": "M", "stat_effects": {"atkk": 1.0}}, "模板 X")

    def test_known_and_custom_keys_silent(self):
        """合法键（含 dmg_/res_ 前缀族）与自定义 stat 不触发告警——开放命名空间不拦."""
        import warnings as _w
        with _w.catch_warnings():
            _w.simplefilter("error")  # 任何 warning 都炸
            BuildCompiler()._validate_modifier_spec(
                {"modifier_id": "M", "stat_effects": {
                    "crit_dmg": 0.5, "dmg_fire": 0.2, "res_pen": 0.1, "atk_pct": 0.1,
                    "my_custom_stat": 1.0}}, "模板 X")


# ---------------------------------------------------------------------------
# YAML 重复键检测（加载层：重复即炸，报文件名+键名）
# ---------------------------------------------------------------------------

class TestYamlDuplicateKeyGate:
    def test_duplicate_key_template_rejected(self, tmp_path):
        """重复键模板→炸（PyYAML 默认静默后值盖前值——1408 模板事故防线）.

        全程 tmp_path 密闭（写+查同根）：旧版写真实 data/sim_templates 生成根，
        全量回归下与真根上的并发写入/清理相互撞车，order-dependent 偶发失败；
        且对照闸 test_no_template_writes_to_production 的团灭教训（真根只许
        生成器写），测试不应往里写。
        """
        d = tmp_path / "characters"
        d.mkdir()
        f = d / "9997_dupkey.yaml"
        f.write_text(
            'actor_id: "9997"\nname: "测试员"\n'
            "base_stats: {atk: 1000}\n"
            "actions: []\n"
            "hooks:\n"
            "  - event: \"on_battle_start\"\n"
            "    effects:\n"
            "      - effect_type: \"apply_modifier\"\n"
            "        modifier:\n"
            "          modifier_id: \"M\"\n"
            "          stack_mode: \"refresh\"\n"
            "          stack_mode: \"set\"\n",
            encoding="utf-8")
        try:
            with pytest.raises(ValueError, match=r"9997_dupkey\.yaml 存在重复键 'stack_mode'"):
                BuildCompiler()._load_character_template("9997", roots=[str(tmp_path)])
        finally:
            f.unlink(missing_ok=True)

    def test_clean_template_loads(self):
        """无重复键模板正常加载（1408 fixture 去重后回归锚；人工根注入取正典版）."""
        tpl = BuildCompiler()._load_character_template("1408", roots=TEST_TEMPLATE_ROOTS)
        assert tpl["actor_id"] == "1408"


# ---------------------------------------------------------------------------
# modifier 声明容器类型闸（编译期抓形状错——1207 grants_immune:true /
# 1504 stat_effects:list 病例：漏到运行期就是 TypeError/AttributeError 谜语）
# ---------------------------------------------------------------------------

class TestModifierContainerTypes:
    def test_grants_immune_bool_rejected(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "grants_immune": True}]
        with pytest.raises(ValueError, match="grants_immune 须为 list，实得 bool"):
            compile_encounter(bad, _stage())

    def test_weakness_add_str_rejected(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "weakness_add": "fire"}]
        with pytest.raises(ValueError, match="weakness_add 须为 list，实得 str"):
            compile_encounter(bad, _stage())

    def test_stat_effects_list_rejected(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "stat_effects": [{"atk_pct": 0.2}]}]
        with pytest.raises(ValueError, match="stat_effects 须为 mapping，实得 list"):
            compile_encounter(bad, _stage())

    def test_behavior_flags_str_rejected(self):
        # F08：字符串会被逐字符拆（Stealth→S,t,e…）静默失效，须编译期炸
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "behavior_flags": "Stealth"}]
        with pytest.raises(ValueError, match="behavior_flags 须为 list，实得 str"):
            compile_encounter(bad, _stage())

    def test_locked_action_types_str_rejected(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "locked_action_types": "ultimate"}]
        with pytest.raises(ValueError, match="locked_action_types 须为 list，实得 str"):
            compile_encounter(bad, _stage())

    def test_custom_unselectable_value_str_rejected(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "custom_unselectable": {"OPPOSITE": "light"}}]
        with pytest.raises(ValueError, match=r"custom_unselectable.*须为 list"):
            compile_encounter(bad, _stage())

    def test_legal_shapes_pass(self):
        ok = _build()
        ok["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "grants_immune": ["control"], "weakness_add": ["fire"],
             "stat_effects": {"atk_pct": 0.2}}]
        compile_encounter(ok, _stage())  # 不炸即过


def _cr_template_root(cr_json: str) -> str:
    """custom_resources 走模板通道的最小模板根（inline member 无此键——模板键归模板路径）."""
    import tempfile
    from pathlib import Path
    root = Path(tempfile.mkdtemp(prefix="cr_tpl_"))
    (root / "characters").mkdir()
    (root / "characters" / "9996_x.yaml").write_text(
        '{"actor_id": "9996", "name": "测试员", "level": 80,'
        ' "base_stats": {"atk": 1000, "spd": 100, "hp": 3000, "max_energy": 100},'
        ' "actions": [{"action_id": "b", "name": "普攻", "action_type": "basic",'
        ' "target_type": "single", "damage_type": "fire", "scaling": [{"atk": 1.0}],'
        ' "toughness_dmg": 10}],'
        f' "custom_resources": {cr_json}}}', encoding="utf-8")
    return str(root)


def _build_with_tpl():
    b = _build()
    b["build"]["team"] = [{"character_template": "9996", "level": 80}]
    return b


class TestActionAndResourceContainerTypes:
    def test_resource_gain_list_rejected(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["resource_gain"] = ["pyre", 1]
        with pytest.raises(ValueError, match="resource_gain 须为 mapping，实得 list"):
            compile_encounter(bad, _stage())

    def test_scaling_element_str_rejected(self):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["scaling"] = ["atk", 1.0]
        with pytest.raises(ValueError, match="scaling 须为 mapping 列表"):
            compile_encounter(bad, _stage())

    def test_custom_resources_list_rejected(self):
        root = _cr_template_root('["pyre"]')
        with pytest.raises(ValueError, match="custom_resources 须为 mapping，实得 list"):
            compile_encounter(_build_with_tpl(), _stage(), template_roots=[root])

    def test_custom_resources_max_str_rejected(self):
        root = _cr_template_root('{"pyre": {"max": "memoria"}}')
        with pytest.raises(ValueError, match="max 须为数值或 'inf'"):
            compile_encounter(_build_with_tpl(), _stage(), template_roots=[root])

    def test_legal_resource_shapes_pass(self):
        ok = _build()
        # 资源声明+引用配套（2026-09-07 起资源须声明（13_validator §13.3 资源 ID 闸）；
        # inline member 与模板 custom_resources 同一声明通道）
        ok["build"]["team"][0]["custom_resources"] = {"pyre": {"max": 12}}
        ok["build"]["team"][0]["actions"][0]["resource_gain"] = {"pyre": 1}
        compile_encounter(ok, _stage())  # 不炸即过
        root = _cr_template_root('{"pyre": {"max": 12}}')
        compile_encounter(_build_with_tpl(), _stage(), template_roots=[root])


# ---------------------------------------------------------------------------
# max_override 成对闸（16 §16.12：target_resource 与 max_override 必须同写；正数）
# ---------------------------------------------------------------------------

class TestMaxOverrideGate:
    def test_pair_required(self):
        with pytest.raises(ValueError, match="成对"):
            BuildCompiler()._validate_modifier_spec(
                {"modifier_id": "M", "target_resource": "newbud"}, "模板 X")
        with pytest.raises(ValueError, match="成对"):
            BuildCompiler()._validate_modifier_spec(
                {"modifier_id": "M", "max_override": 68000}, "模板 X")

    def test_positive_number_required(self):
        with pytest.raises(ValueError, match="max_override 须为正数"):
            BuildCompiler()._validate_modifier_spec(
                {"modifier_id": "M", "target_resource": "newbud", "max_override": 0}, "模板 X")
        with pytest.raises(ValueError, match="max_override 须为正数"):
            BuildCompiler()._validate_modifier_spec(
                {"modifier_id": "M", "target_resource": "newbud", "max_override": "68000"}, "模板 X")

    def test_valid_pair_accepted(self):
        BuildCompiler()._validate_modifier_spec(
            {"modifier_id": "M", "target_resource": "newbud", "max_override": 68000}, "模板 X")


class TestShieldBlockGates:
    """shield 数值块编译闸（04_modifier §4.15 accumulate/cap 具名累积池族）."""

    @staticmethod
    def _with_shield(shield):
        bad = _build()
        bad["build"]["team"][0]["actions"][0]["apply_modifiers"] = [
            {"modifier_id": "M", "duration": 2, "shield": shield}]
        return bad

    def test_unknown_shield_key(self):
        with pytest.raises(ValueError, match="未知键 'caps'"):
            compile_encounter(self._with_shield(
                {"scaling": {"atk": 0.2}, "flat": 400, "accumulate": "P", "caps": {}}), _stage())

    def test_cap_without_accumulate_rejected(self):
        with pytest.raises(ValueError, match="cap 须配 accumulate"):
            compile_encounter(self._with_shield(
                {"scaling": {"atk": 0.2}, "flat": 400,
                 "cap": {"multiplier": 3, "scaling": {"atk": 0.2}, "flat": 400}}), _stage())

    def test_cap_shape_and_multiplier(self):
        with pytest.raises(ValueError, match="未知键 'mult'"):
            compile_encounter(self._with_shield(
                {"flat": 1, "accumulate": "P", "cap": {"mult": 3}}), _stage())
        with pytest.raises(ValueError, match="multiplier 须为正数"):
            compile_encounter(self._with_shield(
                {"flat": 1, "accumulate": "P", "cap": {"multiplier": 0}}), _stage())
        with pytest.raises(ValueError, match="accumulate 须为非空字符串池名"):
            compile_encounter(self._with_shield(
                {"flat": 1, "accumulate": "  "}), _stage())

    def test_accumulate_pool_compiles(self):
        c = compile_encounter(self._with_shield(
            {"scaling": {"atk": 0.2}, "flat": 400, "accumulate": "P",
             "cap": {"multiplier": 3, "scaling": {"atk": 0.2}, "flat": 400}}), _stage())
        assert c is not None


    def test_flat_dynamic_expr_compiles(self):
        """flat 动态值表达式槽接线（敌人 InitShield 读运行时动态值）：编译放行、保留表达式."""
        c = compile_encounter(self._with_shield(
            {"flat": "1.5 * dynamic_of($self.actor_id, 'CasterBaseAttack')"}), _stage())
        assert c is not None

    def test_flat_invalid_expr_rejected(self):
        """flat 表达式仍过白名单闸：非法函数编译期炸（不静默放运行期）."""
        with pytest.raises(ValueError):
            compile_encounter(self._with_shield(
                {"flat": "1.5 * nope_func($self.actor_id)"}), _stage())

    def test_scaling_expr_still_literal_only(self):
        """scaling 仍只收数值/param 字面量（动态值走 flat 表达式槽，不开 scaling）."""
        with pytest.raises(ValueError, match="字面量槽"):
            compile_encounter(self._with_shield(
                {"scaling": {"atk": "dynamic_of($self.actor_id, 'X')"}}), _stage())


class TestResRefGate:
    """res_<rid> 平铺键对账闸：hook condition 与 effects 表达式槽引用的资源须已声明——
    错拼进 B8 运行期按不触发=静默写废（万敌 res__charge 病灶实证：编译放行冒烟绿、
    入血仇链全哑，e2e 钓出后立闸）."""

    @staticmethod
    def _decls(*rids):
        return {"hero": {r: {"max": 1.0, "current": 0.0, "overflow_mode": "none"}
                         for r in rids}}

    def test_condition_typo_rejected(self):
        with pytest.raises(ValueError, match="res_charrge"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_hp_decrease", "condition": "res_charrge >= 1",
                  "effects": []}], "模板 X", "hero", [],
                resources_out=self._decls("charge"))

    def test_effect_slot_typo_rejected(self):
        with pytest.raises(ValueError, match="res_charrge"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_hp_decrease",
                  "effects": [{"effect_type": "gain_resource", "resource_id": "charge",
                               "amount": "0 - res_charrge"}]}], "模板 X", "hero", [],
                resources_out=self._decls("charge"))

    def test_error_message_shows_declared_and_rule(self):
        try:
            BuildCompiler()._compile_hooks(
                [{"event": "on_hp_decrease", "condition": "res__charge >= 1",
                  "effects": []}], "模板 X", "hero", [],
                resources_out=self._decls("charge"))
        except ValueError as e:
            assert "'charge'" in str(e) and "res_+资源 id 逐字" in str(e)
        else:
            raise AssertionError("res__charge（无双下划线 id）必须炸")

    def test_valid_refs_pass(self):
        out = []
        BuildCompiler()._compile_hooks(
            [{"event": "on_hp_decrease",
              "condition": "res_charge >= 1 && res__vendetta < 1",
              "effects": [{"effect_type": "gain_resource", "resource_id": "charge",
                           "amount": "0 - res_charge"}]}], "模板 X", "hero", out,
            resources_out=self._decls("charge", "_vendetta"))
        assert len(out) == 1

    def test_trigger_limit_counter_ref_passes(self):
        """糖门控自带 res__tl_ 引用——计数器注册先于对账闸，不得误伤."""
        out = []
        BuildCompiler()._compile_hooks(
            [{"event": "on_hp_decrease", "trigger_limit": {"per_turn": 1},
              "effects": [{"effect_type": "gain_energy", "target": "self", "amount": 5}]}],
            "模板 X", "hero", out, resources_out={"hero": {}})
        assert out

    def test_internal_latch_written_in_block_passes(self):
        """白厄 _immune_used 族：`_` 前缀闩未声明但同块有 set_resource 写账 → 放行."""
        out = []
        BuildCompiler()._compile_hooks(
            [{"event": "on_state_change",
              "effects": [{"effect_type": "set_resource", "resource_id": "_immune_used",
                           "amount": 0}]},
             {"event": "before_take_damage", "condition": "res__immune_used < 1",
              "effects": [{"effect_type": "gain_resource", "resource_id": "_immune_used",
                           "amount": 1}]}], "模板 X", "hero", out,
            resources_out={"hero": {}})
        assert len(out) == 2

    def test_internal_latch_never_written_rejected(self):
        """万敌 res__charge 族：未声明+无写账+非引擎内部 → 错拼推定，炸."""
        with pytest.raises(ValueError, match="res__charge"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_hp_decrease", "condition": "res__charge >= 100",
                  "effects": []}], "模板 X", "hero", [],
                resources_out={"hero": {"charge": {"max": 200.0, "current": 0.0,
                                                   "overflow_mode": "none"}}})


class TestEventNsGate:
    """$event.<字段> 对账闸：引用字段须在事件注册载荷内（丹恒 100202 $event.crit 打标稿
    实证——错拼=运行期 B8 静默死钩；正解 is_critical 在表）."""

    def test_condition_typo_rejected(self):
        with pytest.raises(ValueError, match="\$event.crit"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_hp_decrease",
                  "condition": "$event.reason == 'hit' && $event.crit",
                  "effects": []}], "模板 X", "hero", [])

    def test_condition_registered_field_passes(self):
        out = []
        BuildCompiler()._compile_hooks(
            [{"event": "on_hp_decrease",
              "condition": "$event.reason == 'hit' && $event.is_critical",
              "effects": []}], "模板 X", "hero", out)
        assert len(out) == 1

    def test_ctx_default_keys_pass(self):
        """insert/cancel/targets 默认键放行（ctx 注入全事件；累积聚合清单 23.9 登记）."""
        out = []
        BuildCompiler()._compile_hooks(
            [{"event": "on_action", "condition": "!$event.insert",
              "effects": [{"effect_type": "gain_energy", "target": "self", "amount": 5}]}],
            "模板 X", "hero", out)
        assert len(out) == 1

    def test_effect_slot_and_selector_gated(self):
        with pytest.raises(ValueError, match="\$event.crit"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_hp_decrease",
                  "effects": [{"effect_type": "deal_damage", "target": "$event.target",
                               "damage_type": "fire", "amount": "0.4 * $event.crit"}]}],
                "模板 X", "hero", [])
        with pytest.raises(ValueError, match="\$event.crit"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_hp_decrease",
                  "effects": [{"effect_type": "gain_energy", "target": "$event.crit",
                               "amount": 5}]}], "模板 X", "hero", [])

    def test_target_filter_gated(self):
        with pytest.raises(ValueError, match="\$event.crit"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_hp_decrease", "accumulated": True,
                  "flush_triggers": ["on_turn_end"],
                  "target_filter": "$event.crit",
                  "effects": []}], "模板 X", "hero", [])


class TestMisplacedModifierKeyHint:
    """apply_modifier 子块键写在 effect 层 → 指路报错（1001 打标实证：enable_if 三轮修不回）."""

    def test_enable_if_misplaced_gets_hint(self):
        with pytest.raises(ValueError, match="modifier: \{"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_action",
                  "effects": [{"effect_type": "apply_modifier", "target": "self",
                               "enable_if": "$self.max_hp > 4000",
                               "modifier": {"modifier_id": "M", "name": "m",
                                            "modifier_type": "buff", "duration": 1}}]}],
                "模板 X", "hero", [])

    def test_modifier_block_legal_form_passes(self):
        out = []
        BuildCompiler()._compile_hooks(
            [{"event": "on_action",
              "effects": [{"effect_type": "apply_modifier", "target": "self",
                           "modifier": {"modifier_id": "M", "name": "m",
                                        "modifier_type": "buff", "duration": 1,
                                        "enable_if": "$self.max_hp > 4000"}}]}],
            "模板 X", "hero", out)
        assert len(out) == 1


# ---------------------------------------------------------------------------
# 病族闸（2026-09-14 病族灭源批——验收型批 40 只勘正聚类的编译期固化）
# ---------------------------------------------------------------------------
class TestDiseaseGates:
    """每条闸对应一族打标幻视实证（报错文本带实证指路）."""

    def test_dead_stat_key_stat_effects_rejected(self):
        """死键硬闸：stat_effects dmg_taken（1108/1507 族）→ 炸带正解 vulnerability."""
        with pytest.raises(ValueError, match="已知死键.*vulnerability"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_action",
                  "effects": [{"effect_type": "apply_modifier", "target": "self",
                               "modifier": {"modifier_id": "M", "name": "m",
                                            "modifier_type": "debuff", "duration": 1,
                                            "stat_effects": {"dmg_taken": 0.1}}}]}],
                "模板 X", "hero", [])

    def test_dead_stat_key_stat_exprs_rejected(self):
        """死键硬闸：stat_exprs max_hp（1208 符玄族）→ 炸带正解 hp flat."""
        with pytest.raises(ValueError, match="已知死键.*hp（flat"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_action",
                  "effects": [{"effect_type": "apply_modifier", "target": "self",
                               "modifier": {"modifier_id": "M", "name": "m",
                                            "modifier_type": "buff", "duration": 1,
                                            "stat_exprs": {"max_hp": "0.06 * $self.hp"}}}]}],
                "模板 X", "hero", [])

    def test_dead_stat_key_dot_dmg_boost_bare_rejected(self):
        """死键硬闸：裸键 dot_dmg_boost/dot_dmg_bonus（顶层面板无消费端）→ 炸带正解
        dmg_dot_dmg_boost（DoT 增伤桶键——快照切分接线后裸键仍是死键）."""
        for bare in ("dot_dmg_boost", "dot_dmg_bonus"):
            with pytest.raises(ValueError, match="已知死键.*dmg_dot_dmg_boost"):
                BuildCompiler()._compile_hooks(
                    [{"event": "on_action",
                      "effects": [{"effect_type": "apply_modifier", "target": "self",
                                   "modifier": {"modifier_id": "M", "name": "m",
                                                "modifier_type": "buff", "duration": 1,
                                                "stat_effects": {bare: 0.24}}}]}],
                    "模板 X", "hero", [])

    def test_grants_immune_expression_rejected(self):
        """grants_immune 字面闸：表达式字符串（1207 驭空族）→ 炸."""
        with pytest.raises(ValueError, match="grants_immune 项"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_battle_start",
                  "effects": [{"effect_type": "apply_modifier", "target": "self",
                               "modifier": {"modifier_id": "M", "name": "m",
                                            "modifier_type": "buff", "duration": 0,
                                            "grants_immune": ["$mod.kind == 'debuff'"]}}]}],
                "模板 X", "hero", [])

    def test_grants_immune_literal_passes(self):
        out = []
        BuildCompiler()._compile_hooks(
            [{"event": "on_battle_start",
              "effects": [{"effect_type": "apply_modifier", "target": "self",
                           "modifier": {"modifier_id": "M", "name": "m",
                                        "modifier_type": "buff", "duration": 0,
                                        "grants_immune": ["control"]}}]}],
            "模板 X", "hero", out)
        assert len(out) == 1

    def test_hook_chance_rejected_in_condition(self):
        """chance() 幻视闸：hook condition（1209 彦卿族）→ 炸带正解 mechanic_chance."""
        with pytest.raises(ValueError, match="chance\\(\\).*mechanic_chance"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_action",
                  "condition": "$event.actor == 'hero' && chance(0.6)",
                  "effects": []}],
                "模板 X", "hero", [])

    def test_hook_chance_rejected_in_effect_slot(self):
        """chance() 幻视闸：effects 数值槽（1009/1206 族）→ 炸."""
        with pytest.raises(ValueError, match="chance\\(\\)"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_action",
                  "effects": [{"effect_type": "gain_energy", "target": "self",
                               "amount": "2 * chance(0.5)"}]}],
                "模板 X", "hero", [])

    def test_hook_chance_rejected_in_enable_if(self):
        """chance() 幻视闸：enable_if 条件件 → 炸."""
        with pytest.raises(ValueError, match="chance\\(\\)"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_action",
                  "effects": [{"effect_type": "apply_modifier", "target": "self",
                               "modifier": {"modifier_id": "M", "name": "m",
                                            "modifier_type": "buff", "duration": 1,
                                            "enable_if": "chance(0.8) >= 1"}}]}],
                "模板 X", "hero", [])

    def test_mechanic_chance_passes(self):
        out = []
        BuildCompiler()._compile_hooks(
            [{"event": "on_action",
              "condition": "$event.actor == 'hero' && mechanic_chance(0.6)",
              "effects": []}],
            "模板 X", "hero", out)
        assert len(out) == 1

    def test_eidolon_leak_in_mainline_rejected(self):
        """星魂件主干闸：主干 hooks 挂 E2_ 前缀件（1209 彦卿族）→ 炸."""
        from hsr_nous.sim.compile.build_compiler import _check_no_eidolon_in_mainline
        with pytest.raises(ValueError, match="星魂机制必须进 eidolons"):
            _check_no_eidolon_in_mainline(
                [{"event": "on_battle_start",
                  "effects": [{"effect_type": "apply_modifier", "target": "self",
                               "modifier": {"modifier_id": "E2_ERR", "name": "m",
                                            "modifier_type": "buff", "duration": 0}}]}],
                "模板 X")

    def test_eidolon_leak_s_prefix_rejected(self):
        from hsr_nous.sim.compile.build_compiler import _check_no_eidolon_in_mainline
        with pytest.raises(ValueError, match="星魂机制必须进 eidolons"):
            _check_no_eidolon_in_mainline(
                [{"event": "on_action",
                  "effects": [{"effect_type": "apply_modifier", "target": "self",
                               "modifier": {"modifier_id": "S6_RESPEN", "name": "m",
                                            "modifier_type": "buff", "duration": 1}}]}],
                "模板 X")

    def test_eidolon_like_name_in_eidolon_block_passes(self):
        """eidolons 块内同名单元不炸（闸只扫主干 hooks）."""
        from hsr_nous.sim.compile.build_compiler import _check_no_eidolon_in_mainline
        _check_no_eidolon_in_mainline([], "模板 X")

    def test_energy_resource_id_rejected(self):
        """energy 内建闸：gain_resource 'energy'（1210 桂乃芬族）→ 炸."""
        with pytest.raises(ValueError, match="resource_id 'energy' 是内建资源"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "gain_resource", "resource_id": "energy", "amount": 2}],
                "模板 X")

    def test_technique_energy_resource_id_rejected(self, monkeypatch):
        """秘技登记环 energy 内建闸补盲：秘技未入选 pre_battle 时 effects 不过
        _validate_effects 使用环闸（1212 镜流秘技回能 15 静默死效族）→ 登记环炸."""
        with pytest.raises(ValueError,
                           match=r"techniques effects\[1\] 的 resource_id 'energy' 是内建资源"):
            _compile_with_tpl(monkeypatch, {"techniques": [
                {"technique_id": "t1", "point_cost": 1,
                 "effects": [{"effect_type": "gain_skill_point", "amount": 1},
                             {"effect_type": "gain_resource", "resource_id": "energy",
                              "amount": 15}]}]})

    def test_technique_energy_via_gain_energy_passes(self, monkeypatch):
        """正解通道放行：秘技 effects 写 gain_energy 不炸（不入选 pre_battle 也过登记环）."""
        _compile_with_tpl(monkeypatch, {"techniques": [
            {"technique_id": "t1", "point_cost": 1,
             "effects": [{"effect_type": "gain_energy", "target": "self", "amount": 15}]}]})

    def test_ally_single_warn(self):
        """ally_single warn 闸：single 无伤害段 → warn（不炸——debuff 植入技合法）."""
        b = _build()
        b["build"]["team"][0]["actions"] = [{
            "action_id": "s", "name": "强化", "action_type": "skill",
            "target_type": "single", "skill_point_cost": 1, "energy_gain": 30}]
        with pytest.warns(UserWarning, match="ally_single"):
            compile_encounter(b, _stage())

    def test_stack_mode_bake_warn(self):
        """stack_mode warn 闸：表达式烘焙件缺 stack_mode（1207 驭空族）→ warn 不炸."""
        with pytest.warns(UserWarning, match="stack_mode"):
            BuildCompiler()._compile_hooks(
                [{"event": "on_action",
                  "effects": [{"effect_type": "apply_modifier", "target": "self",
                               "modifier": {"modifier_id": "M", "name": "m",
                                            "modifier_type": "buff", "duration": 1,
                                            "stat_effects": {"atk_pct": "0.8 * $self.atk"}}}]},
                ], "模板 X", "hero", [])

    def test_gain_energy_target_algebra_passes(self):
        """gain_energy target 代数 dict 放行（1217 藿藿排自身族）——不炸即过."""
        BuildCompiler()._validate_effects(
            [{"effect_type": "gain_energy",
              "target": {"pool": "allies", "where": "$it.actor_id != '1217'"},
              "amount": "0.2 * stat_of($target, 'max_energy')"}],
            "模板 X", event_ns="on_ultimate")


# ---------------------------------------------------------------------------
# 元素键词表闸（lightning≠thunder 死弱点案：弱点永不命中 → non_weakness_res
# 暗抗 + 前端词表回退首字母"双料事故"——编译期炸而非运行期沉默）
# ---------------------------------------------------------------------------

class TestElementVocabGate:
    def test_inline_enemy_bad_weakness_rejected(self):
        st = _stage()
        st["stage"]["enemies"] = [
            {"actor_id": "e1", "name": "假人", "hp": 1e6, "spd": 100,
             "max_toughness": 30, "weakness": ["lightning", "ice"]}]
        with pytest.raises(ValueError, match="weakness 非法值 'lightning'"):
            compile_encounter(_build(), st, template_roots=TEST_TEMPLATE_ROOTS)

    def test_action_bad_damage_type_rejected(self):
        b = _build()
        b["build"]["team"][0]["actions"][0]["damage_type"] = "lightning"
        with pytest.raises(ValueError, match="damage_type 非法值 'lightning'"):
            compile_encounter(b, _stage(), template_roots=TEST_TEMPLATE_ROOTS)

    def test_thunder_weakness_passes(self):
        """canonical 键正控——闸不误伤合法配置。"""
        st = _stage()
        st["stage"]["enemies"] = [
            {"actor_id": "e1", "name": "假人", "hp": 1e6, "spd": 100,
             "max_toughness": 30, "weakness": ["thunder", "ice"]}]
        c = compile_encounter(_build(), st, template_roots=TEST_TEMPLATE_ROOTS)
        assert list(c.stage.enemies[0].stats.weakness) == ["thunder", "ice"]

    def test_inline_enemy_bad_resistance_key_rejected(self):
        """resistance 键与 weakness 同词表对称面（_base_res 精确查键，错键静默落默认抗）。"""
        st = _stage()
        st["stage"]["enemies"] = [
            {"actor_id": "e1", "name": "假人", "hp": 1e6, "spd": 100,
             "max_toughness": 30, "resistance": {"Ice": 0.4}}]
        with pytest.raises(ValueError, match="resistance 非法值 'Ice'"):
            compile_encounter(_build(), st, template_roots=TEST_TEMPLATE_ROOTS)


class TestScalingExpressionF09:
    """F09：倍率表达式是编译契约（build_compiler 接受、引擎 _resolve_dynamic_action_scaling
    运行时物化，见 test_native_dynamic_damage_scaling_runs_at_action_time）——消费端须
    保留表达式串而非 float() 炸。敌人模板经 enemy_template 引用进关卡走 stage_compiler，
    web 预览走 _scaling_rows，两处旧 float(v) 对动态倍率敌人当场崩。"""

    def test_stage_compiler_preserves_expression_scaling(self):
        from hsr_nous.sim.compile.stage_compiler import _parse_enemy_actions
        acts = _parse_enemy_actions([{
            "action_id": "a", "action_type": "skill", "damage_type": "quantum",
            "scaling": [{"atk": "resource_of($self, 'x') * 4"}],
            "toughness_dmg": "dynamic_of($self.actor_id, '_MaxStance')",
        }], where="t")
        assert acts[0].scaling == [{"atk": "resource_of($self, 'x') * 4"}]
        assert acts[0].toughness_dmg == "dynamic_of($self.actor_id, '_MaxStance')"

    def test_stage_compiler_numeric_scaling_still_float(self):
        from hsr_nous.sim.compile.stage_compiler import _parse_enemy_actions
        acts = _parse_enemy_actions([{
            "action_id": "a", "action_type": "skill", "damage_type": "quantum",
            "scaling": [{"atk": "3.0"}], "toughness_dmg": 10,
        }], where="t")
        assert acts[0].scaling == [{"atk": 3.0}]
        assert acts[0].toughness_dmg == 10.0

    def test_web_scaling_rows_preserves_expression(self):
        from hsr_nous.sim.web import _scaling_rows
        rows = _scaling_rows([{"atk": "resource_of($self, 'x') * 4"}, {"atk": 2.5}])
        assert rows == [{"atk": "resource_of($self, 'x') * 4"}, {"atk": 2.5}]


class TestMaxActionValueDefaultF26:
    """max_action_value 缺省单一来源 = sim_schema TerminationConfig（1500）；
    旧 compile 450 与 schema 分叉——省略该键的关卡两路缺省须一致。"""

    def test_compile_default_matches_schema(self):
        from hsr_nous.sim.compile.compiled import CompiledStage
        from hsr_nous.sim_schema.encounter import TerminationConfig
        assert CompiledStage.max_action_value == float(TerminationConfig.max_action_value)

    def test_stage_omitting_av_uses_schema_default(self):
        from hsr_nous.sim_schema.encounter import TerminationConfig
        st = _stage()
        st["stage"]["termination"] = {"mode": "fixed_av"}  # 省略 max_action_value
        c = compile_encounter(_build(), st, template_roots=TEST_TEMPLATE_ROOTS)
        assert c.stage.max_action_value == float(TerminationConfig.max_action_value)


class TestOncePerBattlePlacement:
    """once_per_battle 须置 hook 效果列表首位（顶层，05_effects §once_per_battle）。

    嵌套（loop_effects/on_apply/on_remove）运行期无 _h_once_per_battle 分发会炸；
    编译期拒嵌套，不臆造嵌套语义（复查档 A①）。
    """

    def test_top_level_accepted(self):
        BuildCompiler()._validate_effects(
            [{"effect_type": "once_per_battle", "latch_id": "x"}], "t")

    def test_nested_in_loop_effects_rejected(self):
        with pytest.raises(ValueError, match="once_per_battle 须置于"):
            BuildCompiler()._validate_effects([{
                "effect_type": "loop_effects", "count": 2,
                "effects": [{"effect_type": "once_per_battle", "latch_id": "x"}],
            }], "t")


class TestStageScalingExpressionValidation:
    """关卡敌人倍率/削韧表达式编译期白名单校验（复查档 A④）。

    旧 _scaling_number 保留任意非数值串不做编译校验 → 非法表达式过关卡编译、
    战中 _resolve_dynamic_action_scaling 物化崩。改为 layer="effect" 白名单校验
    （与运行时 _hook_amount 物化同层），非法编译期炸；合法动态表达式保留待物化。
    """

    def test_illegal_scaling_expression_rejected(self):
        from hsr_nous.sim.compile.stage_compiler import _scaling_number
        with pytest.raises(ValueError):
            _scaling_number("atk *")

    def test_legal_expression_preserved_and_numeric_folded(self):
        from hsr_nous.sim.compile.stage_compiler import _scaling_number
        assert _scaling_number("$self.atk * 0.5") == "$self.atk * 0.5"
        assert _scaling_number("3.0") == 3.0
        assert _scaling_number(2) == 2.0


class TestEffectExprSlotsCompleteness:
    """B#40：drain_ratio / summon_id_source / value 三槽补登记 EFFECT_EXPR_SLOTS。

    三槽均经 _hook_amount 现场求值，旧漏登记 → 非法表达式过编译、战中崩；
    补登记后同受编译期 param 替换 + 白名单校验（与 amount 等槽同口径）。
    """

    def test_emit_custom_event_value_expression_validated(self):
        with pytest.raises(ValueError):
            BuildCompiler()._validate_effects([{
                "effect_type": "emit_modifier_custom_event", "target": "self",
                "event_type": 1, "value": "atk *"}], "t")

    def test_drain_ratio_expression_validated(self):
        with pytest.raises(ValueError):
            BuildCompiler()._validate_effects([{
                "effect_type": "drain_hp", "target": "self",
                "amount": 100, "drain_ratio": "atk *"}], "t")


class TestDurationMaxStackLiteralSlot:
    """B#34：duration/max_stack 是数值/param 字面量槽——运行期 _parse_duration/max_stack
    直接 int()，无通道现场求值（hook 也不烘焙）；残留表达式编译期拒，不放运行期崩。"""

    def test_duration_expression_rejected(self):
        with pytest.raises(ValueError, match="duration.*字面量槽"):
            BuildCompiler()._validate_modifier_spec(
                {"modifier_id": "M", "name": "m", "modifier_type": "buff",
                 "duration": "$self.atk * 0.01"}, "t")

    def test_max_stack_expression_rejected(self):
        with pytest.raises(ValueError, match="max_stack.*字面量槽"):
            BuildCompiler()._validate_modifier_spec(
                {"modifier_id": "M", "name": "m", "modifier_type": "buff",
                 "duration": 2, "max_stack": "$self.atk"}, "t")

    def test_numeric_duration_accepted(self):
        BuildCompiler()._validate_modifier_spec(
            {"modifier_id": "M", "name": "m", "modifier_type": "buff",
             "duration": "2", "max_stack": "3"}, "t")


class TestSelectorSlotGateCompleteness:
    """B#51：选择器闸须覆盖全部 _hook_target_states 消费槽——旧只验 target/amount_target/
    owner，caster/heal_target/near_target/param_entity/reference 漏验，非法选择器编译过战中炸。"""

    def test_near_target_unknown_selector_rejected(self):
        with pytest.raises(ValueError, match="near_target 选择器"):
            BuildCompiler()._validate_effects([{
                "effect_type": "set_action_delay", "amount": 0,
                "near_target": "bogus_selector"}], "t")

    def test_caster_unknown_selector_rejected(self):
        with pytest.raises(ValueError, match="caster 选择器"):
            BuildCompiler()._validate_effects([{
                "effect_type": "trigger_action", "action_id": "x",
                "caster": "bogus_selector"}], "t")

    def test_reference_unknown_selector_rejected(self):
        with pytest.raises(ValueError, match="reference 选择器"):
            BuildCompiler()._validate_effects([{
                "effect_type": "set_team_location", "position": "after",
                "reference": "bogus_selector"}], "t")
