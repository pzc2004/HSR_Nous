"""模板 e2e 套件：对局构造 / 引擎 / 手动施放 / 读状态。模板测试文件只调本件，不自造。

统一口径（各族 e2e 头注同源）：inline 装备员 atk 1000 / spd 100 / hp 3000 / max_energy 100；
假人 def 1000 → 防御区 0.5、全弱点、未击破 0.9、期望暴击区 1.025（Z = 0.5×0.9×1.025）。
"""
from __future__ import annotations

from typing import Any, Optional

from hsr_nous.sim.engine import CombatEngine
from hsr_nous.sim.pipeline import MODE_EXPECTED

from tests._builders import compile_parts, engine_of
from tests._template_materialize import TEST_TEMPLATE_ROOTS

#: 直伤链常数：防御区 × 未击破 × 期望暴击区（对 def 1000 假人、暴击 0.05/0.5）
Z = 0.5 * 0.9 * 1.025

#: 假人全弱点
WEAKNESS_ALL = ["fire", "ice", "thunder", "wind", "quantum", "imaginary", "physical"]

#: 策略：只打普攻（光锥族口径）；角色族用「战技优先、否则普攻」
POLICY_BASIC = {"name": "p", "action_rules": [{"condition": "true", "action": "basic", "priority": 0}]}
POLICY_SKILL_FIRST = {"name": "p", "action_rules": [
    {"condition": "true", "action": "skill", "priority": 50},
    {"condition": "true", "action": "basic", "priority": 0}]}

#: 行动类型 → (action_id, 名称, 削韧, 附加字段)；id 沿用各族 e2e 的既有约定
_ACTION_SPECS = {
    "basic": ("t_basic", "普攻", 10, {}),
    "skill": ("t_skill", "战技", 20, {}),
    "ultimate": ("t_ult", "终结技", 30, {"energy_cost": 100}),
    "follow_up": ("t_fua", "追加", 10, {}),
    "elation_skill": ("t_elation", "欢愉技", 0, {}),
    "assist": ("t_assist", "助战", 0, {}),
}


def action(action_type: str = "basic", *, action_id: Optional[str] = None, **over: Any) -> dict:
    """标准 inline 行动（100% ATK 单体火）：basic / skill / ultimate / follow_up，over 覆盖字段。"""
    aid, name, toughness, extra = _ACTION_SPECS[action_type]
    a = {"action_id": action_id or aid, "name": name, "action_type": action_type,
         "target_type": "single", "damage_type": "fire", "scaling": [{"atk": 1.0}],
         "toughness_dmg": toughness, **extra}
    a.update(over)
    return a


BASIC = action("basic")
SKILL = action("skill")
ULT = action("ultimate")
FUA = action("follow_up")


def wearer(lc_id: Optional[str] = None, *, sup: int = 1, path: Optional[str] = None,
           actor_id: str = "w", actions=(BASIC,), stats: Optional[dict] = None,
           element: Optional[str] = None, name: Optional[str] = None,
           relics: Optional[dict] = None) -> dict:
    """inline 装备员（lc_id=None 即不带光锥的队友；relics=relic_slots(套装, 件数)）。"""
    m = {"actor_id": actor_id, "name": name or f"装备员{actor_id}", "inline": True,
         "base_stats": {"atk": 1000, "spd": 100, "hp": 3000, "max_energy": 100, **(stats or {})},
         "actions": list(actions)}
    if lc_id is not None:
        m["light_cone_template"] = lc_id
        m["light_cone"] = {"superimposition": sup}
    if path:
        m["path"] = path
    if element:
        m["element"] = element
    if relics is not None:
        m["relics"] = relics
    return m


def hero(char_id: str, *, eidolon: int = 0, light_cone: Optional[str] = None,
         sup: int = 1, **member: Any) -> dict:
    """正典角色成员（模板 id；可带光锥）。"""
    m = {"character_template": char_id, "level": 80, **member}
    if eidolon:
        m["eidolon"] = eidolon
    if light_cone is not None:
        m["light_cone_template"] = light_cone
        m["light_cone"] = {"superimposition": sup}
    return m


def team(*members: dict, policy: Optional[dict] = None) -> dict:
    """build：成员列表 + 策略（缺省只打普攻）。"""
    return {"build": {"team": list(members), "policy": policy or POLICY_BASIC}}


def dummy(i: int = 1, *, hp: float = 1e9, max_toughness: int = 100, def_: int = 1000,
          **over: Any) -> dict:
    """第 i 个假人（e1 / e2 / …）：血牛、全弱点、防御 1000；over 覆盖字段。"""
    return {"actor_id": f"e{i}", "name": f"假人{i}", "hp": hp, "spd": 100, "atk": 1000,
            "def": def_, "max_toughness": max_toughness, "weakness": list(WEAKNESS_ALL), **over}


def stage(*enemies: dict, max_av: int = 1500) -> dict:
    """关卡：不给假人就放一个；fixed_av 终止。"""
    return {"stage": {"stage_id": "s", "enemies": list(enemies) or [dummy()],
                      "termination": {"mode": "fixed_av", "max_action_value": max_av}}}


def relic_slots(set_id: str, pieces: int) -> dict:
    """遗器件数字典：slot0…slot{pieces-1} 全挂同一套装（2 件只触发 2pc、4 件全触发）。"""
    return {f"slot{i}": {"set_id": set_id} for i in range(pieces)}


def make_engine(build: dict, st: Optional[dict] = None, *, initial_sp: int = 3) -> CombatEngine:
    """编译 + 起引擎 + setup（期望模式、初始能量 0）。"""
    eng = engine_from(compile_build(build, st), initial_sp=initial_sp)
    eng.setup()
    return eng


def relic_engine(set_id: str, pieces: int = 4, *, actions=(BASIC,), extra=(),
                 stats: Optional[dict] = None, st: Optional[dict] = None,
                 initial_sp: int = 3) -> CombatEngine:
    """带套装件数的 inline 装备员（+可选队友）→ 引擎。"""
    member = wearer(relics=relic_slots(set_id, pieces), actions=actions, stats=stats)
    return make_engine(team(member, *extra), st, initial_sp=initial_sp)


def compile_build(build: dict, st: Optional[dict] = None, *, template_roots=TEST_TEMPLATE_ROOTS):
    """只编译不启引擎（模块级 compiled fixture 用）。"""
    return compile_parts(build, st or stage(), template_roots=template_roots)


def engine_from(compiled, **kw: Any) -> CombatEngine:
    """由编译产物起引擎（缺省期望模式、初始能量 0；其余参数透传）。

    不调 `setup()`——测试常要在开战前订阅总线，由调用方自己调。
    """
    kw.setdefault("mode", MODE_EXPECTED)
    kw.setdefault("initial_energy_ratio", 0.0)
    return engine_of(compiled, **kw)


def emit(eng: CombatEngine, event: str, **payload: Any) -> None:
    """手发总线事件（契约载荷按 §23.4）。"""
    eng.bus.emit(event, payload, eng.state)


def aim(eng: CombatEngine, target_id: str):
    """把目标选择钉到 target_id（不在候选里就退回第一个）；返回目标状态。"""
    tgt = eng.state.actors[target_id]
    eng.decision.select_target = lambda actor_state, action_type, candidates, engine: (
        tgt if tgt in candidates else (candidates[0] if candidates else None))
    return tgt


def cast(eng: CombatEngine, owner: str, aid: str, target: Any = "e1") -> float:
    """手动施放：行动结算 + 补发 on_action（hook 触发域）；返回目标掉血。

    target 可以是单位 id 或 ActorState（缺省 e1）。
    """
    st = eng.state.actors[owner]
    a = next(x for x in eng.actions_by_actor[owner] if x.action_id == aid)
    tgt = aim(eng, target.actor.actor_id if hasattr(target, "actor") else (target or "e1"))
    hp0 = tgt.current_hp
    eng._execute_action(st, a)
    emit(eng, "on_action", actor=owner, action_type=a.action_type, action_id=aid,
         target_type=a.target_type, target=tgt.actor.actor_id, actor_type=st.actor.actor_type,
         sp_consumed=eng._last_sp_consumed)
    return hp0 - tgt.current_hp


def fire_ult(eng: CombatEngine, owner: str, aid: Optional[str] = None, *,
             energy: Optional[float] = None, target: str = "e1") -> float:
    """手动插队开大（ult_now 同漏斗）：能量拉满 → _fire_ultimate；返回目标掉血。"""
    st = eng.state.actors[owner]
    a = next(x for x in eng.actions_by_actor[owner]
             if (x.action_id == aid if aid else x.action_type == "ultimate"))
    tgt = aim(eng, target)
    st.current_energy = float(energy if energy is not None
                              else (a.energy_cost or st.actor.stats.max_energy))
    hp0 = tgt.current_hp
    assert eng._fire_ultimate(st, a) is True
    return hp0 - tgt.current_hp


def actor(eng: CombatEngine, aid: str):
    return eng.state.actors[aid]


def stats(eng: CombatEngine, aid: str = "w") -> dict:
    """有效面板（条件光环现场重估）。"""
    return eng.pipeline.effective_stats(eng.state.actors[aid])


def mods(eng: CombatEngine, aid: str = "w"):
    return eng.state.actors[aid].modifiers


def hp(eng: CombatEngine, aid: str = "w") -> float:
    return eng.state.actors[aid].current_hp


def energy(eng: CombatEngine, aid: str = "w") -> float:
    return eng.state.actors[aid].current_energy


def remaining(eng: CombatEngine, aid: str = "w") -> float:
    """行动条剩余行动值。"""
    return eng.scheduler._remaining[eng.scheduler._handles[aid]]


def expected_damage(atk: float, boost: float = 0.0, *, crit_rate: float = 0.05,
                    crit_dmg: float = 0.5, broken: bool = False, tgt_def: float = 1000.0,
                    def_pen: float = 0.0) -> float:
    """期望伤害手算对轴：atk×(1+增伤)×防御区×期望暴击×未击破（抗性 1.0）。"""
    cr = min(1.0, crit_rate)
    crit = cr * (1.0 + crit_dmg) + (1.0 - cr)
    def_multi = 1000.0 / (tgt_def * max(0.0, 1.0 - def_pen) + 1000.0)
    return atk * (1.0 + boost) * def_multi * crit * (1.0 if broken else 0.9)
