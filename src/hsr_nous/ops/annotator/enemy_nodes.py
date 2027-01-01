"""敌人打标 DAG：TBGD Ability 机械编译，完整支持时零 LLM.

链：data_pull → crosscheck → draft → compile → smoke → golden_diff → finalize。
任一未知节点/缺引用/覆盖缺口直接 human_queue；不把未知语义交给 LLM 脑补。
"""
from __future__ import annotations

import copy
import hashlib
import inspect
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from hsr_nous.adapters.enemy_ability import AbilityCompiler
from hsr_nous.ops.annotator.nodes import _human_queue_node
from hsr_nous.ops.dag import Node
from hsr_nous.pipeline.paths import annotator_dir, library_dir, repo_root, sim_templates_dir


_ENEMY_SEMANTIC_SOURCES = (
    "src/hsr_nous/sim/compile/stage_compiler.py",
    "src/hsr_nous/sim/hooks.py",
    "src/hsr_nous/sim/enemy_ai.py",
    "src/hsr_nous/sim/scheduler.py",
    "src/hsr_nous/sim/target_algebra.py",
    "src/hsr_nous/sim_schema/effect_types.py",
    "src/hsr_nous/sim_schema/config_ai.py",
    "src/hsr_nous/pipeline/enemies/dynamic_key_table.py",
)


def _load_enemy(enemy_id: str) -> Dict[str, Any]:
    """独立取数口，测试可替换为小 fixture；生产全部来自 pipeline/旧模板回归锚."""
    from hsr_nous.adapters.template_generator import generate_enemy_template
    from hsr_nous.pipeline.enemies.loader import (
        get_enemy_ability_sources, get_enemy_mechanics, get_enemy_skills)

    template = generate_enemy_template(str(enemy_id))
    skills = get_enemy_skills(str(enemy_id))
    by_id = {str(skill["skill_id"]): skill for skill in skills}
    fdata = get_enemy_mechanics(template["name"], weakness=template.get("weakness")) or {}
    semantic_by_name = {s.get("name"): s for s in fdata.get("skills") or []}
    semantics = {}
    for action in template.get("actions") or []:
        raw = by_id.get(str(action.get("action_id")))
        if raw and raw.get("trigger_key"):
            semantics[str(raw["trigger_key"])] = {
                **(semantic_by_name.get(action.get("name")) or {}),
                "name": action.get("name"), "energy": action.get("energy_grant") or 0,
            }
    return {
        "kind": "enemy", "id": str(enemy_id), "name": template["name"],
        "base_template": template, "skills": skills,
        "sources": get_enemy_ability_sources(str(enemy_id)), "semantics": semantics,
    }


def data_pull_enemy_node(enemy_id: str) -> Node:
    def fn(_inputs: Dict[str, Any]) -> Dict[str, Any]:
        return _load_enemy(str(enemy_id))
    return Node("data_pull", fn, service="game_data")


def crosscheck_enemy_node(enemy_id: str) -> Node:
    """机械核对 trigger/EntryAbility/本地引用；冲突只报告，draft 给出最终覆盖判定."""
    def fn(inputs: Dict[str, Any]) -> Dict[str, Any]:
        official = inputs["data_pull"]
        config = official["sources"].get("character_config") or {}
        config_skills = {str(s.get("Name")): s for s in config.get("SkillList") or []}
        rows: List[Dict[str, Any]] = []
        conflicts: List[Dict[str, Any]] = []
        for skill in official["skills"]:
            trigger = str(skill.get("trigger_key") or "")
            entry = (config_skills.get(trigger) or {}).get("EntryAbility")
            ok = bool(trigger and entry)
            rows.append({"item": f"{skill['skill_id']}.EntryAbility", "draft": entry,
                         "anchor": trigger, "ok": ok})
            if not ok:
                conflicts.append({"item": skill["skill_id"],
                                  "why": f"trigger {trigger!r} 无 CharacterConfig.EntryAbility"})
        for kind in ("missing_abilities", "missing_modifiers", "ambiguous", "invalid_files"):
            values = official["sources"].get(kind) or []
            rows.append({"item": kind, "draft": values, "ok": not values})
            conflicts.extend({"item": kind, "why": str(value)} for value in values)
        return {"rows": rows, "conflicts": conflicts,
                "note": "conflict 是数据/覆盖审计；是否可定稿由 AbilityCompiler 逐技能判定"}
    return Node("crosscheck", fn, deps=("data_pull",), service="game_data")


def _compiler(official: Dict[str, Any]) -> AbilityCompiler:
    return AbilityCompiler(official["id"], official["skills"], official["sources"],
                           semantics=official.get("semantics") or {},
                           level=int(official["base_template"].get("level", 80)))


def _enemy_gate_salt() -> str:
    from hsr_nous.ops.annotator.nodes import _compile_semantics_salt

    digest = hashlib.sha256(_compile_semantics_salt().encode())
    digest.update(AbilityCompiler.__module__.encode())
    digest.update(Path(inspect.getfile(AbilityCompiler)).read_bytes())
    for relative in _ENEMY_SEMANTIC_SOURCES:
        digest.update(relative.encode())
        digest.update((repo_root() / relative).read_bytes())
    return digest.hexdigest()[:12]


def draft_enemy_node(enemy_id: str, workdir: Path,
                     staging_root: Optional[Path] = None) -> Node:
    def fn(inputs: Dict[str, Any]) -> Dict[str, Any]:
        official = inputs["data_pull"]
        converted = _compiler(official).compile_enemy()
        template = copy.deepcopy(official["base_template"])
        template["actions"] = converted["actions"]
        if converted["hooks"]:
            template["hooks"] = converted["hooks"]
        else:
            template.pop("hooks", None)
        if converted["summons"]:
            template["summons"] = converted["summons"]
        else:
            template.pop("summons", None)
        # 旧生成器的额外运行时区段若尚未由新编译器产出，不允许静默消失。
        if official["base_template"].get("summons") and not converted["summons"]:
            converted["unsupported"].append({
                "owner": "summons", "path": "summons", "node_type": "SummonCoverage",
                "reason": "旧模板召唤物尚未由通用编译器重建",
            })
        converted["ok"] = converted["ok"] and not converted["unsupported"]
        template["notes"] = list(template.get("notes") or []) + [
            "机制由通用 AbilityCompiler 按上游节点生成；旧 per-skill 转换器仅作回归锚",
        ]
        err = "\n".join(
            f"{item.get('owner', '')}: {item['path']} {item['node_type']} — {item['reason']}"
            for item in converted["unsupported"])
        return {"ok": converted["ok"], "tpl": template, "err": err, "path": "",
                "unsupported": converted["unsupported"], "deferred": converted["deferred"]}

    def shape(value: Dict[str, Any]):
        if value["ok"]:
            return (compile_enemy_node(enemy_id, workdir, staging_root),)
        return (_human_queue_node(str(enemy_id), "Ability 节点/引用尚未完整支持", "draft"),)
    return Node("draft", fn, deps=("data_pull", "crosscheck"), service="game_data",
                shape=shape, salt=_enemy_gate_salt())


def _probe_build() -> Dict[str, Any]:
    return {"build": {
        "team": [{
            "actor_id": "annotator_hero", "name": "打标假人", "inline": True,
            "base_stats": {"hp": 1000000, "atk": 0, "def": 1000, "spd": 50,
                           "max_energy": 100},
            "actions": [{
                "action_id": "annotator_basic", "name": "打标普攻", "action_type": "basic",
                "target_type": "single", "damage_type": "physical",
                "scaling": [{"atk": 0}], "toughness_dmg": 0, "energy_gain": 0,
            }],
        }],
        "policy": {"name": "annotator_probe", "action_rules": [
            {"condition": "true", "action": "basic", "priority": 0}]},
    }}


def _probe_stage(enemy_id: str) -> Dict[str, Any]:
    return {"stage": {
        "enemies": [{"enemy_template": str(enemy_id), "level": 80}],
        "termination": {"mode": "fixed_av", "max_action_value": 500},
    }}


def _stage_candidate(enemy_id: str, tpl_text: str, workdir: Path) -> Path:
    directory = workdir / "enemies"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{enemy_id}_candidate.yaml"
    path.write_text(tpl_text, encoding="utf-8")
    return path


def _roots(workdir: Path) -> List[str]:
    return [str(workdir), str(library_dir()), str(sim_templates_dir())]


def compile_enemy_node(enemy_id: str, workdir: Path,
                       staging_root: Optional[Path] = None) -> Node:
    def fn(inputs: Dict[str, Any]) -> Dict[str, Any]:
        previous = inputs["draft"]
        text = yaml.safe_dump(previous["tpl"], allow_unicode=True, sort_keys=False)
        path = _stage_candidate(str(enemy_id), text, workdir)
        try:
            from hsr_nous.sim.compile import compile_encounter
            compile_encounter(_probe_build(), _probe_stage(str(enemy_id)),
                              template_roots=_roots(workdir))
        except Exception as exc:  # noqa: BLE001 —— 闸门原样回报编译错误
            return {"ok": False, "tpl": previous["tpl"], "tpl_text": text,
                    "err": f"{type(exc).__name__}: {exc}", "path": str(path)}
        return {"ok": True, "tpl": previous["tpl"], "tpl_text": text,
                "err": "", "path": str(path)}

    def shape(value: Dict[str, Any]):
        if value["ok"]:
            return (smoke_enemy_node(enemy_id, staging_root),)
        return (_human_queue_node(str(enemy_id), "敌人候选编译失败", "compile"),)
    return Node("compile", fn, deps=("draft",), service="compile", kind="gate", shape=shape, salt=_enemy_gate_salt())


def _smoke_battle(enemy_id: str, workdir: Path, timeout_s: float = 120.0) -> "tuple[int, str]":
    """子进程跑 probe 战斗（超时强杀，防 hook 无限递归/死循环把闸门挂死）。

    返回 (turns, err)：err 非空即失败（含超时、截断、零行动、子进程异常）。"""
    import json as _json
    import subprocess as _sp
    import sys as _sys
    code = (
        "import json;"
        "from pathlib import Path;"
        "from hsr_nous.sim import CombatEngine, MODE_EXPECTED;"
        "from hsr_nous.sim.compile import compile_encounter;"
        "from hsr_nous.ops.annotator.enemy_nodes import _probe_build,_probe_stage,_roots;"
        f"wd=Path({str(workdir)!r});"
        f"compiled=compile_encounter(_probe_build(),_probe_stage({str(enemy_id)!r}),template_roots=_roots(wd));"
        "eng=CombatEngine.from_compiled(compiled,mode=MODE_EXPECTED,seed=1,initial_energy_ratio=0.0);"
        "st=eng.run();"
        "print(json.dumps({'turns':st.snapshot()['turn_count'],'truncated':st.truncated}))"
    )
    try:
        proc = _sp.run([_sys.executable, "-c", code], capture_output=True, text=True,
                       timeout=timeout_s)
    except _sp.TimeoutExpired:
        return 0, f"冒烟超时（>{timeout_s}s，疑似 hook 无限递归/死循环）"
    if proc.returncode != 0:
        tail = proc.stderr.strip().splitlines()
        return 0, tail[-1] if tail else f"子进程退出码 {proc.returncode}"
    data = _json.loads(proc.stdout.strip().splitlines()[-1])
    if data["truncated"]:
        return 0, "冒烟截断：撞 MAX_TURNS_SAFETY 兜底，局未打完（疑似行动条死循环）"
    if not data["turns"]:
        return 0, "冒烟零行动"
    return data["turns"], ""


def smoke_enemy_node(enemy_id: str, staging_root: Optional[Path] = None) -> Node:
    def fn(inputs: Dict[str, Any]) -> Dict[str, Any]:
        previous = inputs["compile"]
        try:
            workdir = Path(previous["path"]).parent.parent
            turns, err = _smoke_battle(str(enemy_id), workdir)
            if err:
                raise RuntimeError(err)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "tpl": previous["tpl"], "tpl_text": previous["tpl_text"],
                    "err": f"{type(exc).__name__}: {exc}", "path": previous["path"]}
        return {"ok": True, "tpl": previous["tpl"], "tpl_text": previous["tpl_text"],
                "err": "", "path": previous["path"], "turns": turns}

    def shape(value: Dict[str, Any]):
        if value["ok"]:
            return (golden_enemy_node(enemy_id, staging_root),)
        return (_human_queue_node(str(enemy_id), "敌人候选冒烟失败", "smoke"),)
    return Node("smoke", fn, deps=("compile",), service="compile", kind="gate", shape=shape, salt=_enemy_gate_salt())


def golden_enemy_node(enemy_id: str, staging_root: Optional[Path] = None) -> Node:
    """独立重算并与候选逐值对拍；这是结构 golden，不冒充真实客户端 trace."""
    def fn(inputs: Dict[str, Any]) -> Dict[str, Any]:
        previous = inputs["smoke"]
        fresh = _compiler(inputs["data_pull"]).compile_enemy()
        mismatches = []
        if previous["tpl"].get("actions") != fresh["actions"]:
            mismatches.append("actions 与 AbilityCompiler 独立重算不一致")
        if (previous["tpl"].get("hooks") or []) != fresh["hooks"]:
            mismatches.append("hooks 与 AbilityCompiler 独立重算不一致")
        if (previous["tpl"].get("summons") or []) != fresh["summons"]:
            mismatches.append("summons 与 AbilityCompiler 独立重算不一致")
        for section in ("capabilities", "custom_resources"):
            if previous["tpl"].get(section) != inputs["data_pull"]["base_template"].get(section):
                mismatches.append(f"{section} 被转换层改动")
        if previous["tpl"].get("base_stats") != inputs["data_pull"]["base_template"].get("base_stats"):
            mismatches.append("base_stats 被转换层改动")
        err = "；".join(mismatches)
        return {"ok": not mismatches, "tpl": previous["tpl"], "tpl_text": previous["tpl_text"],
                "err": err, "path": previous["path"]}

    def shape(value: Dict[str, Any]):
        if value["ok"]:
            return (finalize_enemy_node(enemy_id, staging_root),)
        return (_human_queue_node(str(enemy_id), "敌人结构 golden 对拍失败", "golden"),)
    return Node("golden", fn, deps=("smoke", "data_pull"), service="compile",
                kind="gate", shape=shape, salt=_enemy_gate_salt())


def finalize_enemy_node(enemy_id: str, staging_root: Optional[Path] = None) -> Node:
    def fn(inputs: Dict[str, Any]) -> Dict[str, Any]:
        previous = inputs["golden"]
        official = inputs["data_pull"]
        root = Path(staging_root) if staging_root else annotator_dir() / "staging_root"
        staging = root / "enemies"
        notes = root / "notes"
        staging.mkdir(parents=True, exist_ok=True)
        notes.mkdir(parents=True, exist_ok=True)
        safe = str(official["name"]).replace("•", "_").replace("·", "_").replace("/", "_")
        path = staging / f"{enemy_id}_{safe}.yaml"
        path.write_text(previous["tpl_text"], encoding="utf-8")
        evidence = notes / f"{enemy_id}.json"
        evidence.write_text(json.dumps({
            "id": str(enemy_id), "mode": "mechanical_ability_compiler", "llm_calls": 0,
            "sources": official["sources"].get("source_files") or [],
            "golden": "结构对拍；真实客户端 golden 后置",
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"staging": str(path), "notes": str(evidence), "review": "ready_for_human"}
    return Node("finalize", fn, deps=("golden", "data_pull"))


# ---------------------------------------------------------------------------
# LLM 分支（抄角色 DAG 作业）：多源 NL → draft(LLM) → compile/smoke 闸 →
# golden_diff（机械编译器对拍当 oracle）→ revise 内环 → finalize。
# 完整性强制同角色 draft_node「核心技能一个不许缺」：敌人全部 NL 技能列必建清单。
# ---------------------------------------------------------------------------

def _enemy_nl_block(enemy_id: str) -> tuple[str, list[str]]:
    import re
    from hsr_nous.pipeline.enemies.nl_sources import get_enemy_nl_sources
    src = get_enemy_nl_sources(str(enemy_id))
    meta = src["meta"]
    lines = [f"敌人 {enemy_id}：{src['zh']}（{src['en']}），弱点={meta.get('weak')}。"]
    required: list[str] = []
    my, fan = src["miyoushe"], src["fandom"]
    if my:
        lines.append("## 米游社官方技能描述（机制结构权威源，技能以此为准——每技能建一份，勿重复）")
        for s in my["skills"]:
            lines.append(f"- {s['name']}：{s['desc']}")
            required.append(s["name"])
    if fan:
        # EN 仅作倍率参考（提取数值），不重复列技能描述——避免 LLM 建 CN+EN 两份 action。
        ratios = []
        for s in fan["skills"]:
            m = re.findall(
                r"(\d+\.?\d*%\s*(?:of\s*)?(?:ATK|HP|DEF)"
                r"|(?:ATK|HP|DEF)\s*\(\s*\d+\.?\d*%\s*\))",
                s.get("desc") or "", re.I)
            if m:
                ratios.append(f"- {s['name']}：{', '.join(m)}")
            if not my and s["name"] not in required:
                required.append(s["name"])
        if ratios:
            lines.append("## fandom EN 页面倍率参考（当前变体结构化参数优先；冲突只记待核，勿另建技能）\n"
                         + "\n".join(ratios))
        elif not my:
            lines.append("## fandom EN 技能描述（无官方源时以此为准）")
            for s in fan["skills"]:
                lines.append(f"- {s['name']}：{s['desc']}")
    return "\n".join(lines), required


def _enemy_anchor_block(anchors: Optional[List[Path]]) -> str:
    paths = anchors or [library_dir() / "enemies" / "sandbag_假人.yaml",
                        sim_templates_dir() / "enemies" / "100202022_Vagrant.yaml"]
    return "\n\n".join(f"# 锚范例 {p.name}\n{p.read_text(encoding='utf-8')}"
                       for p in paths if p.exists())


def _enemy_vocabulary_cheatsheet() -> str:
    """敌人 DSL 闭合词表（机械派生自 sim_schema/sim，零维护）：effect 集 + target 选择器
    + 事件载荷注册表。LLM 照此用键，词表外必被编译闸打回。"""
    from hsr_nous.sim_schema.effect_types import ENGINE_EFFECT_TYPES, HOOK_TARGET_SELECTORS
    from hsr_nous.sim.bus import DEFAULT_PAYLOAD_FIELDS
    from hsr_nous.sim.compile.build_compiler import _EFFECT_REQUIRED_FIELDS
    effects = ", ".join(sorted(ENGINE_EFFECT_TYPES))
    targets = ", ".join(sorted(HOOK_TARGET_SELECTORS))
    required = ", ".join(f"{effect}.{field}" for effect, fields in _EFFECT_REQUIRED_FIELDS.items()
                         for field in fields)
    common_events = ("on_action", "on_turn_start", "on_turn_end", "after_being_hit",
                     "before_take_damage", "on_break", "on_kill", "actor_enter",
                     "on_battle_start", "after_apply_modifier", "on_action_end")
    payloads = "\n".join(
        f"  {ev}: {', '.join('$event.' + f for f in sorted(DEFAULT_PAYLOAD_FIELDS[ev]))}"
        for ev in common_events if ev in DEFAULT_PAYLOAD_FIELDS)
    return (
        "## 敌人 DSL 闭合词表（词表外键/值编译闸必炸）\n"
        f"effect_type 合法集（{len(ENGINE_EFFECT_TYPES)}）：{effects}\n"
        f"effect.target 合法选择器：{targets}（另支持 $event.<字段> 与代数 dict）\n"
        "bind_roll 必须同时提供非空 roll_key（稳定字符串，按触发路径唯一区分，禁止留空或省略）：\n"
        "lock_action_delay 必须提供非空 lock_id；create_battle_event 必须提供整数 event_id；\n"
        f"其他运行期必填字段（禁止留空或省略）：{required}；\n"
        "after_apply_modifier 内 apply_modifier 必须有防递归 condition，不能只限定目标而不排除再次触发；\n"
        "on_turn_start 内 grant_extra_turn 必须有额度条件，禁止每回合无上限授予自身额外回合；\n"
        "常用事件载荷（condition 只许引用本事件下列字段）：\n" + payloads + "\n"
        "注：离场用 leave_battle（无 actor_exit）；退出击破态 exit_break_state；"
        "再动 grant_extra_turn/immediate_action；削韧 add_toughness_bar/break_damage。\n"
    )


def _enemy_required_mechanics(enemy_id: str) -> str:
    """机械编译器识别的机制结构清单（精确结构，LLM 须逐条 reproduce）.

    机械从结构化数据识别 WHAT 机制存在（event+effect+modifier），LLM 从 NL 重建
    语义。清单逐条点名防 LLM 偷工漏机制（pilot 实证复杂怪漏 hook）。
    """
    try:
        from hsr_nous.adapters.enemy_ability import AbilityCompiler
        from hsr_nous.pipeline.enemies.loader import (
            get_enemy_skills, get_enemy_ability_sources)
        out = AbilityCompiler(str(enemy_id), get_enemy_skills(str(enemy_id)),
                              get_enemy_ability_sources(str(enemy_id)),
                              level=80).compile_enemy()
    except Exception:
        return ""
    summon_lines = [json.dumps(spec, ensure_ascii=False, sort_keys=True)
                    for spec in out.get("summons") or []]
    action_lines = []
    for action in out.get("actions") or []:
        payload = {key: action[key] for key in (
            "action_id", "target_type", "damage_type", "scaling", "toughness_dmg",
            "energy_gain", "energy_grant", "available_if", "resource_gain",
        ) if key in action}
        action_lines.append(json.dumps(payload, ensure_ascii=False, sort_keys=True))
    lines = []
    for h in out.get("hooks") or []:
        ev = h.get("event")
        for e in h.get("effects") or []:
            et = e.get("effect_type")
            mod = (e.get("modifier") or {}).get("modifier_id") or ""
            tag = f"{ev} → {et}" + (f"（{mod}）" if mod else "")
            payload = {}
            for key in ("target", "condition", "dynamic_key", "amount", "roll_key", "event_id",
                        "lock_id", "resource_id", "summon_id", "summon_group", "position",
                        "queue_mode", "modifier"):
                if key in e and e[key] is not None:
                    payload[key] = e[key]
            if payload:
                tag += "；参数=" + json.dumps(payload, ensure_ascii=False, sort_keys=True)
            if tag not in lines:
                lines.append(tag)
    if not summon_lines and not action_lines and not lines:
        return ""
    actions_note = ("必建行动清单（target_type 须对齐；action_id 可用原始或正式可读 ID，"
                    "但 actions/hooks/policy 引用必须一致；数值与 NL 描述核对）：\n"
                    + "\n".join(f"- {t}" for t in action_lines)) if action_lines else ""
    hooks_note = ("必建机制结构清单（机械编译器从结构化数据识别，下列每条机制一个不许缺——"
                  "对拍逐条点名，漏一条打回；用 NL 描述理解每条语义后建模）：\n"
                  + "\n".join(f"- {t}" for t in lines)) if lines else ""
    summons_note = ("必建召唤物定义（完整放入顶层 summons，不能只写 summon 效果）：\n"
                    + "\n".join(f"- {t}" for t in summon_lines)) if summon_lines else ""
    return "\n".join(part for part in (actions_note, hooks_note, summons_note) if part)


def _enemy_draft_prompt(enemy_id: str, anchors: Optional[List[Path]]) -> str:
    from hsr_nous.ops.annotator.nodes import _PITFALLS
    nl, required = _enemy_nl_block(enemy_id)
    req_note = ("必建技能清单（下列技能/被动一个不许缺——攻击落 actions，被动/触发落 hooks）：\n"
                + "\n".join(f"- {r}" for r in required)) if required else ""
    mech_note = _enemy_required_mechanics(enemy_id)
    try:
        from hsr_nous.pipeline.enemies.loader import calc_enemy_stats
        bs = calc_enemy_stats(str(enemy_id), level=80)
        base_note = (f"base_stats 必须照此实值填（不许全 0/占位）：hp={bs.get('hp')} "
                     f"atk={bs.get('atk')} def={bs.get('def_')} spd={bs.get('spd')} "
                     f"max_toughness={bs.get('max_toughness')} effect_res={bs.get('effect_res', 0)}")
    except Exception:
        base_note = "base_stats 须填实值（hp/atk/def/spd/max_toughness），不许全 0。"
    return (
        f"把敌人 {enemy_id} 的机制写成 DSL YAML 敌人模板（照锚范例格式）。\n"
        f"机制结构以米游社官方描述为准；倍率以当前变体结构化参数为锚，Fandom 页面数值交叉核对；"
        f"冲突如实标待核，不跨变体覆盖。\n"
        f"{base_note}\n"
        f"condition 自身判等用 `$self.actor_id`（不是 self）；事件目标用 `$event.target`/`$event.source`。\n"
        f"官方未覆盖的机制标待收，不脑补。\n\n{nl}\n\n{req_note}\n\n{mech_note}\n\n"
        f"## 锚范例\n{_enemy_anchor_block(anchors)}\n\n"
        "只输出 YAML 本体（首行 enemy_id，完整模板：enemy_id/name/level/base_stats/"
        "weakness/actions/hooks/policy），不写解释。action_type 用 canonical 词表"
        "（basic/skill/ultimate/follow_up）；hooks 用事件总线契约（on_action/on_turn_start/"
        "after_being_hit/on_break 等）+ effect 原语（apply_modifier/deal_damage/gain_energy/"
        "actor_exit 等）。policy.sequence 必须非空（按行动偏好列 action_id，无偏好按 id 升序）。\n"
        "## 敌人 DSL schema 硬约束（违反必被编译闸打回）\n"
        "- hook 合法键：event/condition/effects/target_filter/trigger_limit/accumulated/"
        "flush_triggers。**target 不在 hook 层**——target 写在每个 effect 内部。\n"
        "- effect 合法键：effect_type/target/apply_chance/modifier/amount/...（target 在此层，"
        "取值 self/$event.target/$event.source/all_enemies/all_allies 等）。\n"
        "- 事件载荷按事件区分：on_action/on_turn_start 用 $event.actor；after_being_hit/"
        "before_take_damage/on_break 用 $event.target（受击者）/$event.source（攻击者），"
        "**on_break 无 $event.actor**。condition 引用载荷外字段必炸。\n"
        "- action 合法键：action_id/name/action_type/target_type/damage_type/scaling/"
        "toughness_dmg/energy_gain/energy_grant/available_if 等，**不含 notes**。\n"
        "- 逐 effect 语法（混淆必炸）：apply_modifier 带 modifier 子块（modifier_id/name/"
        "modifier_type/stat_effects/duration/max_stack/stack_mode/dispellable）；"
        "**remove_modifier 只带 modifier_id（字符串），不带 modifier 子块**；"
        "deal_damage 带 damage_type/scaling_atk 或 scaling_hp/toughness_dmg；"
        "gain_energy/set_energy 带 amount；summon 带 summon_id/position；"
        "顶层 summons 必须登记每个 summon_id 对应定义，不能只写 summon 效果。\n"
        "set_dynamic_value 必须同时给非空 dynamic_key 和 amount，禁止只写键名或只写 effect_type；"
        "loop_effects 的 effects 必须是数组，count 与 condition 只能二选一；"
        "stack_mode 仅允许 refresh/replace/replace_keep_duration/set/multiple/independent；"
        "action/modifier/dynamic/summon/resource 的 ID 必须用有含义的正式键，"
        "禁止待收/待核/unknown/TBD 等占位 ID；未知机制省略对应 effect 并在顶层 notes 标待收，"
        "不许用 0 冒充未知数值，数值字段写 amount 而不是 value。effect.target 不写 ally_single，"
        "单体事件目标用 $event.target。\n"
        "YAML 卫生：① 含特殊字符字符串双引号；② 禁 null/空值（缺数据注释标待收）；"
        "③ 键名照锚范例词表，不认识的键不许造；④ notes 只放模板顶层。\n\n"
        + _PITFALLS + "\n\n" + _enemy_vocabulary_cheatsheet()
    )


def draft_enemy_llm_node(enemy_id: str, llm, workdir: Path,
                         anchors: Optional[List[Path]] = None) -> Node:
    from hsr_nous.ops.annotator.nodes import _EVIDENCE_RULES, _prompt_salt, _strip_code_fence
    prompt = _enemy_draft_prompt(str(enemy_id), anchors)

    def fn(_inputs: Dict[str, Any]) -> str:
        return _strip_code_fence(llm(system=_EVIDENCE_RULES, prompt=prompt, max_tokens=16000))
    return Node("draft", fn, deps=("data_pull", "crosscheck"), service="llm_api", kind="llm",
                salt=_prompt_salt(prompt.encode()))


def _revise_enemy_llm_node(n: int, enemy_id: str, llm, src_dep: str,
                           anchors: Optional[List[Path]]) -> Node:
    from hsr_nous.ops.annotator.nodes import _EVIDENCE_RULES, _prompt_salt, _strip_code_fence

    def fn(inputs: Dict[str, Any]) -> str:
        prev = inputs[src_dep]
        prompt = (_enemy_draft_prompt(str(enemy_id), anchors)
                  + f"\n\n## 上一稿被闸打回，逐条修错处，保留正确机制（不许只改注释不动错行）\n"
                  f"错误输出：\n{prev.get('err', '')}\n\n上一稿：\n{prev.get('tpl', '')}\n\n"
                  "只输出修正后的完整 YAML 本体。")
        return _strip_code_fence(llm(system=_EVIDENCE_RULES, prompt=prompt, max_tokens=16000))
    return Node(f"revise{n}", fn, deps=(src_dep,), service="llm_api", kind="llm",
                salt=_prompt_salt(_enemy_draft_prompt(str(enemy_id), anchors).encode()))


def _enemy_compile_check(tpl_text: str, enemy_id: str, workdir: Path) -> tuple[bool, str]:
    path = _stage_candidate(str(enemy_id), tpl_text, workdir)
    try:
        from hsr_nous.sim.compile import compile_encounter
        compile_encounter(_probe_build(), _probe_stage(str(enemy_id)),
                          template_roots=_roots(workdir))
        return True, ""
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def compile_gate_enemy_llm_node(n: int, enemy_id: str, llm, budget: int,
                                workdir: Path, src_dep: str,
                                staging_root: Optional[Path] = None,
                                anchors: Optional[List[Path]] = None) -> Node:
    def fn(inputs: Dict[str, Any]) -> Dict[str, Any]:
        tpl = inputs[src_dep]
        ok, err = _enemy_compile_check(tpl, str(enemy_id), workdir)
        return {"ok": ok, "tpl": tpl, "err": err, "path": str(workdir / "enemies")}

    def shape(value: Dict[str, Any]):
        if value["ok"]:
            return (_smoke_gate_enemy_llm_node(n, enemy_id, llm, budget, workdir,
                                               staging_root, anchors),)
        if n < budget:
            nxt = n + 1
            return (_revise_enemy_llm_node(nxt, enemy_id, llm, f"compile{n}", anchors),
                    compile_gate_enemy_llm_node(nxt, enemy_id, llm, budget, workdir,
                                                f"revise{nxt}", staging_root, anchors))
        return (_human_queue_node(str(enemy_id), "compile 预算耗尽", f"compile{n}"),)
    return Node(f"compile{n}", fn, deps=(src_dep,), service="compile", kind="gate", shape=shape, salt=_enemy_gate_salt())


def _smoke_gate_enemy_llm_node(n: int, enemy_id: str, llm, budget: int, workdir: Path,
                               staging_root: Optional[Path],
                               anchors: Optional[List[Path]]) -> Node:
    def fn(inputs: Dict[str, Any]) -> Dict[str, Any]:
        prev = inputs[f"compile{n}"]
        try:
            turns, err = _smoke_battle(str(enemy_id), workdir)
            if err:
                raise RuntimeError(err)
            return {"ok": True, "tpl": prev["tpl"], "err": "", "path": prev["path"]}
        except Exception as exc:
            return {"ok": False, "tpl": prev["tpl"],
                    "err": f"{type(exc).__name__}: {exc}", "path": prev["path"]}

    def shape(value: Dict[str, Any]):
        if value["ok"]:
            return (golden_diff_enemy_llm_node(n, enemy_id, llm, budget, workdir,
                                               staging_root, anchors),)
        if n < budget:
            nxt = n + 1
            return (_revise_enemy_llm_node(nxt, enemy_id, llm, f"smoke{n}", anchors),
                    compile_gate_enemy_llm_node(nxt, enemy_id, llm, budget, workdir,
                                                f"revise{nxt}", staging_root, anchors))
        return (_human_queue_node(str(enemy_id), "smoke 预算耗尽", f"smoke{n}"),)
    return Node(f"smoke{n}", fn, deps=(f"compile{n}",), service="compile", kind="gate", shape=shape, salt=_enemy_gate_salt())


def _mechanical_mismatches(enemy_id: str, tpl_text: str) -> List[str]:
    """机械编译器对拍：行动覆盖、hook 结构及关键参数逐项核对."""
    from collections import Counter
    import re

    try:
        doc = yaml.safe_load(tpl_text)
    except yaml.YAMLError as e:
        return [f"YAML 解析失败：{e}"]
    if not isinstance(doc, dict):
        return ["YAML 本体不是 mapping"]
    from hsr_nous.pipeline.enemies.loader import get_enemy_skills, get_enemy_ability_sources
    mech = AbilityCompiler(str(enemy_id), get_enemy_skills(str(enemy_id)),
                           get_enemy_ability_sources(str(enemy_id)), level=80).compile_enemy()

    def freeze(value):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)

    def action_sig(actions):
        return Counter(str(a.get("target_type") or "single") for a in actions or [])

    def format_actions(actions):
        return "; ".join(f"{target_type}×{count}"
                         for target_type, count in sorted(actions.items()))

    llm_actions = action_sig(doc.get("actions"))
    mech_actions = action_sig(mech.get("actions"))
    out: List[str] = []
    missing_actions = mech_actions - llm_actions
    if missing_actions:
        out.append("漏行动（行动数量或 target_type 与机械结构不一致）："
                   + format_actions(missing_actions))
    extra_actions = llm_actions - mech_actions
    if extra_actions:
        out.append("待核行动（LLM 稿多出行动，或 target_type 与机械结构不一致）："
                   + format_actions(extra_actions))

    defined_action_ids = {str(action.get("action_id") or "") for action in doc.get("actions") or []}
    referenced_action_ids = {str(action_id) for action_id in (doc.get("policy") or {}).get("sequence") or []}
    for hook in doc.get("hooks") or []:
        condition = str(hook.get("condition") or "")
        if "$event.actor == $self.actor_id" not in condition:
            continue
        referenced_action_ids.update(
            match[1] for match in re.findall(r"\$event\.action_id\s*==\s*(['\"])(.*?)\1", condition))
    undefined_action_ids = sorted(referenced_action_ids - defined_action_ids)
    if undefined_action_ids:
        out.append("漏行动定义（policy/hooks 引用了未定义 action_id）："
                   + "; ".join(undefined_action_ids))

    llm_summons = Counter(freeze(spec) for spec in doc.get("summons") or [])
    mech_summons = Counter(freeze(spec) for spec in mech.get("summons") or [])
    missing_summons = mech_summons - llm_summons
    if missing_summons:
        out.append("漏召唤物（顶层 summons 定义缺失或与机械结构不一致）："
                   + "; ".join(sorted(missing_summons)))
    extra_summons = llm_summons - mech_summons
    if extra_summons:
        out.append("待核召唤物（LLM 稿有、机械无，或定义不一致）："
                   + "; ".join(sorted(extra_summons)))

    identity_keys = (
        "target", "condition", "dynamic_key", "roll_key", "event_id", "lock_id",
        "resource_id", "summon_id", "summon_group", "position", "queue_mode", "modifier",
    )

    def normalize_action_refs(value, actions):
        text = str(value)
        for index, action in enumerate(actions or []):
            action_id = str(action.get("action_id") or "")
            if action_id:
                text = re.sub(r"(['\"])" + re.escape(action_id) + r"\1",
                              f'"action_{index}"', text)
        return text

    def hook_sig(hooks, actions):
        sig = {}
        for hook in hooks or []:
            for effect in hook.get("effects") or []:
                key = (hook.get("event"), effect.get("effect_type"))
                identity = [("hook_condition", freeze(normalize_action_refs(
                    hook.get("condition"), actions)))]
                identity.extend(
                    (field, freeze(normalize_action_refs(effect[field], actions)
                                   if field == "condition" else effect[field]))
                    for field in identity_keys if field in effect)
                sig.setdefault(key, Counter())[tuple(identity)] += 1
        return sig

    llm_sig = hook_sig(doc.get("hooks"), doc.get("actions"))
    mech_sig = hook_sig(mech.get("hooks"), mech.get("actions"))
    missing_types = sorted(mech_sig.keys() - llm_sig.keys())
    if missing_types:
        out.append("漏机制（机械编译器有、LLM 稿无——必建清单缺口，逐条补 hooks）："
                   + "; ".join(f"{ev}/{et}" for ev, et in missing_types))
    extra_types = sorted(llm_sig.keys() - mech_sig.keys())
    if extra_types:
        out.append("待核（LLM 稿有、机械无——可能机械死钩或 LLM 多建，人工/实测裁决，不硬炸）："
                   + "; ".join(f"{ev}/{et}" for ev, et in extra_types))

    parameter_conflicts = []
    for key in sorted(mech_sig.keys() & llm_sig.keys()):
        for identity in (mech_sig[key] - llm_sig[key]):
            fields = ", ".join(f"{field}={value}" for field, value in identity)
            parameter_conflicts.append(f"{key[0]}/{key[1]}（{fields}）")
    if parameter_conflicts:
        out.append("参数冲突（同一事件/效果的 hook 条件、目标、标识或 modifier 不一致）："
                   + "; ".join(parameter_conflicts))
    return out


def golden_diff_enemy_llm_node(n: int, enemy_id: str, llm, budget: int, workdir: Path,
                               staging_root: Optional[Path],
                               anchors: Optional[List[Path]]) -> Node:
    def fn(inputs: Dict[str, Any]) -> Dict[str, Any]:
        prev = inputs[f"smoke{n}"]
        mismatches = _mechanical_mismatches(str(enemy_id), prev["tpl"])
        # 结构/参数冲突喂回 LLM 核对，预算耗尽转待审；机械不冒充自然语言语义真理。
        # 「待核」（LLM 有机械无）不硬炸，记报告交实测。
        hard = [m for m in mismatches if m.startswith(("漏机制", "漏行动", "漏召唤物", "参数冲突"))]
        if hard:
            err = ("机械对拍发现结构或参数冲突（机械从结构化数据识别，供参考；语义以 NL 描述为准，"
                   "逐条核对并修正，无法确认的保留待审）：\n" + "\n".join(hard))
            return {"ok": False, "tpl": prev["tpl"], "err": err,
                    "path": prev["path"], "review_notes": mismatches}
        return {"ok": True, "tpl": prev["tpl"], "err": "",
                "path": prev["path"], "review_notes": mismatches}

    def shape(value: Dict[str, Any]):
        if value["ok"]:
            return (finalize_enemy_llm_node(enemy_id, staging_root, f"golden{n}"),)
        if n < budget:
            nxt = n + 1
            return (_revise_enemy_llm_node(nxt, enemy_id, llm, f"golden{n}", anchors),
                    compile_gate_enemy_llm_node(nxt, enemy_id, llm, budget, workdir,
                                                f"revise{nxt}", staging_root, anchors))
        return (_human_queue_node(str(enemy_id), "golden 对拍预算耗尽", f"golden{n}"),)
    return Node(f"golden{n}", fn, deps=(f"smoke{n}", "data_pull"), service="compile",
                kind="gate", shape=shape, salt=_enemy_gate_salt())


def finalize_enemy_llm_node(enemy_id: str, staging_root: Optional[Path] = None,
                            golden_dep: str = "golden1") -> Node:
    def fn(inputs: Dict[str, Any]) -> Dict[str, Any]:
        prev = inputs[golden_dep]
        official = inputs["data_pull"]
        root = Path(staging_root) if staging_root else annotator_dir() / "staging_root"
        staging = root / "enemies"; notes = root / "notes"
        staging.mkdir(parents=True, exist_ok=True); notes.mkdir(parents=True, exist_ok=True)
        safe = str(official["name"]).replace("•", "_").replace("·", "_").replace("/", "_")
        path = staging / f"{enemy_id}_{safe}.yaml"
        path.write_text(prev["tpl"], encoding="utf-8")
        evidence = notes / f"{enemy_id}.json"
        evidence.write_text(json.dumps({
            "id": str(enemy_id), "mode": "llm_nl_multi_source",
            "sources": ["miyoushe_official", "fandom_en"],
            "golden": "机械编译器对拍（结构/参数冲突硬闸）；真实客户端 golden 后置",
            "review_notes": prev.get("review_notes") or [],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"staging": str(path), "notes": str(evidence), "review": "ready_for_human"}
    return Node("finalize", fn, deps=(golden_dep, "data_pull"))
