"""对拍共享件：optimizer 驱动 + 我方对局 harness + 各角色场景构造与面板常数。

由 tests/crosscheck/* 抽出（原先测试文件互相 import）。三方比对口径见
scripts/crosscheck/crosscheck.mts；REL_TOL 是引擎与 optimizer 的比对容差。
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict

import pytest

from hsr_nous.sim.compile import compile_encounter
from hsr_nous.sim.engine import CombatEngine
from hsr_nous.sim.pipeline import MODE_EXPECTED
from hsr_nous.sim.policy_api import ScriptedPolicy
from hsr_nous.sim.state import Modifier
from hsr_nous.sim_schema.action import Action
from hsr_nous.sim_schema.actor import Actor, StatBlock
from hsr_nous.sim_schema.encounter import Encounter, TerminationConfig
from tests._template_materialize import TEST_TEMPLATE_ROOTS


AC_ATK = 698.544          # 黄泉白值


HT_ATK = 582.12           # 黑塔白值（人工 fixture 模板终审值）


Z = 0.5 * 0.9 * 1.025     # 防御区 0.5 × 未击破 0.9 × 期望暴击 1.025（抗性区 1.0）


_POLICY = {"name": "p", "action_rules": [
    {"condition": "true", "action": "skill", "priority": 50},
    {"condition": "true", "action": "basic", "priority": 0}]}


def _acheron_ult(eng):
    st = eng.state.actors["1308"]
    st.resources["slashed_dream"] = 9.0
    ult = next(a for a in eng.actions_by_actor["1308"] if a.action_id == "130803")
    assert eng._fire_ultimate(st, ult) is True


def _cast(eng, owner, aid, *, target="e1"):
    st = eng.state.actors[owner]
    a = next(x for x in eng.actions_by_actor[owner] if x.action_id == aid)
    tgt = eng.state.actors[target]
    eng.decision.select_target = lambda actor_state, action_type, candidates, engine: (
        tgt if tgt in candidates else (candidates[0] if candidates else None))
    eng._execute_action(st, a)
    eng.bus.emit("on_action", {
        "actor": owner, "action_type": a.action_type, "action_id": aid,
        "target_type": a.target_type, "target": tgt.actor.actor_id,
        "sp_consumed": eng._last_sp_consumed,
        "actor_type": st.actor.actor_type}, eng.state)


def _dummy(aid, element, *, hp=1e9, n=1):
    return [{"actor_id": f"e{i+1}" if n > 1 else aid, "name": f"假人{i+1}", "hp": hp,
             "spd": 100, "atk": 1000, "def": 1000, "max_toughness": 9999,
             "weakness": [element]} for i in range(n)]


def _events(eng):
    """逐段伤害记录仪：on_hp_decrease 有序事件流（amount=结算后扣血值）."""
    log = []
    eng.bus.subscribe("on_hp_decrease", lambda et, payload, ctx: log.append(dict(payload)))
    return log


def _hit_amounts(log, *, source, target="e1"):
    return [e["amount"] for e in log
            if e.get("reason") == "hit" and e.get("source") == source
            and e.get("target") == target]


def _cast_hits(eng, log, owner, aid, *, target="e1"):
    """施放行动并取该来源对 target 的命中段（_cast + _hit_amounts 两行套式）."""
    _cast(eng, owner, aid, target=target)
    return _hit_amounts(log, source=owner, target=target)


def _inc_log(eng):
    """治疗记录仪：on_hp_increase 有序事件流（amount=实回值）."""
    log = []
    eng.bus.subscribe("on_hp_increase", lambda et, p, ctx: log.append(dict(p)))
    return log


def _inject(eng, actor_id, modifier_id, stat_effects):
    """对拍注入件：把双方都已知的我方未实现项以 modifier 等价挂上（隔离其余全链——
    注入后全等 ⇒ 差值恰来自该未实现项；不注入 ⇒ 钉 divergence 倍数）."""
    st = eng.state.actors[actor_id]
    st.modifiers[modifier_id] = Modifier(
        modifier_id=modifier_id, name=f"对拍注入·{modifier_id}", modifier_type="buff",
        duration=0, dispellable=False, stat_effects=stat_effects)


def _knots(eng, aid, stacks):
    eng._apply_modifier(eng.state.actors[aid], Modifier(
        modifier_id="CRIMSON_KNOT", name="绯红结", modifier_type="debuff",
        stacks=stacks, max_stack=9, duration=0, dispellable=False))


def _stage(enemies):
    return {"stage": {"stage_id": "s", "enemies": enemies,
                      "termination": {"mode": "fixed_av", "max_action_value": 1500}}}


LV_COEF = 7535.107                               # 欢愉等级系数 Lv.80（rulebook 在册）


# 火花 1501（火，ATK 倍率；行迹 crit 0.12/0.133/elation 0.28 已并入）
SP_ATK, SP_HP, SP_DEF, SP_SPD = 640.332, 1047.816, 460.845, 107


SP_CR, SP_CD, SP_EL = 0.17, 0.633, 0.28


# 银狼LV.999 1506（虚数；行迹 crit 0.147/spd+9/elation 0.1）
SW_ATK, SW_HP, SW_DEF, SW_SPD = 388.08, 1047.816, 654.885, 119


SW_CR, SW_CD, SW_EL = 0.197, 0.5, 0.1


# 开拓者•欢愉 8009/8010（雷；行迹 crit 0.27（含大行迹 0.15）/0.133/atk_pct 0.28）
TB_ATK_W = 465.696


TB_CR_W, TB_CR, TB_CD = 0.17, 0.32, 0.633        # 对方钉 0.17+自带 0.15=0.32


# 爻光 1502（物理；行迹 crit 0.187/spd+9/elation 0.1 + 大行迹 CD+60%）
YG_ATK, YG_HP, YG_DEF, YG_SPD = 465.696, 1241.856, 654.885, 110


YG_CR, YG_CD, YG_EL = 0.237, 1.1, 0.1


def _pin_banger(eng, cid, value):
    """好活当赏合并值钉值（条目清空重发——2 回合计时不在本波观察窗）."""
    st = eng.state.actors[cid]
    st.banger_entries.clear()
    if value:
        eng._gain_resource(st, "certified_banger", value)


def _pin_pool_gain(eng, cid, value):
    """笑点池钉值（_gain_resource 统发——palette 族（1501）on_resource_gain 重烘同步）."""
    st = eng.state.actors[cid]
    eng._gain_resource(st, "punchline", value - eng.state.punchline)


def _pin_elation(eng, cid, *, pool=30.0, banger=60.0):
    """欢愉双资源钉值：笑点池 + 好活当赏."""
    _pin_pool_gain(eng, cid, pool)
    _pin_banger(eng, cid, banger)


def _pm(p: float) -> float:
    """笑点乘区 1+5p/(p+240)（双方同式——formula 层已互对）."""
    return 1 + 5 * p / (p + 240)


def _tm_yaoguang(**cond):
    c = {"certifiedBanger": True, "consumesSkillPoints": True,
         "yaoguangAhaInstant": False, "teammateCertifiedBangerStacks": 60,
         "skillZoneActive": False, "teammateElationValue": 0.1,
         "ultResPenBuff": False, "woesWhisperVulnerability": False,
         "e1DefPen": True, "e2ZoneSpdBuff": True, "e6Merrymaking": True}
    c.update(cond)
    return {"character_id": "1502", "eidolon": 0, "path": "Elation",
            "element": "physical", "conditionals": c}


RT_ATK = 776.16            # 真理医生白值（fixture 终审值）


RT_CR, RT_CD = 0.17, 0.5   # cr 含行迹 flat 0.12（修正①）


RT_HP, RT_DEF, RT_SPD = 1047.816, 460.845, 103


RT_TRACE_ATK_PCT = 0.28    # 行迹攻击力节点（trace_stat_effects）


def _clean_knots(eng, wearer: str | None = None):
    """黄泉行迹 1 开局结（+5 残梦 + 随机敌 5 结——官方机制）隔离：负面计数类装备
    对拍要求负面件数 = 注入数，开局结摘除（连带的 117 翻倍三件——开局结经引擎
    施加会正规触发翻倍钩——同步摘除回空白 slate；叠加/翻倍由测试自重演）."""
    for st in eng.state.actors.values():
        st.modifiers.pop("CRIMSON_KNOT", None)
    if wearer:
        for mid in [m for m in eng.state.actors[wearer].modifiers if "DOUBLE" in m]:
            eng.state.actors[wearer].modifiers.pop(mid)


def _inject_debuffs(eng, target: str, n: int, *, mtype: str = "debuff",
                    source: str = "", via_engine: bool = False):
    """对拍注入负面件：直写（不触发钩——隔离翻倍族对照）或经引擎（触发
    after_apply_modifier——117 翻倍钩的正规激发口，source_id 指装备者）."""
    for i in range(n):
        mod = Modifier(
            modifier_id=f"XC_{mtype.upper()}_{i}", name=f"对拍负面{i}",
            modifier_type=mtype, duration=0, dispellable=False, source_id=source)
        if via_engine:
            eng._apply_modifier(eng.state.actors[target], mod)
        else:
            eng.state.actors[target].modifiers[mod.modifier_id] = mod


def _opt(character_id: str, action: str, element: str, self_path: str, *,
         eidolon: int = 0, conditionals: dict | None = None,
         base: dict, attacker: dict, equipment: dict | None = None,
         enemy: dict | None = None, teammate_paths: list | None = None):
    sc = {
        "kind": "character", "character_id": character_id, "eidolon": eidolon,
        "action": action, "element": element, "conditionals": conditionals or {},
        "base": base, "attacker": attacker, "self_path": self_path,
        "enemy": enemy or {"level": 80, "damage_resistance": 0.0,
                           "weakness_broken": False, "count": 1},
    }
    if teammate_paths:
        sc["teammate_paths"] = teammate_paths
    if equipment:
        sc["equipment"] = equipment
    return sc


def _ult(eng, owner: str, action_id: str, energy: float):
    st = eng.state.actors[owner]
    st.current_energy = energy
    ult = next(a for a in eng.actions_by_actor[owner] if a.action_id == action_id)
    assert eng._fire_ultimate(st, ult) is True


def _eff(eng, aid):
    return eng.pipeline.effective_stats(eng.state.actors[aid])


def _eff_spd(eng, aid):
    return eng.pipeline.effective_stats(eng.state.actors[aid])["spd"]


def _fragile_toughness(element: str):
    """当次击破模子（韧性 10——23000 E8 先例）."""
    return [{"actor_id": "e1", "name": "假人", "hp": 1e9, "spd": 100, "atk": 1000,
             "def": 1000, "max_toughness": 10, "weakness": [element]}]


def _lc(lc_id: str, path: str, conditionals: dict, sup: int = 1):
    return {"light_cone": {"id": lc_id, "superimposition": sup, "path": path,
                           "conditionals": conditionals}}


def _low_hp_enemy(element: str):
    """跨线追击模子（520/1000 半血上一刀跨线——黑塔 115 先例）."""
    return [{"actor_id": "e1", "name": "假人", "hp": 1000.0, "spd": 100, "atk": 1000,
             "def": 1000, "max_toughness": 9999, "weakness": [element]}]


def _relic(set_id: str, pieces: int, conditionals: dict):
    return {"relic_sets": [{"id": set_id, "pieces": pieces,
                            "conditionals": conditionals}]}


def _break_amounts(log, source):
    """击破段日志（reason='break' 域——_hit_amounts 只收 'hit' 域）."""
    return [e["amount"] for e in log
            if e.get("reason") == "break" and e.get("source") == source]


def _emit(eng, event, payload):
    """合成事件补发（wave-1 先例——hook 通道缺口处的等价事件手发）."""
    eng.bus.emit(event, payload, eng.state)


def _hits_of(log, *, source, action_type):
    """按 action_type 过滤的直伤段（'hit' 域——skill/follow_up/basic 分流）."""
    return [e["amount"] for e in log
            if e.get("reason") == "hit" and e.get("source") == source
            and e.get("action_type") == action_type]


# 击破基准（我方口径：3767.5533×scaling×(0.5+maxToughness/40)×def0.5——
# 对方 kind=character 不出击破段，击破段一律我方 vs 手算单钉）
BREAK_BASE_10 = 3767.5533 * (0.5 + 10 / 40) * 0.5          # scaling=1.0，韧性 10


# 杰帕德 1104（冰；行迹 def 0.125/冰伤 0.224——B-TR① 已回填 fixture；Grit 防转攻 0.35）
GP_ATK_W, GP_HP, GP_DEF_W, GP_SPD = 543.312, 1397.088, 654.885, 92


GP_CZ = 1 + 0.05 * 0.5                          # 1.025


GP_ICE = 0.224


# 虎克 1109（火；行迹 atk 0.28/暴伤 0.133——B-TR① 已回填 fixture）
HK_ATK_W, HK_HP, HK_DEF, HK_SPD = 617.4, 1340.64, 352.8, 94


HK_CD = 0.5 + 0.133                             # 0.633


# 桑博 1108（风；行迹 atk 0.28——B-TR① 已回填 fixture；EHR/RES 节点不伤）
SA_ATK_W, SA_HP, SA_DEF, SA_SPD = 617.4, 1023.12, 396.9, 102


SA_CZ = 1 + 0.05 * 0.5                          # 1.025


def _turn_start(eng, actor):
    """回合开始事件（杰帕德 Grit/DoT 跳伤族——on_turn_start 钩唯一入口）."""
    eng.bus.emit("on_turn_start", {"actor": actor}, eng.state)


# 托帕&账账 1112（火；行迹 火伤 0.224/暴击 0.12——B-TR② 已回填 fixture；无攻击节点）
TP_ATK_W, TP_HP, TP_DEF, TP_SPD = 620.928, 931.392, 412.335, 110


TP_CR, TP_CD = 0.05 + 0.12, 0.5                 # 0.17


TP_FIRE = 0.224


# 刃 1205 B1（风；行迹 生命+28%/暴击 0.12/效果抵抗 0.10——B-TR③ 已回填 fixture）
BL_HP_W, BL_ATK_W, BL_DEF, BL_SPD = 1358.28, 543.312, 485.1, 97


BL_CR, BL_CD = 0.05 + 0.12, 0.5               # 0.17


# 罗刹 1203（虚数；行迹 攻击+28%/生命+18%/防御+12.5%——B-TR③ 已回填 fixture）
LC_ATK_W, LC_HP_W, LC_DEF_W, LC_SPD = 756.756, 1280.664, 363.825, 101


LC_CZ = 1 + 0.05 * 0.5                        # 1.025


# 云璃 1221（物理；行迹 攻击 0.28/生命 0.18/暴击 0.067——B-TR④ 已回填 fixture）
YL_HP_W, YL_ATK_W, YL_DEF, YL_SPD = 1358.28, 679.14, 460.845, 94


YL_CR, YL_CD = 0.05 + 0.067, 0.5              # 0.117


def _arm_enemy(eng, aid="e1", *, element="physical"):
    """假人注入攻击行动（e2e 先例同模——stage inline 敌无 actions 键，编译后直注）."""
    from hsr_nous.sim_schema.action import Action
    eng.actions_by_actor = {**eng.actions_by_actor, aid: [Action(
        action_id="e_hit", name="重击", action_type="basic", target_type="single",
        damage_type=element, scaling=[{"atk": 1.0}], toughness_dmg=10)]}


REL_TOL = 1e-4


def assert_parity(ours, theirs, hand, *, hit=0, msg=None):
    """三方对拍断言块：对方第 hit 段 vs 手算 + 我方 vs 对方命中段（rel=REL_TOL）.

    ours 可为命中段列表（取第 hit 段）或标量；msg 可给单条断言消息，或
    (对方 vs 手算, 双方互对) 两条分别给。
    """
    got = ours[hit] if isinstance(ours, (list, tuple)) else ours
    hit_damage = theirs["hits"][hit]["damage"]
    msg_theirs, msg_ours = msg if isinstance(msg, tuple) else (msg, msg)
    assert hit_damage == pytest.approx(hand, rel=REL_TOL), msg_theirs
    assert got == pytest.approx(hit_damage, rel=REL_TOL), msg_ours


def _require_optimizer_driver() -> Path:
    """确保驱动 bundle 存在（源码更新则重打）；仅缺环境才 skip，构建失败上抛.

    单一来源：构建逻辑=oracle_report.ensure_driver（Windows 可执行入口解析在
    其 rolldown_cmd——.bin 无扩展名 shim 是 POSIX 脚本，Windows 直 exec 即
    OSError，2026-10-17 全量回归 660 errors 根因）。
    """
    from hsr_nous.ops.annotator.oracle_report import ensure_driver
    if shutil.which("node") is None:
        pytest.skip("node 不可用，跳过 optimizer 对拍")
    driver = ensure_driver()
    if driver is None:
        pytest.skip("external/hsr-optimizer 依赖未安装（无 rolldown），跳过对拍")
    return driver


def run_optimizer(driver: Path, scenario: Dict[str, Any]) -> Dict[str, Any]:
    """node 子进程跑驱动，拿 {damage, breakdown}."""
    proc = subprocess.run(
        ["node", str(driver)],
        input=json.dumps(scenario), capture_output=True, text=True, check=True,
        encoding="utf-8", errors="replace",
    )
    return json.loads(proc.stdout)


CY_ATK_W = 620.9280000000001                    # 刻律德菈白值


CY_WIND = 0.224                                 # 行迹风伤


PH_ATK, PH_HP, PH_DEF, PH_SPD = 582.12, 1435.896, 703.395, 99


PH_CR, PH_CD = 0.17, 0.873


Z_CY = 0.5 * 0.9 * 1.5                          # 见者 CR 1.05 封顶 1.0 → 期望 1.5


def _ult_at(eng, owner, aid, energy, target):
    """对友方终结技（131303 族）：钉能量 + select_target 覆写指目标后实打."""
    st = eng.state.actors[owner]
    st.current_energy = energy
    ult = next(a for a in eng.actions_by_actor[owner] if a.action_id == aid)
    tgt = eng.state.actors[target]
    eng.decision.select_target = lambda actor_state, action_type, candidates, engine: (
        tgt if tgt in candidates else (candidates[0] if candidates else None))
    assert eng._fire_ultimate(st, ult) is True


# 遐蝶 1407（量子，生命倍率）
CA_HP, CA_ATK, CA_DEF, CA_SPD = 1629.936, 523.908, 485.1, 95


CA_CR, CA_CD, CA_Q = 0.237, 0.633, 0.144


EV_CR, EV_CD = 0.587, 0.633                      # CR 含天黑黑 35% 烘焙


# 长夜月 1413（冰，生命倍率）
EV_HP_W = 1319.472


def _fire_ult(eng, owner, aid, *, energy=None, resource=None, target=None):
    """钉资源开大（能量槽 / 特殊充能 resource / ally_single 终结技 target 选择器）."""
    st = eng.state.actors[owner]
    if energy is not None:
        st.current_energy = energy
    if resource is not None:
        rid, val = resource
        st.resources[rid] = val
    if target is not None:
        tgt = eng.state.actors[target]
        eng.decision.select_target = lambda actor_state, action_type, candidates, engine: (
            tgt if tgt in candidates else (candidates[0] if candidates else None))
    ult = next(a for a in eng.actions_by_actor[owner] if a.action_id == aid)
    assert eng._fire_ultimate(st, ult) is True


def _make_logged(compiled):
    """引擎 + 时间序伤害日志：setup **前**订阅（登记序先于 hook 引擎——嵌套伤害
    （结爆/追击族由 hook 在外层命中事件内联发）按"因先于果"落地；setup 后订阅会
    因果倒序（hook 先跑、记录仪后收外层事件），逐段比对必须用本件）."""
    eng = CombatEngine.from_compiled(compiled, mode=MODE_EXPECTED, initial_energy_ratio=0.0)
    log = _events(eng)
    eng.setup()
    return eng, log


SP_CD_P30 = SP_CD + 0.8                          # palette 池≥10 → 0.08×10


TB_ATK = TB_ATK_W * 1.28                         # 596.09088


def _el(mult: float, src: float, cz: float, *, el: float, mm: float = 0.0,
        fd: float = 0.0, vuln: float = 0.0, res: float = 1.0) -> float:
    """欢愉伤害期望：纯倍率×等级系数×(1+elation)×笑点乘区×期望暴击区×防御区 0.5×未击破 0.9
    ×抗区×易伤区×final 区×增笑区（elation_dmg_boost/dmg_red/true_dmg 中性不列入——
    结构差公式层已钉）."""
    return (LV_COEF * mult * (1 + el) * _pm(src) * (1 + mm) * cz
            * 0.5 * 0.9 * res * (1 + vuln) * (1 + fd))


def _opt_silver_wolf(action: str, *, cond: dict | None = None):
    c = {"godmodePlayer": False, "certifiedBanger": True, "punchlineStacks": 30,
         "certifiedBangerStacks": 60, "hiddenMmr": 120, "spdToElation": True,
         "e1Vulnerability": True, "e4PunchlineBoost": True, "e6Merrymake": True,
         "e6ResPen": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1506", "eidolon": 0,
            "action": action, "element": "imaginary", "conditionals": c,
            "base": {"atk": SW_ATK, "hp": SW_HP, "def": SW_DEF, "spd": SW_SPD},
            "attacker": {"atk": SW_ATK, "hp": SW_HP, "def": SW_DEF, "spd": SW_SPD,
                         "cr": SW_CR, "cd": SW_CD, "elation": SW_EL},
            "self_path": "Elation",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_sparxie(action: str, *, cond: dict | None = None, enemy_count: int = 1,
                 atk: float = SP_ATK):
    c = {"enhancedBasic": False, "punchlineStacks": 30, "certifiedBangerStacks": 60,
         "engagementFarmingStacks": 0, "certifiedBanger": True, "atkToElation": True,
         "punchlineCritDmg": True, "e1PunchlineResPen": True, "e2ThrillStacks": 4,
         "e4UltElation": True, "e6ResPen": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1501", "eidolon": 0,
            "action": action, "element": "fire", "conditionals": c,
            "base": {"atk": atk, "hp": SP_HP, "def": SP_DEF, "spd": SP_SPD},
            "attacker": {"atk": atk, "hp": SP_HP, "def": SP_DEF, "spd": SP_SPD,
                         "cr": SP_CR, "cd": SP_CD, "elation": SP_EL},
            "self_path": "Elation",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": enemy_count}}


def _opt_yaoguang(action: str, *, cond: dict | None = None,
                  teammates: list | None = None, character_id: str = "1502",
                  action_char: str | None = None):
    """爻光主 C 场景（teammates 槽预留给组队矩阵——主 C 换人时经 character_id 覆写）."""
    c = {"punchlineStacks": 30, "certifiedBangerStacks": 90, "skillZoneActive": False,
         "ultResPenBuff": False, "certifiedBanger": True, "yaoguangAhaInstant": False,
         "woesWhisperVulnerability": False, "traceSpdElation": True,
         "e1DefPen": True, "e2ZoneSpdBuff": True, "e6Merrymaking": True}
    c.update(cond or {})
    sc = {"kind": "character", "character_id": character_id, "eidolon": 0,
          "action": action, "element": "physical", "conditionals": c,
          "base": {"atk": YG_ATK, "hp": YG_HP, "def": YG_DEF, "spd": YG_SPD},
          "attacker": {"atk": YG_ATK, "hp": YG_HP, "def": YG_DEF, "spd": YG_SPD,
                       "cr": YG_CR, "cd": 0.5, "elation": YG_EL},
          "self_path": "Elation",
          "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                    "count": 1}}
    if teammates is not None:
        sc["teammates"] = teammates
    return sc


def _solo_build(cid, *, eidolon: int = 0, extra_members: list | None = None):
    member = {"character_template": cid, "level": 80}
    if eidolon:
        member["eidolon"] = eidolon
    return {"build": {"team": [member] + list(extra_members or []), "policy": _POLICY}}


def _sw_cr(mmr: float) -> float:
    """Hidden MMR CR 转模（stat_exprs：min(mmr×0.004, 1−无条件件 CR)——MMR≤200.75 域）."""
    return SW_CR + min(mmr * 0.004, 1 - SW_CR)


ZR = 0.5 * 0.9 * (1 + RT_CR * RT_CD)   # 真理医生基准防御×未击破×期望暴击


def _acheron_opt(action: str, *, equipment=None, atk=AC_ATK, enemy=None,
                 conditionals=None, extra_attacker=None):
    cond = {"crimsonKnotStacks": 9, "nihilityTeammatesBuff": False,
            "e1EnemyDebuffed": False, "thunderCoreStacks": 0,
            "stygianResurgeHitsOnTarget": 6, "e4UltVulnerability": True,
            "e6UltBuffs": True}
    cond.update(conditionals or {})
    return _opt("1308", action, "thunder", "Nihility", conditionals=cond,
                base={"atk": atk, "hp": 1125.432, "def": 436.59, "spd": 101},
                attacker={**{"atk": atk, "hp": 1125.432, "def": 436.59, "spd": 101,
                             "cr": 0.05, "cd": 0.5}, **(extra_attacker or {})},
                equipment=equipment, enemy=enemy)


def _compiled(build, element: str, enemies=None):
    return compile_encounter(build, _stage(enemies or _dummy("e1", element)),
                             template_roots=TEST_TEMPLATE_ROOTS)


def _herta_opt(action: str, *, equipment=None, atk=HT_ATK, enemy=None,
               conditionals=None, extra_attacker=None):
    cond = {"fuaStacks": 1, "techniqueBuff": False, "targetFrozen": False,
            "enemyHpGte50": False, "enemyHpLte50": False,
            "e2TalentCritStacks": 0, "e6UltAtkBuff": True}
    cond.update(conditionals or {})
    return _opt("1013", action, "ice", "Erudition", conditionals=cond,
                base={"atk": atk, "hp": 952.56, "def": 396.9, "spd": 100},
                attacker={**{"atk": atk, "hp": 952.56, "def": 396.9, "spd": 100,
                             "cr": 0.05, "cd": 0.5}, **(extra_attacker or {})},
                equipment=equipment, enemy=enemy)


def _member_build(template: str, *, lc: str | None = None, sup: int = 1,
                  set_id: str | None = None, pieces: int = 0,
                  relics: dict | None = None):
    member = {"character_template": template, "level": 80}
    if lc:
        member["light_cone_template"] = lc
        member["light_cone"] = {"superimposition": sup}
    if set_id:
        member["relics"] = {f"slot{i}": {"set_id": set_id} for i in range(pieces)}
    if relics is not None:
        member["relics"] = relics
    return {"build": {"team": [member], "policy": _POLICY}}


def _rt_panel(lc_atk: float = 0.0) -> float:
    """真理医生终值面板 atk = (角色+光锥白值) × (1 + 行迹 28%)."""
    return (RT_ATK + lc_atk) * (1 + RT_TRACE_ATK_PCT)


# 击杀测试双敌模子（e2 脆皮——21027 早餐先例）
def _kill_enemies(element: str):
    return _dummy("e1", element) + [
        {"actor_id": "e2", "name": "假人2", "hp": 100.0, "spd": 100, "atk": 1000,
         "def": 1000, "max_toughness": 9999, "weakness": [element]}]


def _member_build2(lc: str, teammate: str):
    """双成员 build（23014 月蚀需队友受击载体——队友只承事件不出手）."""
    return {"build": {"team": [
        {"character_template": "1408", "level": 80,
         "light_cone_template": lc, "light_cone": {"superimposition": 1}},
        {"character_template": teammate, "level": 80},
    ], "policy": _POLICY}}


BREAK_BASE_10_PHY = BREAK_BASE_10 * 2.0                    # 物理 scaling=2.0


BREAK_BASE_10_WIND = BREAK_BASE_10 * 1.5                   # 风 scaling=1.5


def _cy_opt(action: str, *, lc_atk: float = 0.0, equipment=None,
            extra_attacker=None, teammates=None, cond=None):
    """刻律德菈对方场景（_opt_cerydra 装备/队友扩展版——本波同谐光锥载体；
    LC 白值并入 base（ATK_P 换算基数），行迹 18% 钉面板（对方无此角色条件件
    通道——与 _opt_cerydra 同口径））."""
    c = {"spdBuff": True, "crBuff": True, "atkToCd": True,
         "e2DmgBoost": True, "e4UltDmg": True, "e6Buffs": True}
    c.update(cond or {})
    white = CY_ATK_W + lc_atk
    base = {"atk": white, "hp": 1358.2800000000002, "def": 485.1, "spd": 99}
    sc = {"kind": "character", "character_id": "1412", "eidolon": 0,
          "action": action, "element": "wind", "conditionals": c,
          "base": base,
          "attacker": {**base, "atk": white * 1.18,
                       "hp": 1358.2800000000002 * 1.1,
                       "cr": 0.05, "cd": 0.5, "element_boost": CY_WIND,
                       **(extra_attacker or {})},
          "self_path": "Harmony",
          "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                    "count": 1}}
    if teammates is not None:
        sc["teammates"] = teammates
    if equipment is not None:
        sc["equipment"] = equipment
    return sc


def _summon_nw(eng):
    """实打 140703 → 死龙在场（遗世冥域 res_pen 0.2 + 怒啸 0.1—— remembrance 先例）."""
    _fire_ult(eng, "1407", "140703", resource=("newbud", 34000.0))
    assert "1407_netherwing" in eng.state.actors


def _sunday_skill(eng, target: str):
    """星期日 131302 指队友 → 摘除战技/天赋污染件（增伤 30%/CR 20%）回空白
    slate（_clean_knots 先例——121/126 只留套装件）."""
    _cast(eng, "1313", "131302", target=target)
    for mid in ("SUNDAY_SKILL_DMG", "SUNDAY_TALENT_CR"):
        eng.state.actors[target].modifiers.pop(mid, None)


def _team_build2(wearer: str, lc: str, teammate: str):
    """双成员 build（队友只承事件不出手——23014 先例）."""
    return {"build": {"team": [
        {"character_template": wearer, "level": 80,
         "light_cone_template": lc, "light_cone": {"superimposition": 1}},
        {"character_template": teammate, "level": 80},
    ], "policy": _POLICY}}


def _ally(aid="ally", *, atk=1500.0, element="physical"):
    """inline 辅手队友（满机制模板队友的干净替代）."""
    return {"actor_id": aid, "name": "辅手", "inline": True,
            "base_stats": {"atk": atk, "spd": 90, "hp": 3000, "max_energy": 100},
            "actions": [{"action_id": f"{aid}_basic", "name": "普攻", "action_type": "basic",
                         "target_type": "single", "damage_type": element,
                         "scaling": [{"atk": 1.0}], "toughness_dmg": 10}]}


GP_DEF = GP_DEF_W * 1.125                       # 736.745625


HK_ATK = HK_ATK_W * 1.28                        # 790.272


HK_CZ = 1 + 0.05 * HK_CD                        # 1.03165


SA_ATK = SA_ATK_W * 1.28                        # 790.272


TP_ATK = TP_ATK_W                               # 620.928（行迹无 atk 节点）


TP_CZ = 1 + TP_CR * TP_CD                       # 1.085


BL_CZ = 1 + BL_CR * BL_CD                     # 1.085


BL_HP = BL_HP_W * 1.28                        # 1738.5984


LC_ATK = LC_ATK_W * 1.28                      # 968.64768


LC_DEF = LC_DEF_W * 1.125                     # 409.303125


LC_HP = LC_HP_W * 1.18                        # 1511.18352


YL_ATK = YL_ATK_W * 1.28                      # 869.2992


YL_CZ = 1 + YL_CR * YL_CD                     # 1.0585


YL_CZ_PARRY = 1 + YL_CR * (YL_CD + 1.0)       # 1.1755（Parry 反击暴伤+1.0）


def _dummy_atk(aid, element, *, hp=1e9):
    """带攻击行动的假人（云璃反击驱动——克拉拉 R-CL1 先例：注入后 actions[0] 必攻）."""
    return _dummy(aid, element, hp=hp)


def _fire_ult_yunli(eng):
    _fire_ult(eng, "1221", "122103", energy=120.0)
    assert "YUNLI_PARRY" in eng.state.actors["1221"].modifiers


@pytest.fixture(scope="session")
def optimizer_driver() -> Path:
    return _require_optimizer_driver()


CY_ATK = CY_ATK_W * 1.18                        # 行迹 atk_pct 0.18 后 = 732.69504


Z_PH = 0.5 * 0.9 * (1 + PH_CR * PH_CD)          # 白厄基准区 = 0.5167845


def _opt_phainon(action: str, *, eidolon: int = 0, cond: dict | None = None,
                 teammates: list | None = None, enemy_count: int = 1):
    """对方白厄场景：E0 中性钉死（变身/行迹层数/cdBuff/sustain 按场配）."""
    c = {"transformedState": False, "enhancedSkillType": 0,   # 0=FOUNDATION
         "atkBuffStacks": 1, "cdBuff": False, "sustainDmgBuff": False,
         "spdBuff": False, "cyreneSpecialEffect": False,
         "e1Buffs": True, "e2ResPen": True, "e6TrueDmg": True}
    c.update(cond or {})
    sc = {"kind": "character", "character_id": "1408", "eidolon": eidolon,
          "action": action, "element": "physical", "conditionals": c,
          "base": {"atk": PH_ATK, "hp": PH_HP, "def": PH_DEF, "spd": PH_SPD},
          "attacker": {"atk": PH_ATK, "hp": PH_HP, "def": PH_DEF, "spd": PH_SPD,
                       "cr": PH_CR, "cd": PH_CD},
          "self_path": "Destruction",
          "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                    "count": enemy_count}}
    if teammates is not None:
        sc["teammates"] = teammates
    return sc


EV_HP = EV_HP_W * 1.18                           # 1556.97696（行迹 hp_pct 0.18）


Z_CA_CRIT = 1 + CA_CR * CA_CD                    # 1.150021


def _opt_castorice(action: str, *, cond: dict | None = None,
                   teammates: list | None = None, enemy_count: int = 1):
    c = {"buffPriority": 1, "memospriteActive": False, "spdBuff": True,
         "talentDmgStacks": 0, "memoSkillEnhances": 1, "memoTalentHits": 6,
         "teamDmgBoost": False, "memoDmgStacks": 0, "cyreneSpecialEffect": False,
         "e1EnemyHp50": True, "e6Buffs": True}
    c.update(cond or {})
    sc = {"kind": "character", "character_id": "1407", "eidolon": 0,
          "action": action, "element": "quantum", "conditionals": c,
          "base": {"atk": CA_ATK, "hp": CA_HP, "def": CA_DEF, "spd": CA_SPD},
          "attacker": {"atk": CA_ATK, "hp": CA_HP, "def": CA_DEF, "spd": CA_SPD,
                       "cr": CA_CR, "cd": CA_CD, "element_boost": CA_Q},
          "self_path": "Remembrance",
          "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                    "count": enemy_count}}
    if teammates is not None:
        sc["teammates"] = teammates
    return sc


Z_SP = 0.5 * 0.9 * (1 + SP_CR * SP_CD_P30)       # 0.5596245（池 30 场基准）


def _opt_tb(action: str, *, cid: str = "8009", cond: dict | None = None,
            atk: float = TB_ATK, cd: float = TB_CD):
    c = {"certifiedBanger": True, "punchlineStacks": 30, "certifiedBangerStacks": 60,
         "ultCdBuff": False, "atkToElation": True, "e2UltElation": False,
         "e4Vulnerability": True, "e6CritDmg": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": cid, "eidolon": 0,
            "action": action, "element": "thunder", "conditionals": c,
            "base": {"atk": atk, "hp": 1086.624, "def": 630.63, "spd": 106},
            "attacker": {"atk": atk, "hp": 1086.624, "def": 630.63, "spd": 106,
                         "cr": TB_CR_W, "cd": cd},
            "self_path": "Elation",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _solo_compiled(cid, *, enemies, extra_members: list | None = None):
    return compile_encounter(_solo_build(cid, extra_members=extra_members), _stage(enemies),
                             template_roots=TEST_TEMPLATE_ROOTS)


def _ratio_opt(action: str, *, equipment=None, lc_atk=0.0, cr=RT_CR, cd=RT_CD,
               spd=RT_SPD, enemy=None, conditionals=None, extra_attacker=None):
    """真理医生对方场景：E0 双开关钉 0（映射表见模块 docstring）；面板 atk 含行迹 28%."""
    cond = {"enemyDebuffStacks": 0, "summationStacks": 0}
    cond.update(conditionals or {})
    white = RT_ATK + lc_atk
    atk = {**{"atk": _rt_panel(lc_atk), "hp": RT_HP, "def": RT_DEF, "spd": spd,
              "cr": cr, "cd": cd}, **(extra_attacker or {})}
    return _opt("1305", action, "imaginary", "Hunt", conditionals=cond,
                base={"atk": white, "hp": RT_HP, "def": RT_DEF, "spd": RT_SPD},
                attacker=atk, equipment=equipment, enemy=enemy)


def _pha_opt(action: str, *, lc_atk: float = 0.0, equipment=None, cond=None,
             extra_attacker=None, enemy=None):
    """对方白厄场景：E0 中性钉死（同 _opt_phainon）+ 装备块/光锥白值并入.

    行迹 atk_pct 0.5 走**对方角色条件件**（atkBuffStacks=1 → ATK_P×白值——
    与 wave-1 同口径，不钉面板；重复钉=双倍计入）；光锥属性段 ATK% 族
    （21019/21033 族）才钉 extra_attacker.atk = 白值×(1+属性段).
    """
    white = PH_ATK + lc_atk
    sc = _opt_phainon(action, cond=cond, enemy_count=(enemy or {}).get("count", 1))
    sc["base"] = {"atk": white, "hp": PH_HP, "def": PH_DEF, "spd": PH_SPD}
    sc["attacker"] = {**{"atk": white, "hp": PH_HP, "def": PH_DEF,
                         "spd": PH_SPD, "cr": PH_CR, "cd": PH_CD},
                      **(extra_attacker or {})}
    if enemy:
        sc["enemy"] = enemy
    if equipment:
        sc["equipment"] = equipment
    return sc


def _ca_opt(action: str, *, lc_hp: float = 0.0, equipment=None, cond=None,
            teammates=None, extra_attacker=None):
    """遐蝶对方场景（_opt_castorice 装备扩展版；死龙在场场 memospriteActive/
    teamDmgBoost 钉 true 为默认——遗世冥域 res_pen 0.2+怒啸 0.1 两侧同；
    LC 生命白值并入 hp 面板——普攻 0.5×HP 基数消费通道）."""
    c = {"memospriteActive": True, "teamDmgBoost": True}
    sc = _opt_castorice(action, cond=c, teammates=teammates)
    sc["base"]["hp"] = CA_HP + lc_hp
    sc["attacker"]["hp"] = CA_HP + lc_hp
    sc["attacker"].update(extra_attacker or {})
    if equipment is not None:
        sc["equipment"] = equipment
    return sc


def _opt_gepard(action: str):
    c = {"e4TeamResBuff": True}
    return {"kind": "character", "character_id": "1104", "eidolon": 0,
            "action": action, "element": "ice", "conditionals": c,
            "base": {"atk": GP_ATK_W, "hp": GP_HP, "def": GP_DEF, "spd": GP_SPD},
            "attacker": {"atk": GP_ATK_W, "hp": GP_HP, "def": GP_DEF, "spd": GP_SPD,
                         "cr": 0.05, "cd": 0.5, "element_boost": GP_ICE},
            "self_path": "Preservation",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_hook(action: str, *, cond: dict | None = None):
    c = {"enhancedSkill": False, "targetBurned": False}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1109", "eidolon": 0,
            "action": action, "element": "fire", "conditionals": c,
            "base": {"atk": HK_ATK_W, "hp": HK_HP, "def": HK_DEF, "spd": HK_SPD},
            "attacker": {"atk": HK_ATK, "hp": HK_HP, "def": HK_DEF, "spd": HK_SPD,
                         "cr": 0.05, "cd": HK_CD},
            "self_path": "Destruction",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_sampo(action: str, *, cond: dict | None = None):
    c = {"tickCoefficient": 1, "targetDotTakenDebuff": False,
         "skillExtraHits": 4, "targetWindShear": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1108", "eidolon": 0,
            "action": action, "element": "wind", "conditionals": c,
            "base": {"atk": SA_ATK_W, "hp": SA_HP, "def": SA_DEF, "spd": SA_SPD},
            "attacker": {"atk": SA_ATK, "hp": SA_HP, "def": SA_DEF, "spd": SA_SPD,
                         "cr": 0.05, "cd": 0.5, "effect_hit": 0.18},
            "self_path": "Nihility",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_topaz(action: str, *, cond: dict | None = None, elemental_weak: bool = False):
    c = {"enemyProofOfDebtDebuff": False, "numbyEnhancedState": False,
         "e1DebtorStacks": 2}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1112", "eidolon": 0,
            "action": action, "element": "fire", "conditionals": c,
            "base": {"atk": TP_ATK_W, "hp": TP_HP, "def": TP_DEF, "spd": TP_SPD},
            "attacker": {"atk": TP_ATK, "hp": TP_HP, "def": TP_DEF, "spd": TP_SPD,
                         "cr": TP_CR, "cd": 0.5, "element_boost": TP_FIRE},
            "self_path": "Hunt",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1, "elemental_weak": elemental_weak}}


def _bl(mult: float, *, hp: float = BL_HP, cz: float = BL_CZ, boost: float = 0.0) -> float:
    """1205 期望伤害：倍率×HP×防御区 0.5×未击破 0.9×期望暴击×增伤池."""
    return mult * hp * 0.5 * 0.9 * cz * (1 + boost)


def _opt_blade(action: str, *, cond: dict | None = None):
    c = {"enhancedStateActive": False, "hpPercentLostTotal": 0.0,
         "e1BasicUltMultiBoost": True, "e2CrBuff": True, "e4MaxHpIncreaseStacks": 2}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1205b1", "eidolon": 0,
            "action": action, "element": "wind", "conditionals": c,
            "base": {"atk": BL_ATK_W, "hp": BL_HP_W, "def": BL_DEF, "spd": BL_SPD},
            "attacker": {"atk": BL_ATK_W, "hp": BL_HP, "def": BL_DEF, "spd": BL_SPD,
                         "cr": BL_CR, "cd": BL_CD},
            "self_path": "Destruction",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_luocha(action: str, *, cond: dict | None = None):
    c = {"fieldActive": True, "e6ResReduction": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1203", "eidolon": 0,
            "action": action, "element": "imaginary", "conditionals": c,
            "base": {"atk": LC_ATK_W, "hp": LC_HP_W, "def": LC_DEF_W, "spd": LC_SPD},
            "attacker": {"atk": LC_ATK, "hp": LC_HP, "def": LC_DEF, "spd": LC_SPD,
                         "cr": 0.05, "cd": 0.5},
            "self_path": "Abundance",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_yunli(action: str, *, cond: dict | None = None):
    c = {"blockActive": False, "ultCull": True, "ultCullHits": 6,
         "counterAtkBuff": False, "e1UltBuff": True, "e2DefShred": True,
         "e4ResBuff": True, "e6Buffs": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1221", "eidolon": 0,
            "action": action, "element": "physical", "conditionals": c,
            "base": {"atk": YL_ATK_W, "hp": YL_HP_W, "def": YL_DEF, "spd": YL_SPD},
            "attacker": {"atk": YL_ATK, "hp": YL_HP_W, "def": YL_DEF, "spd": YL_SPD,
                         "cr": YL_CR, "cd": YL_CD},
            "self_path": "Destruction",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _yl(mult: float, *, atk: float = YL_ATK, cz: float = YL_CZ) -> float:
    """1221 期望伤害：倍率×ATK×防御区 0.5×未击破 0.9×期望暴击（增伤池 1.0——
    行迹无物理节点）."""
    return mult * atk * 0.5 * 0.9 * cz


def _opt_cerydra(action: str):
    """对方刻律德菈本人场景：spdBuff/crBuff 默认开（见者 CR 100%+征服者 20 速——
    atkToCd 为 dynamic conditional 未挂驱动，攻击 732.7<2000 门控两侧同灭）."""
    base = {"atk": CY_ATK_W, "hp": 1358.2800000000002, "def": 485.1, "spd": 99}
    return {"kind": "character", "character_id": "1412", "eidolon": 0,
            "action": action, "element": "wind",
            "conditionals": {"spdBuff": True, "crBuff": True, "atkToCd": True,
                             "e2DmgBoost": True, "e4UltDmg": True, "e6Buffs": True},
            "base": base,
            "attacker": {**base, "atk": CY_ATK, "hp": 1358.2800000000002 * 1.1,
                         "cr": 0.05, "cd": 0.5, "element_boost": CY_WIND},
            "self_path": "Harmony",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": 1}}


def _opt_evernight(action: str, *, cond: dict | None = None, enemy_count: int = 1):
    c = {"buffPriority": 1, "memoTalentDmgBuff": True, "traceCritBuffs": True,
         "skillMemoCdBuff": True, "talentMemoCdBuff": False, "memoriaStacks": 0,
         "enhancedState": False, "cyreneSpecialEffect": False,
         "e1FinalDmg": True, "e2CdBuff": True, "e4Buffs": True, "e6ResPen": True}
    c.update(cond or {})
    return {"kind": "character", "character_id": "1413", "eidolon": 0,
            "action": action, "element": "ice", "conditionals": c,
            "base": {"atk": 543.312, "hp": EV_HP_W, "def": 582.12, "spd": 99},
            "attacker": {"atk": 543.312, "hp": EV_HP, "def": 582.12, "spd": 99,
                         "cr": 0.237, "cd": EV_CD},   # CR 0.237：天黑黑 35% 走对方 trace 件
            "self_path": "Remembrance",
            "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                      "count": enemy_count}}


def _gp_opt(action: str, *, equipment=None, extra_attacker=None, extra_base=None):
    """杰帕德对方场景（_opt_gepard 装备扩展版；Grit 防转攻对方 dynamic
    conversion 读钉死 def 面板——def 区改动经 base/attacker 双写）."""
    sc = _opt_gepard(action)
    sc["attacker"].update(extra_attacker or {})
    sc["base"].update(extra_base or {})
    if equipment is not None:
        sc["equipment"] = equipment
    return sc


def _lc55_opt(action: str, *, lc_atk: float = 0.0, equipment=None,
              extra_attacker=None):
    """罗刹对方场景（_opt_luocha 装备扩展版；LC 白值并入 base/attacker 双写）."""
    sc = _opt_luocha(action)
    sc["base"]["atk"] = LC_ATK_W + lc_atk
    sc["attacker"].update({"atk": (LC_ATK_W + lc_atk) * 1.28,
                           **(extra_attacker or {})})
    if equipment is not None:
        sc["equipment"] = equipment
    return sc


def _engine_damage(action: Action, n_enemies: int = 2) -> float:
    """我方引擎层：atk=2000 crit(0.5,1.0) spd=150 打 n 个默认假人，一动总伤."""
    attacker = Actor(actor_id="atk", name="攻", level=80,
                     stats=StatBlock(atk=2000, spd=150, hp=3000, max_energy=100,
                                     crit_rate=0.5, crit_dmg=1.0))
    dummies = [Actor(actor_id=f"e{i}", name=f"敌{i}", actor_type="monster", level=80,
                     stats=StatBlock(hp=1e9, spd=100, max_toughness=9999, weakness=["thunder"]))
               for i in range(n_enemies)]
    enc = Encounter(encounter_id="t", name="t", actors=[attacker] + dummies,
                    termination=TerminationConfig(mode="fixed_av", max_action_value=70.0))
    eng = CombatEngine(enc, actions_by_actor={"atk": [action]},
                       policy=ScriptedPolicy(rotation=["basic"]), mode=MODE_EXPECTED,
                       initial_sp=10, initial_energy_ratio=0.0)
    eng.setup()
    return eng.run().total_damage


def _opt_herta(action: str, *, eidolon: int = 0, conditionals: dict | None = None):
    """对方黑塔场景：E0 全开关中性钉死，按需覆盖."""
    cond = {"fuaStacks": 1, "techniqueBuff": False, "targetFrozen": False,
            "enemyHpGte50": False, "enemyHpLte50": False,
            "e2TalentCritStacks": 0, "e6UltAtkBuff": True}
    cond.update(conditionals or {})
    return {
        "kind": "character", "character_id": "1013", "eidolon": eidolon,
        "action": action, "element": "ice", "conditionals": cond,
        "base": {"atk": HT_ATK, "hp": 952.56, "def": 396.9, "spd": 100},
        "attacker": {"atk": HT_ATK, "hp": 952.56, "def": 396.9, "spd": 100,
                     "cr": 0.05, "cd": 0.5},
        "self_path": "Erudition",
        "enemy": {"level": 80, "damage_resistance": 0.0, "weakness_broken": False,
                  "count": 1},
    }


LC23007_ATK, LC21001_ATK = 582.12, 476.28
