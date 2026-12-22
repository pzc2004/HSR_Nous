"""enemy 打标 DAG：机械直译零 LLM、未支持入人工队列、缓存重放."""
from __future__ import annotations

import json

import yaml

from hsr_nous.ops.annotator import FakeRunner, run_enemy
from hsr_nous.ops.annotator.pipeline import run_enemy_llm
from hsr_nous.ops.annotator import enemy_nodes
from hsr_nous.ops.annotator.batch import KINDS, collect_targets


def _official():
    return {
        "kind": "enemy", "id": "fake_enemy", "name": "假人",
        "base_template": {
            "enemy_id": "fake_enemy", "name": "假人", "level": 80,
            "base_stats": {"hp": 10000, "atk": 100, "def": 100, "spd": 100,
                           "max_toughness": 30, "effect_res": 0},
            "weakness": ["physical"], "resistance": {}, "actions": [],
            "policy": {"sequence": ["s1"], "cooldown": {}, "initial_cooldown": {}},
            "notes": [],
        },
        "skills": [{
            "skill_id": "s1", "trigger_key": "Skill01", "damage_type": "Physical",
            "sp_hit_base": 10, "param_list": [2.5], "phase_list": [], "modifier_list": [],
        }],
        "sources": {
            "character_config": {
                "SkillList": [{
                    "Name": "Skill01", "SkillType": "Skill",
                    "TargetInfo": {"TargetType": "EnemySelect"}, "EntryAbility": "A",
                }],
                "AbilityList": [],
                "DynamicValues": {"Floats": {"10": {"ReadInfo": {
                    "Type": "SkillParam", "TriggerKey": "Skill01", "Index": 0,
                }}}},
            },
            "abilities": {"A": {"Name": "A", "OnStart": [{
                "$type": "RPG.GameCore.DamageByAttackProperty",
                "TargetType": {"$type": "RPG.GameCore.TargetAlias",
                               "Alias": "AbilityTargetEntity"},
                "AttackProperty": {
                    "$type": "RPG.GameCore.AttackData",
                    "DamageType": {"DamageType": "Physical"},
                    "DamagePercentage": {"IsDynamic": True, "PostfixExpr": {
                        "OpCodes": "AQAR", "FixedValues": [], "DynamicHashes": [10],
                    }},
                    "SPHitRatio": {"IsDynamic": False, "FixedValue": {"Value": 1}},
                },
            }]}},
            "modifiers": {}, "ability_sources": {"A": "fixture"},
            "source_files": ["fixture"], "missing_abilities": [], "missing_modifiers": [],
            "ambiguous": [], "invalid_files": [],
        },
        "semantics": {"Skill01": {"name": "测试攻击", "energy": 0}},
    }


def test_enemy_full_mechanical_chain_uses_zero_llm_and_replays(tmp_path, monkeypatch):
    monkeypatch.setattr(enemy_nodes, "_load_enemy", lambda _enemy_id: _official())
    llm = FakeRunner([])
    kwargs = {"llm": llm, "runs_root": tmp_path / "runs",
              "staging_root": tmp_path / "staging"}
    out = run_enemy("fake_enemy", **kwargs)
    assert "finalize" in out and "human_queue" not in out
    assert out["draft"]["ok"] and out["smoke"]["turns"] > 0
    assert llm.calls == []
    path = tmp_path / "staging" / "enemies" / "fake_enemy_假人.yaml"
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert doc["actions"][0]["scaling"] == [{"atk": 2.5}]
    evidence = json.loads((tmp_path / "staging" / "notes" / "fake_enemy.json")
                          .read_text(encoding="utf-8"))
    assert evidence["llm_calls"] == 0

    def forbidden(_enemy_id):
        raise AssertionError("缓存重放不应重新拉取数据")

    monkeypatch.setattr(enemy_nodes, "_load_enemy", forbidden)
    replayed = run_enemy("fake_enemy", **kwargs)
    assert replayed["finalize"] == out["finalize"]
    events = (tmp_path / "runs" / "enemies" / "fake_enemy" / "events.jsonl").read_text()
    assert '"event": "cached"' in events
    assert llm.calls == []


def test_enemy_supported_sections_survive_mechanical_chain(tmp_path, monkeypatch):
    official = _official()
    official["base_template"]["capabilities"] = {"enemy_targetable": False}
    official["base_template"]["custom_resources"] = {
        "counter": {"name": "Counter", "max": "inf", "current": 0},
    }
    monkeypatch.setattr(enemy_nodes, "_load_enemy", lambda _enemy_id: official)
    llm = FakeRunner([])

    out = run_enemy("fake_enemy", llm=llm, runs_root=tmp_path / "runs",
                    staging_root=tmp_path / "staging")

    assert "finalize" in out and "human_queue" not in out
    doc = yaml.safe_load((tmp_path / "staging" / "enemies" / "fake_enemy_假人.yaml")
                         .read_text(encoding="utf-8"))
    for section in ("capabilities", "custom_resources"):
        assert doc[section] == official["base_template"][section]
    assert llm.calls == []


def test_enemy_unsupported_goes_human_queue_without_llm(tmp_path, monkeypatch):
    official = _official()
    official["sources"]["abilities"]["A"]["OnStart"].append({
        "$type": "RPG.GameCore.PredicateTaskList",
        "SuccessTaskList": [{"$type": "RPG.GameCore.DefineDynamicValue"}],
    })
    monkeypatch.setattr(enemy_nodes, "_load_enemy", lambda _enemy_id: official)
    llm = FakeRunner([])
    out = run_enemy("fake_enemy", llm=llm, runs_root=tmp_path / "runs",
                    staging_root=tmp_path / "staging")
    assert "human_queue" in out and "finalize" not in out
    assert "PredicateTaskList" in out["human_queue"]["trail"]
    assert llm.calls == []


def test_enemy_prompt_change_invalidates_cached_llm_draft(tmp_path, monkeypatch):
    official = _official()
    template = official["base_template"]
    template["actions"] = [{
        "action_id": "s1", "name": "测试攻击", "action_type": "skill",
        "target_type": "single", "damage_type": "physical",
        "scaling": [{"atk": 2.5}], "toughness_dmg": 10, "energy_gain": 0,
    }]
    text = yaml.safe_dump(template, allow_unicode=True, sort_keys=False)
    llm = FakeRunner([("prompt", text)])
    monkeypatch.setattr(enemy_nodes, "_load_enemy", lambda _enemy_id: official)
    monkeypatch.setattr(enemy_nodes, "_mechanical_mismatches", lambda *_args: [])
    monkeypatch.setattr(enemy_nodes, "_enemy_draft_prompt", lambda *_args: "prompt v1")
    kwargs = {"llm": llm, "runs_root": tmp_path / "runs",
              "staging_root": tmp_path / "staging", "max_workers": 1}

    assert "finalize" in run_enemy_llm("fake_enemy", **kwargs)
    assert len(llm.calls) == 1
    assert "finalize" in run_enemy_llm("fake_enemy", **kwargs)
    assert len(llm.calls) == 1

    monkeypatch.setattr(enemy_nodes, "_enemy_draft_prompt", lambda *_args: "prompt v2")
    assert "finalize" in run_enemy_llm("fake_enemy", **kwargs)
    assert len(llm.calls) == 2


def test_enemy_gates_include_compiler_semantics_in_cache_key(tmp_path):
    from hsr_nous.pipeline.paths import repo_root
    for relative in enemy_nodes._ENEMY_SEMANTIC_SOURCES:
        assert (repo_root() / relative).is_file()
    salt = enemy_nodes._enemy_gate_salt()
    gates = [
        enemy_nodes.draft_enemy_node("fake_enemy", tmp_path),
        enemy_nodes.compile_enemy_node("fake_enemy", tmp_path),
        enemy_nodes.smoke_enemy_node("fake_enemy"),
        enemy_nodes.golden_enemy_node("fake_enemy"),
        enemy_nodes.compile_gate_enemy_llm_node(1, "fake_enemy", None, 1, tmp_path, "draft"),
        enemy_nodes._smoke_gate_enemy_llm_node(1, "fake_enemy", None, 1, tmp_path, None, None),
        enemy_nodes.golden_diff_enemy_llm_node(1, "fake_enemy", None, 1, tmp_path, None, None),
    ]
    assert salt
    assert all(gate.salt == salt for gate in gates)


def test_enemy_nl_block_extracts_stat_before_percentage(monkeypatch):
    from hsr_nous.pipeline.enemies import nl_sources
    monkeypatch.setattr(nl_sources, "get_enemy_nl_sources", lambda _eid: {
        "meta": {}, "zh": "流浪者", "en": "Vagrant", "miyoushe": {},
        "fandom": {"skills": [{
            "name": "Inspire",
            "desc": "Increases a friendly unit's ATK (30%) and causes them to act immediately.",
        }]},
    })

    text, required = enemy_nodes._enemy_nl_block("fake_enemy")

    assert "Inspire：ATK (30%)" in text
    assert required == ["Inspire"]


def test_enemy_mechanical_diff_checks_action_targets_and_hook_parameters(monkeypatch):
    mechanical = {
        "actions": [
            {"action_id": "attack", "target_type": "single"},
            {"action_id": "inspire", "target_type": "ally_single"},
        ],
        "hooks": [{
            "event": "on_action", "condition": "$event.actor == $self.actor_id",
            "effects": [
                {"effect_type": "apply_modifier", "target": "$event.target",
                 "modifier": {"modifier_id": "buff", "stat_effects": {"atk_pct": 0.3},
                              "duration": 2}},
                {"effect_type": "immediate_action", "target": "$event.target",
                 "condition": "$event.target != $self.actor_id"},
            ],
        }],
        "summons": [{"summon_id": "s1", "enemy_template": "soldier", "level": 80}],
    }
    candidate = {
        "actions": [{"action_id": "custom_skill", "target_type": "single"}],
        "policy": {"sequence": ["missing_action"]},
        "hooks": [{
            "event": "on_action", "condition": "$event.actor == $self.actor_id",
            "effects": [
                {"effect_type": "apply_modifier", "target": "$event.target",
                 "modifier": {"modifier_id": "buff", "stat_effects": {}, "duration": 1}},
                {"effect_type": "immediate_action", "target": "$event.target"},
            ],
        }],
    }
    monkeypatch.setattr(enemy_nodes, "AbilityCompiler",
                        lambda *_args, **_kwargs: type("Compiler", (), {
                            "compile_enemy": lambda self: mechanical,
                        })())
    from hsr_nous.pipeline.enemies import loader
    monkeypatch.setattr(loader, "get_enemy_skills", lambda _eid: [])
    monkeypatch.setattr(loader, "get_enemy_ability_sources", lambda _eid: {})

    mismatches = enemy_nodes._mechanical_mismatches("fake_enemy", yaml.safe_dump(candidate))

    assert any(item.startswith("漏行动（") and "ally_single" in item
               for item in mismatches)
    assert any(item.startswith("漏行动定义") and "missing_action" in item
               for item in mismatches)
    assert any(item.startswith("漏召唤物") and '"summon_id": "s1"' in item
               for item in mismatches)
    conflicts = "\n".join(item for item in mismatches if item.startswith("参数冲突"))
    assert "modifier=" in conflicts
    assert "condition=" in conflicts

    mechanical["actions"] = [{"action_id": "inspire", "target_type": "ally_single"}]
    mechanical["hooks"][0]["condition"] += " and $event.action_id == 'inspire'"
    equivalent = yaml.safe_load(yaml.safe_dump(mechanical))
    equivalent["actions"][0]["action_id"] = "readable_inspire"
    equivalent["hooks"][0]["condition"] = (
        "$event.actor == $self.actor_id and $event.action_id == 'readable_inspire'")
    assert enemy_nodes._mechanical_mismatches("fake_enemy", yaml.safe_dump(equivalent)) == []


def test_enemy_golden_budget_exhaustion_goes_to_human_queue(tmp_path, monkeypatch):
    monkeypatch.setattr(enemy_nodes, "_mechanical_mismatches",
                        lambda *_args: ["参数冲突：目标不一致"])
    node = enemy_nodes.golden_diff_enemy_llm_node(
        1, "fake_enemy", None, 1, tmp_path, None, None)

    value = node.fn({"smoke1": {"tpl": "enemy_id: fake_enemy", "path": "candidate"}})
    children = node.shape(value)

    assert not value["ok"]
    assert [child.node_id for child in children] == ["human_queue"]


def test_enemy_batch_kind_registration():
    assert "enemy" in KINDS
    assert collect_targets(kind="enemy", ids=["fake_enemy"]) == ["fake_enemy"]


def test_enemy_batch_does_not_initialize_llm(tmp_path, monkeypatch):
    from hsr_nous.ops.annotator import batch

    def forbidden_llm(**_kwargs):
        raise AssertionError("机械 enemy 批处理不应初始化 LLM")

    monkeypatch.setattr(batch, "make_tribios_runner", forbidden_llm)
    monkeypatch.setattr(batch, "_RUNNERS", {
        "enemy": lambda _cid, **_kwargs: {"finalize": {"staging": "candidate"}},
    })
    out = batch.run_batch(["fake_enemy"], kind="enemy", runs_root=tmp_path)
    assert out["results"]["fake_enemy"]["status"] == "finalized"
