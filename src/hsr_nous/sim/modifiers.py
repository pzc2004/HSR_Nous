"""modifier 生命周期 + 护盾（机制层）：施加/tick 走字/驱散净化/spec 物化/护盾吸收.

从 engine.py 切出的 modifier 职责域（God-object 切分第二刀，纯搬家零逻辑改动）：
modifier 施加（硬免疫/效果命中/叠层/互斥组）、计时锚走字（owner/source 双锚 + DoT
跳伤）、dispel/purify、dict 声明物化（duration 糖解析）、护盾物化与并行吸收。
战斗状态回调全走 CombatEngine 现成方法（ModifierBook 持 engine 门面，不复制状态）；
engine 上同名方法为薄委托（tests 直调口径不变）。
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence

from hsr_nous.sim.state import BREAK_DOT_ID_PREFIX, MOON_COCOON_ID, ActorState, Modifier, ShieldInstance
from hsr_nous.sim_schema.actor import Actor
from hsr_nous.sim_schema.expression import PreparedExpression, parse

if TYPE_CHECKING:
    from hsr_nous.sim.engine import CombatEngine

#: duration dict 糖（04_modifier §4.14）的 tick_on 锚点名 → 引擎 tick_anchor 值
#: （词表镜像：build_compiler DURATION_TICK_ON——按引擎实现冻结，改一边同步另一边）
_DURATION_TICK_ON = {"$modifier.source": "source_turn_end"}

#: duration dict 糖合法键（until 已登记未落地——写了报错指路，不静默吞）
_DURATION_DICT_KEYS = frozenset({"value", "tick_on", "until"})

#: 有效速度键——面板 spd 只由这两个键经 flat/pct、转化（scaling）与覆写（override）产出
#: （pipeline._compute 各层：stat_effects/stat_exprs → Layer 1/1.5，scaling/override → Layer 2）
_SPEED_KEYS = ("spd", "spd_pct")


def _parse_duration_spec(spec: Dict[str, Any]) -> tuple[int, Optional[str]]:
    """duration 槽解析（04_modifier §4.14）：int 直给；dict 糖 {value, tick_on} → (duration, tick_anchor 覆盖).

    tick_on "$modifier.source" → source_turn_end 锚（施加者回合结束走字，见 _tick_source_modifiers）；
    until 事件到期形态未落地——报错指路，不静默吞（曾运行期 int(dict) TypeError 裸炸）。
    """
    d = spec.get("duration", 0)
    if not isinstance(d, dict):
        return int(d), None
    where = f"modifier {spec.get('modifier_id')!r} 的 duration"
    for k in d:
        if k not in _DURATION_DICT_KEYS:
            raise ValueError(f"{where} 含未知键 {k!r}（合法集合：{sorted(_DURATION_DICT_KEYS)}，见 04_modifier §4.14）")
    if "until" in d:
        raise ValueError(
            f"{where} 的 until 事件到期形态未落地（04_modifier §4.14 设计预览）——"
            "已落地形态：int 直给 / {value, tick_on}")
    tick_on = d.get("tick_on")
    if tick_on is not None and str(tick_on) not in _DURATION_TICK_ON:
        raise ValueError(
            f"{where} 的 tick_on 非法值 {tick_on!r}（合法集合：{sorted(_DURATION_TICK_ON)}，见 04_modifier §4.14）")
    anchor = _DURATION_TICK_ON[str(tick_on)] if tick_on is not None else None
    return int(d.get("value", 0)), anchor


class ModifierBook:
    """modifier 生命周期 + 护盾运行时：构造持 engine 门面，回调全走 CombatEngine 现成方法."""

    def __init__(self, engine: "CombatEngine") -> None:
        self._engine = engine

    # ------------------------------------------------------------------
    # modifier 基础层
    # ------------------------------------------------------------------

    def _apply_modifier(self, target: ActorState, mod: Modifier, *, apply_chance: Optional[float] = None) -> bool:
        """施加 modifier：硬免疫判定 → 效果命中判定（debuff 系）→ singleton_group → stack_mode 语义.

        返回是否成功挂上（免疫/抵抗则失败）.
        """
        # 硬免疫（#18.6：apply 前硬拒，与 100% 效果抵抗的概率模型语义区分）
        # 条件件（enable_if）的免疫随启用态开关——未启用=免疫不在场（青镞冷却闩族；
        # pipeline.modifier_enabled 统一判定，求值失败按不生效同 B8 口径）
        new_kind = mod.debuff_kind or ("control" if mod.control_kind else mod.modifier_type)
        if new_kind != "buff":
            for held in target.all_modifiers():
                if (new_kind in held.grants_immune
                        and self._engine.pipeline.modifier_enabled(target, held)):
                    self._engine.bus.emit("on_immune", {"modifier_id": mod.modifier_id,
                                                "target": target.actor.actor_id}, self._engine.state)
                    return False
        # 效果命中判定（§4.7：debuff/dot/control 统一按基础概率×EHR×抵抗结算）
        if mod.modifier_type in ("debuff", "dot", "control"):
            src_state = self._engine.state.actors.get(mod.source_id)
            if not self._engine._effect_application_succeeded(
                    src_state, target, apply_chance,
                    modifier_id=mod.modifier_id, label=mod.name, debuff_kind=new_kind):
                return False

        if mod.singleton_group.startswith("global:"):
            # F13：快照单位集——_remove_modifier 的 on_remove 可召唤新单位插 actors，
            # 边遍历边改 dict 会 RuntimeError 中断整局
            for other in list(self._engine.state.actors.values()):
                for old in list(other.all_modifiers()):
                    if (old.singleton_group == mod.singleton_group
                            and (other is not target or old.modifier_id != mod.modifier_id)):
                        self._remove_modifier(other, old.modifier_id, "replace")

        # singleton_group：global: 前缀全场互斥；其他组同目标互斥
        if mod.singleton_group:
            for old in list(target.all_modifiers()):
                if old.singleton_group == mod.singleton_group and old.modifier_id != mod.modifier_id:
                    self._remove_modifier(target, old.modifier_id, "replace")

        existing = target.modifiers.get(mod.modifier_id)
        if mod.stack_mode == "multiple":
            mod.stacks = max(1, min(mod.stacks, mod.max_stack))
            if existing is None:
                target.modifiers[mod.modifier_id] = mod
            else:
                existing.instances.append(mod)
        elif existing is not None:
            if mod.stack_mode in {"replace", "replace_keep_duration"}:
                if mod.stack_mode == "replace_keep_duration":
                    mod.duration = existing.duration
                if mod.stacks < 0:
                    # 负 LayerAddWhenStack 是受击等重挂路径的扣层量，允许降到 0 进入破坏分支。
                    mod.stacks = max(0, existing.stacks + mod.stacks)
                self._remove_modifier(target, mod.modifier_id, "replace")
                target.modifiers[mod.modifier_id] = mod
            elif mod.stack_mode == "set":
                # 层数设为 stacks_value，clamp 到 [1, max_stack]（无 clamp 时 0 层件=死挂）
                existing.stacks = max(1, min(int(mod.stacks_value), existing.max_stack))
                existing.duration = max(existing.duration, mod.duration)
            else:  # refresh / independent（v0.4 均视同 refresh 时长）
                existing.stacks = min(existing.stacks + mod.stacks, existing.max_stack)
                existing.duration = max(existing.duration, mod.duration)
        else:
            # 首次挂载同 clamp 到 [1, max_stack]（set/refresh 同口径——上限是硬约束：
            # 击数>声明 cap 直写族（饮月 121312 擎手 7 击——旧 cap 6 时代案例，
            # 现 cap 10）绕过 clamp 的唯一缺口）
            mod.stacks = max(1, min(mod.stacks, mod.max_stack))
            target.modifiers[mod.modifier_id] = mod
        # 条件光环在场标记（04_modifier §4.16）：HP 变化后全队速度重同步的开销闸
        # （倒置的火炬"HP≥50% 速度+40%"族——有条件件才在 HP 事件后跑 _sync_speed）
        if mod.enable_if_expr is not None or mod.stat_exprs or mod.override_exprs:
            self._engine._cond_aura_present = True
        # 事件主体 stacks/duration：multiple 额外实例事件主体=新实例 mod，
        # 其余=操作后主件——$modifier 命名空间据此读实例值，旧恒读 primary 致额外实例
        # 事件读到主件层数/时长
        subject = (mod if mod.stack_mode == "multiple" and existing is not None
                   else target.modifiers.get(mod.modifier_id, mod))
        self._engine.bus.emit("after_apply_modifier", {
            "modifier_id": mod.modifier_id, "modifier_type": mod.modifier_type,
            "stat": sorted(set(mod.stat_effects) | set(mod.scaling_effects)
                           | set(mod.override_effects) | set(mod.override_exprs)),
            "target": target.actor.actor_id, "source": mod.source_id,
            "behavior_flags": list(mod.behavior_flags),
            "stacks": subject.stacks, "duration": subject.duration}, self._engine.state)
        self._sync_speed(target, changed=(mod, existing) if existing is not None else (mod,))
        return True

    @staticmethod
    def _touches_speed(m: Modifier) -> bool:
        """该件自身是否产出速度（flat/pct/转化/覆写/表达式任一通道带速度键）."""
        return any(k in d for d in (m.stat_effects, m.scaling_effects, m.override_effects,
                                    m.stat_exprs, m.override_exprs) for k in _SPEED_KEYS)

    @classmethod
    def _speed_dynamic(cls, m: Modifier) -> bool:
        """该件是否让有效速度依赖「自身挂摘」以外的东西.

        带速度键且带条件门控/表达式/转化：条件随战场状态开关（别的件挂摘也可能翻转它），
        转化随源属性变——这类件在场时任何挂摘都须全队重算。
        """
        return cls._touches_speed(m) and bool(
            m.enable_if_expr is not None or m.stat_exprs or m.override_exprs or m.scaling_effects)

    def _speed_dynamic_live(self) -> bool:
        """场上是否有速度动态件——扫实际挂载态，不做增量记账（存档恢复/深拷贝回溯等旁路
        写 modifiers 时也不会漂）.

        另把「速度光环挂在阵亡/放逐持有者身上」也算动态：光环辐射随持有者存活/放逐开关
        （engine 光环提供者按 alive/banished 过滤），持有者状态一变、别人的有效速度就变，
        而那一刻不一定有碰速度的件挂摘。
        """
        for st in self._engine.state.actors.values():
            for m in st.modifiers.values():
                for x in (m, *m.instances):
                    if self._speed_dynamic(x):
                        return True
                    if (x.effect_scope == "team" and (not st.alive or st.banished)
                            and self._touches_speed(x)):
                        return True
        return False

    def _sync_speed(self, target: ActorState,
                    *, changed: Optional[Sequence[Modifier]] = None) -> None:
        """有效速度同步到调度器（速度类 modifier 挂上/摘除后行动序才生效）.

        历史缺口：有效速度（effective_stats.spd）变化从未传给调度器——速度 buff 在行动序上
        曾是"死"的（on_speed_change 无人调用）。此处为唯一接线点。

        `changed` = 本次挂/摘涉及的件（`None` = 非挂摘入口，如 HP 事件）。它们都不碰速度、
        且场上没有速度动态件时，任何单位的有效速度都不可能变（面板 spd = 白值 + 速度键件的
        flat/pct/转化/覆写），直接跳过全队重算——实测全队重算占 effective_stats 调用近六成，
        而九成以上挂摘与速度无关。
        """
        if self._engine.scheduler is None:
            return
        if (changed is not None and not any(self._touches_speed(m) for m in changed)
                and not self._speed_dynamic_live()):
            return
        # 光环（scope=team）与敌方属性覆写同样影响调度——同步全体存活单位。
        for st in self._engine.state.actors.values():
            if not st.alive or st.actor.actor_id not in self._engine.scheduler._handles:
                continue
            handle = self._engine.scheduler.handle_of(st.actor.actor_id)
            new_spd = self._engine.pipeline.effective_stats(st)["spd"]
            old_spd = self._engine.scheduler.spd_of(handle, new_spd)
            if abs(new_spd - old_spd) > 1e-9:
                self._engine.scheduler.on_speed_change(st.actor, old_spd, new_spd)

    def dispel(self, target: ActorState, max_count: int = 1) -> int:
        """驱散（解除敌方增益）：LIFO 摘 dispellable 的 buff 系."""
        removed = 0
        for mod in reversed(list(target.all_modifiers())):
            if removed >= max_count:
                break
            if mod.modifier_type in ("buff",) and mod.dispellable:
                self._remove_modifier(target, mod.modifier_id, "dispel")
                removed += 1
        if removed:
            self._engine.state.log.append(f"AV{self._engine.state.clock:.1f}: {target.actor.name} 被驱散 {removed} 个增益")
        return removed

    def purify(self, target: ActorState, max_count: int = 1) -> int:
        """净化（解除我方负面）：LIFO 摘 dispellable 的 debuff/dot/control 系."""
        removed = 0
        for mod in reversed(list(target.all_modifiers())):
            if removed >= max_count:
                break
            if mod.modifier_type in ("debuff", "dot", "control") and mod.dispellable:
                self._remove_modifier(target, mod.modifier_id, "purify")
                removed += 1
        if removed:
            self._engine.state.log.append(f"AV{self._engine.state.clock:.1f}: {target.actor.name} 被净化 {removed} 个负面")
        return removed

    def _remove_modifier(self, target: ActorState, modifier_id: str, reason: str = "expire") -> None:
        """按名整组摘除（主实例 + 全部额外实例）；级联走 `_removal_cascade` 单源."""
        removed = target.modifiers.pop(modifier_id, None)
        if removed is not None:
            self._removal_cascade(target, modifier_id, [removed, *removed.instances], reason,
                                  fully_removed=True, death_mod=removed)

    def _removal_cascade(self, target: ActorState, modifier_id: str,
                         instances: List[Modifier], reason: str, *,
                         fully_removed: bool, death_mod: Modifier) -> None:
        """摘除后级联单源：反向摘盾 → 逐实例 on_remove/事件 → 连带摘载体 → 同步速度 → 负血复检.

        两条摘除路径共用（整组 `_remove_modifier` / 单实例 `_remove_instance`），差异只在
        「是否完全摘除」与「发事件的实例集合」——旧两处各抄一份级联，已漂移过（多实例
        提升时护盾被误删）。护盾/载体级联仅在组**完全摘除**时执行：组仍有存活实例时
        护盾属整组共享，不能随单个到期实例删掉（否则剩存实例无盾）。
        """
        gone: List[Any] = []
        if fully_removed:
            # 反向摘盾：关联件（modifier_id）或载体（shield_id）任一消失，护盾实例一并移除。
            # InitShield 载体≠关联件（shield_id=INIT_SHIELD 载体、modifier_id=Shell 关联件），
            # 旧只按 modifier_id 删 → 摘载体留孤儿盾（永久残留）。
            gone = [s for s in target.shields
                    if s.modifier_id == modifier_id or s.shield_id == modifier_id]
            target.shields = [s for s in target.shields
                              if s.modifier_id != modifier_id and s.shield_id != modifier_id]
        for instance in instances:
            payload = {
                "modifier_id": modifier_id, "reason": reason, "target": target.actor.actor_id,
                "source": instance.source_id,
                "behavior_flags": list(instance.behavior_flags),
            }
            for eff in instance.on_remove:
                self._engine._run_hook_effect(target, eff, payload)
            self._engine.bus.emit("after_remove_modifier", {
                "modifier_id": modifier_id, "reason": reason, "target": target.actor.actor_id,
                "source": instance.source_id,
                "behavior_flags": list(instance.behavior_flags)}, self._engine.state)
        # 载体与关联件不同件时连带摘载体，不留孤儿载体（has_modifier 仍 1 但无盾）
        for cid in {s.shield_id for s in gone if s.shield_id and s.shield_id != modifier_id}:
            if cid in target.modifiers:
                self._remove_modifier(target, cid, reason)
        self._sync_speed(target, changed=instances)
        if fully_removed:
            self._recheck_negative_hp_death(target, death_mod)

    def _recheck_negative_hp_death(self, target: ActorState, mod: Modifier) -> None:
        """负血放行件完全摘除后复检死亡（复查 B#37，两摘件路径共用）.

        allow_negative_hp 件在场时 _check_death 前置放行（HP 可负、存活）；件被驱散/
        到期完全摘除后，若 HP≤0 须重走死亡单漏斗——旧两路径均无复检 → HP≤0 仍 alive。
        仅完全摘除触发（multiple 组仍有存活实例时保护未结束）；_check_death 自身再查
        剩余 allow_negative_hp 件，且 alive=False 时早返回，无递归。
        """
        if mod.allow_negative_hp and target.alive and target.current_hp <= 0:
            self._engine._check_death(target, mod.source_id)

    def _remove_instance(self, target: ActorState, mod: Modifier, reason: str = "expire") -> None:
        """摘除单个实例（multiple 逐实例到期）；主实例到期且有额外实例时提升首个额外实例.

        级联走 `_removal_cascade` 单源；护盾/载体级联仅在该 modifier 组**完全摘除**时
        执行——组仍有存活实例（promoted 或额外实例）时护盾属整组共享。
        """
        primary = target.modifiers.get(mod.modifier_id)
        fully_removed = False
        if primary is mod:
            if mod.instances:
                promoted = mod.instances.pop(0)
                promoted.instances = mod.instances
                target.modifiers[mod.modifier_id] = promoted
            else:
                target.modifiers.pop(mod.modifier_id, None)
                fully_removed = True
        elif primary is not None and mod in primary.instances:
            primary.instances.remove(mod)
        else:
            return
        self._removal_cascade(target, mod.modifier_id, [mod], reason,
                              fully_removed=fully_removed, death_mod=mod)

    def _tick_dots(self, actor_state: ActorState) -> None:
        """A 类结算：回合开始 DOT 跳伤."""
        # 同一携带者的整批 DoT 跳伤 = 一次伤害事件（月茧同时致死批处理域）
        with self._engine._damage_event():
            for mod in actor_state.all_modifiers():
                if mod.modifier_type != "dot":
                    continue
                self._settle_one_dot(actor_state, mod)
                if not actor_state.alive:
                    break  # 尸体不跳后续 DoT（与主循环/_run_turn 的 dead-skip 同口径）

    def trigger_dots(self, actor_state: ActorState, *, scope: str = "all",
                     dot_element: str = "", ratio: float = 1.0, source_id: str = "") -> None:
        """强制结算目标 DoT（trigger_dot effect——卡芙卡"立即触发持续伤害"族）：

        与自然跳伤共用 `_settle_one_dot` 单漏斗——**不消耗 duration**（额外触发非走字），
        on_dot_retrigger 照发（23.4：自然/强制同 payload 实发集）。
        选择性过滤（缺省全结=旧行为不变）：
        - scope="all"（缺省）全部 DoT；scope="self" 仅 source_id==source_id（触发者）
          施加的；scope=其他字符串按 modifier_id 精确匹配只结指定件
        - dot_element 非空时窄化为该跳伤属性（与 modifier 的 dot_element 字段精确匹配，
          与 scope 叠加=AND——卢卡「只引爆裂伤」族首实例，2026-10-12 由 element 改名对齐）
        ratio=引爆比例（缺省 1.0 全额——「立即产生原伤害 X%」族：引爆值=ratio×正典跳伤值，
        break_damage 的 ratio 槽同构）
        """
        with self._engine._damage_event():
            for mod in actor_state.all_modifiers():
                if mod.modifier_type != "dot":
                    continue
                if scope == "self":
                    if str(mod.source_id) != source_id:
                        continue
                elif scope != "all" and mod.modifier_id != scope:
                    continue
                if dot_element and str(mod.dot_element) != dot_element:
                    continue
                self._settle_one_dot(actor_state, mod, ratio=ratio)
                if not actor_state.alive:
                    break

    def _settle_one_dot(self, actor_state: ActorState, mod: Any, *, ratio: float = 1.0) -> None:
        """单件 DoT 结算单漏斗（自然跳伤与强制触发共用）：管线跳伤 → 护盾层 → 扣血/事件/死亡检查.

        ratio：引爆比例（缺省 1.0=全额，自然跳伤/旧全结路径逐比特不变）。<1 为「引爆原
        DoT 的 X%」族：settle 按全额跳伤扣血（route dot/bleed hp_deduct），未引爆部退回
        本体——恰降 ratio×跳伤值，护盾/事件/账目全按 ratio×跳伤值记（break_damage
        「val=值×ratio 一次性扣」同层同构）。
        """
        # 路由：击破裂伤（engine 击破链建件，id 带 BREAK_DOT_ID_PREFIX）走 bleed 链
        # （bleed_base_multi 击破基数+BE 乘区）；角色物理 DoT（天赋裂伤/Zone 追加族——
        # dot_ratio_expr 表达式件或模板声明静态倍率件）走常规 dot 链（ratio/表达式×ATK 基数）
        category = ("bleed" if mod.dot_element == "physical"
                    and mod.modifier_id.startswith(BREAK_DOT_ID_PREFIX) else "dot")
        result = self._engine.pipeline.settle_damage(category, actor_state, actor_state,
                                                     modifier=mod)
        dealt = result.value
        if ratio != 1.0:
            dealt = result.value * ratio
            actor_state.current_hp += result.value - dealt   # 未引爆部退回（恰降 ratio×跳伤值）
        settled = dealt   # 账目值（护盾吸收前的实际结算额——ratio=1.0 时与 result.value 同值）
        if actor_state.shields and dealt > 0:
            # DoT 走同一护盾层（pipeline 已全额扣血：吸收量退回，本体只承溢出）
            overflow = self._absorb_with_shields(actor_state, dealt, mod.source_id)
            actor_state.current_hp += dealt - overflow
            dealt = overflow
        if dealt > 0:
            # HP 下降发射点（DoT/裂伤跳伤——mechanics 11 §11.3；reason='dot'，词表冻结见 _execute_action）
            # damage_type=跳伤属性（dot_element——桂乃芬 WoK「本体火伤」族按元素过滤 tick 的挂载点；
            # action_type 不携带：dot 非行动类别，03_actor §3.8 同口径）
            self._engine.bus.emit("on_hp_decrease", {
                "amount": dealt, "source": mod.source_id,
                "reason": "dot", "target": actor_state.actor.actor_id,
                "damage_type": str(mod.dot_element)}, self._engine.state)
        self._engine.state.total_damage += settled
        self._engine.state.damage_by_actor[mod.source_id] = self._engine.state.damage_by_actor.get(mod.source_id, 0.0) + settled
        self._engine.state.log.append(f"AV{self._engine.state.clock:.1f}: {actor_state.actor.name} 受到 {mod.name} 持续伤害 {settled:,.0f}")
        self._engine.bus.emit("on_dot_retrigger", {"modifier_id": mod.modifier_id, "target": actor_state.actor.actor_id}, self._engine.state)
        self._engine._check_death(actor_state, mod.source_id)

    def _tick_modifiers(self, actor_state: ActorState, anchor: str = "owner_turn_end") -> None:
        """B 类结算：按计时锚点把 duration-1，到期移除.

        anchor：owner_turn_end（携带者回合结束，默认）/ owner_turn_start（携带者回合开始，
        阮梅弦外音族）/ on_action（每次行动——行动次数型 buff 族）。
        source_turn_end 锚不走这里——见 _tick_source_modifiers（按施加者回合扫全场）。
        """
        for mod in actor_state.all_modifiers():
            if mod.duration <= 0 or mod.tick_anchor != anchor:
                continue
            self._tick_one_modifier(actor_state, mod)

    def _tick_one_modifier(self, actor_state: ActorState, mod: Modifier) -> None:
        """单件走字：duration-1，到期移除（月茧到期真死特判——两锚点共用）."""
        mod.duration -= 1
        if mod.duration == 0:
            self._remove_instance(actor_state, mod, "expire")
            if mod.moon_cocoon:
                # 月茧到期未解除（未受治疗/未获护盾）→ 置 0 血走 _check_death 单漏斗
                # （engine 门面回调，同 _tick_dots 先例）——锁血/复活层照走，形态
                # exit_state/actor_exit/on_kill 由 _check_death 统一发放；直接置
                # alive=False 曾绕过 exit_state（境界队友 banish 孤儿化、
                # exit_remove_modifiers 残留、on_kill 丢失）
                actor_state.current_hp = 0.0
                self._engine._check_death(actor_state, mod.source_id)
                outcome = "倒下" if not actor_state.alive else "被生存层接住"
                self._engine.state.log.append(
                    f"AV{self._engine.state.clock:.1f}: {actor_state.actor.name} 月茧到期，{outcome}")

    def _tick_source_modifiers(self, turn_actor: Actor, anchor: str = "source_turn_end") -> None:
        """B 类结算补：source_turn_end / source_turn_start 锚（04_modifier §4.14 duration.tick_on
        "$modifier.source" 族）——施加者回合结束/开始时，其施加的该锚 modifier 走字（挂在哪个
        携带者身上不限；source_turn_start = 开始侧对称锚，长夜月 141302 忆灵光环族）.

        施加者离场（死亡）后无回合，挂靠自然停止走字，不立即移除。
        """
        for st in self._engine.state.actors.values():
            for mod in st.all_modifiers():
                if mod.duration <= 0 or mod.tick_anchor != anchor:
                    continue
                if mod.source_id != turn_actor.actor_id:
                    continue
                self._tick_one_modifier(st, mod)

    # ------------------------------------------------------------------
    # dict 声明物化（apply_modifiers / hook effects 共用）
    # ------------------------------------------------------------------

    @staticmethod
    def _modifier_from_spec(spec: Dict[str, Any]) -> Modifier:
        """dict 声明 → Modifier 物化（apply_modifiers / hook effects 共用）.

        hit_condition：命中域条件（04_modifier §hit_condition 组合原语）——声明期即
        预编译为 PreparedExpression（白名单校验在此完成），不存裸字符串。
        """
        duration, anchor_override = _parse_duration_spec(spec)
        hit_condition = spec.get("hit_condition")
        enable_if = spec.get("enable_if")
        # dot_ratio：静态数值/施加时烘焙；dot_ratio_expr：显式跳伤时求值（编译期预编译）。
        # 旧 dot_ratio 中含 $snapshot/$modifier 的表达式仍按既有分类兼容。
        dot_ratio_raw = spec.get("dot_ratio", 0.0)
        explicit_expr = spec.get("dot_ratio_expr")
        if explicit_expr is not None and "dot_ratio" in spec:
            raise ValueError("dot_ratio 与 dot_ratio_expr 互斥")
        if explicit_expr is not None:
            dot_ratio_expr = (explicit_expr if isinstance(explicit_expr, PreparedExpression)
                              else parse(str(explicit_expr), layer="effect"))
        else:
            dot_ratio_expr = dot_ratio_raw if isinstance(dot_ratio_raw, PreparedExpression) else None
        return Modifier(
            modifier_id=spec["modifier_id"],
            name=spec.get("name", spec["modifier_id"]),
            modifier_type=spec.get("modifier_type", "buff"),
            debuff_kind=str(spec.get("debuff_kind", "")),
            control_kind=str(spec.get("control_kind", "")),
            behavior_flags=[str(flag) for flag in spec.get("behavior_flags") or []],
            duration=duration,
            stacks=int(spec.get("stacks", 1)),
            max_stack=int(spec.get("max_stack", 99)),
            stack_mode=str(spec.get("stack_mode", "refresh")),
            stacks_value=float(spec.get("stacks_value", 0.0)),  # stack_mode=="set" 的目标层数
            singleton_group=str(spec.get("singleton_group", "")),  # 同目标同组互斥（新挂替换旧挂）
            dispellable=bool(spec.get("dispellable", True)),
            stat_effects={k: float(v) for k, v in (spec.get("stat_effects") or {}).items()},
            scaling_effects={str(k): (str(v[0]), float(v[1]))
                             for k, v in (spec.get("scaling_effects") or {}).items()},
            override_effects={str(k): float(v) for k, v in (spec.get("override_effects") or {}).items()},
            hit_condition_expr=(parse(str(hit_condition), layer="effect")
                                if hit_condition is not None else None),
            # 条件光环（04_modifier §4.16）：与 hit_condition 同口径——声明期即预编译
            enable_if_expr=(parse(str(enable_if), layer="effect")
                            if enable_if is not None else None),
            stat_exprs={str(k): parse(str(v), layer="effect")
                        for k, v in (spec.get("stat_exprs") or {}).items()},
            override_exprs={str(k): parse(str(v), layer="effect")
                            for k, v in (spec.get("override_exprs") or {}).items()},
            hit_stat_exprs={str(k): parse(str(v), layer="effect")
                            for k, v in (spec.get("hit_stat_exprs") or {}).items()},
            weakness_add=[str(w) for w in spec.get("weakness_add") or []],
            weakness_override=([str(w) for w in spec["weakness_override"]]
                               if spec.get("weakness_override") is not None else None),
            secret_weakness=[str(w) for w in spec.get("secret_weakness") or []],
            protected_weakness=[str(w) for w in spec.get("protected_weakness") or []],
            grants_immune=[str(x) for x in spec.get("grants_immune") or []],
            tick_anchor=anchor_override or str(spec.get("tick_anchor", "owner_turn_end")),
            effect_scope=str(spec.get("effect_scope", "self")),
            # DoT 运行时载体字段（modifier_type=="dot" 时生效；dot_source_atk/
            # dot_snapshot_ctx 由 _apply_modifier_spec 按施加者有效面板结算填入，不经声明）
            dot_element=str(spec.get("dot_element", "")),
            dot_ratio=(0.0 if dot_ratio_expr is not None else float(dot_ratio_raw)),
            dot_ratio_expr=dot_ratio_expr,
            dot_base_chance=float(spec.get("dot_base_chance", 1.0)),
            hp_lock=bool(spec.get("hp_lock", False)),
            lock_threshold=float(spec.get("lock_threshold", 0.0)),
            allow_negative_hp=bool(spec.get("allow_negative_hp", False)),
            block_damage=bool(spec.get("block_damage", False)),
            fixed_hp_bars=int(spec.get("fixed_hp_bars", 0)),
            revive_percent=float(spec.get("revive_percent", 0.0)),
            moon_cocoon=bool(spec.get("moon_cocoon", False)),
            forced_taunt=bool(spec.get("forced_taunt", False)),
            toughness_lock=bool(spec.get("toughness_lock", False)),
            custom_unselectable={str(key): [str(team) for team in teams]
                                 for key, teams in (spec.get("custom_unselectable") or {}).items()},
            lock_on=bool(spec.get("lock_on", False)),
            prevent_action=bool(spec.get("prevent_action", False)),
            locked_action_types=[str(kind) for kind in spec.get("locked_action_types") or []],
            remove_on_source_death=bool(spec.get("remove_on_source_death", False)),
            remove_on_source_exit=bool(spec.get("remove_on_source_exit", False)),
            on_remove=[dict(effect) for effect in spec.get("on_remove") or []],
            target_resource=str(spec.get("target_resource", "")),
            max_override=float(spec.get("max_override", 0.0)),
            dynamic_values={str(k): v for k, v in (spec.get("dynamic_values") or {}).items()},
            # B3 呈现层留底：shield 声明块原文（状态行公式展示；物化在 _attach_shield）
            shield_spec=(dict(spec["shield"]) if spec.get("shield") else None),
        )

    def _apply_modifier_spec(self, target: ActorState, spec: Dict[str, Any],
                             source: Optional[ActorState], *,
                             source_kind: str = "", source_ref: str = "",
                             apply_chance: Optional[float] = None,
                             payload: Optional[Dict[str, Any]] = None) -> bool:
        """dict 声明 → modifier 挂载；声明带 shield 块时同时物化护盾实例.

        source_kind/source_ref：F2 呈现层来源记账（附加式，调用方不传 = 空串零差异）。
        apply_chance：基础施加概率；None=直接调用方强制施加，显式值走统一命中/抵抗。
        on_apply 只在成功挂载后执行，携带者为 $self，并继承原 hook 事件语境。
        """
        mod = self._modifier_from_spec(spec)
        if source is not None and not mod.source_id:
            # 施加者记账（source_turn_end 锚走字/事件 payload 都读 source_id）
            mod.source_id = source.actor.actor_id
        if mod.modifier_type == "dot":
            # DoT 攻击侧快照：施加时刻按施加者有效面板算好存件——
            # 跳伤时攻击侧乘区读快照包、目标侧取现值（mechanics 02 §2.12）。
            # 编译期拒非法补位：无施加者=无快照源、缺元素/倍率=残件，均报错指路不静默。
            if source is None:
                raise ValueError(
                    f"dot 类 modifier {mod.modifier_id!r} 施加需施加者在场（攻击侧快照源——"
                    "dot_source_atk/dot_snapshot_ctx 由引擎按施加者有效面板结算）")
            if not mod.dot_element or (mod.dot_ratio <= 0 and mod.dot_ratio_expr is None):
                raise ValueError(
                    f"dot 类 modifier {mod.modifier_id!r} 须声明 dot_element（跳伤属性）与正 dot_ratio"
                    f"（或跳伤时求值表达式 dot_ratio_expr；实得 dot_element={mod.dot_element!r}"
                    f" dot_ratio={mod.dot_ratio}）")
            mod.dot_source_atk = float(self._engine.pipeline.effective_stats(source)["atk"])
            # 表达式件不烤 ability_multiplier（基数跳伤时刻求值），快照只留攻击侧乘区
            mod.dot_snapshot_ctx = self._engine.pipeline.dot_snapshot_context(
                source, target, mod.dot_element,
                (None if mod.dot_ratio_expr is not None else mod.dot_ratio),
                base_chance=mod.dot_base_chance)
        if source_kind:
            mod.source_kind = source_kind
            mod.source_ref = source_ref
        if not self._apply_modifier(target, mod, apply_chance=apply_chance):
            return False
        if spec.get("shield"):
            self._attach_shield(target, mod, spec["shield"], source)
        on_apply_payload = dict(payload or {})
        on_apply_payload.setdefault("source", mod.source_id)
        for eff in spec.get("on_apply") or []:
            self._engine._run_hook_effect(target, eff, on_apply_payload)
        return True

    # ------------------------------------------------------------------
    # 护盾（mechanics 01 §1.3：独立栈 + 并行吸收；生命周期复用关联 modifier）
    # ------------------------------------------------------------------

    def _emit_shield_changed(self, owner: ActorState, shield: ShieldInstance,
                             source_id: str, reason: str, amount: float) -> None:
        self._engine.bus.emit("shield_changed", {
            "shield_id": shield.shield_id, "amount": amount, "reason": reason,
            "remaining": max(0.0, shield.remaining), "source": source_id,
            "target": owner.actor.actor_id,
        }, self._engine.state)

    def _resolve_shield_flat_expr(self, spec: Dict[str, Any], target: ActorState,
                                  source: Optional[ActorState], mod: Modifier) -> Dict[str, Any]:
        """盾 flat 动态值表达式槽现场求值（敌人 InitShield 读运行时动态值）.

        flat 为字符串表达式（如 `1.5*dynamic_of($self.actor_id,'CasterBaseAttack')`）时，
        以施加者语境求值（$self=source 施加者——CasterBaseAttack/韧性计数器皆施加者侧
        动态值；source 缺省退 target），替换为数值后交 shield_value 公式。数值 flat 原样返回。
        """
        flat = spec.get("flat")
        if not isinstance(flat, str):
            return spec
        st = source if source is not None else target
        payload = {"source": mod.source_id, "target": target.actor.actor_id,
                   "modifier_id": mod.modifier_id}
        out = dict(spec)
        out["flat"] = float(self._engine._hooks._hook_amount(flat, st, payload))
        return out

    def _attach_shield(self, target: ActorState, mod: Modifier, shield_spec: Dict[str, Any],
                       source: Optional[ActorState]) -> None:
        """护盾物化：值 = rulebook `shield` 公式求值（pipeline.shield_value 唯一路径）.

        同 modifier 重复施加 = 护盾整换为新值（与 stack_mode: refresh 同口径）。
        `accumulate` 池路径（04_modifier §4.15——"护盾量可以叠加，上限为…"族）：同池名
        跨件加算，同 modifier 旧剩余并入新实例；cap 授予时闸 = multiplier × cap 子块
        按施加者当前有效面板走 shield 公式求值（"当前战技护盾量"随面板浮动），池合计
        超帽部分截断留痕（战中面板回落不回溯）。
        flat 动态值表达式槽（敌人 InitShield）先以施加者语境求值为数值再入公式。
        """
        shield_spec = self._resolve_shield_flat_expr(shield_spec, target, source, mod)
        value = self._engine.pipeline.shield_value(source, shield_spec)
        pool = str(shield_spec.get("accumulate") or "")
        src_id = source.actor.actor_id if source is not None else mod.source_id
        modifier_id = str(shield_spec.get("modifier_id") or mod.modifier_id)
        if pool:
            prior_inst = next((s for s in target.shields
                               if s.pool == pool and s.modifier_id == modifier_id), None)
            prior = prior_inst.remaining if prior_inst is not None else 0.0
            others = sum(s.remaining for s in target.shields
                         if s.pool == pool and s is not prior_inst)
            room = math.inf
            cap_spec = shield_spec.get("cap")
            if cap_spec is not None:
                cap_spec = self._resolve_shield_flat_expr(cap_spec, target, source, mod)
                cap = (float(cap_spec.get("multiplier", 1.0))
                       * self._engine.pipeline.shield_value(source, cap_spec))
                room = max(0.0, cap - others)
            merged = min(prior + value, room)
            if merged < prior + value - 1e-9:
                self._engine.state.log.append(
                    f"AV{self._engine.state.clock:.1f}: {target.actor.name} 的护盾池"
                    f" {pool} 封顶截断（{prior + value:,.0f} → {merged:,.0f}）")
            if prior_inst is not None:
                target.shields.remove(prior_inst)
            target.shields.append(ShieldInstance(
                shield_id=mod.modifier_id, name=mod.name, remaining=merged,
                source_id=src_id, modifier_id=modifier_id, pool=pool))
            self._engine.state.log.append(
                f"AV{self._engine.state.clock:.1f}: {target.actor.name} 获得护盾 {mod.name}"
                f"（{value:,.0f}，池 {pool} 合计"
                f" {sum(s.remaining for s in target.shields if s.pool == pool):,.0f}）")
        else:
            target.shields = [s for s in target.shields if s.modifier_id != modifier_id]
            target.shields.append(ShieldInstance(
                shield_id=mod.modifier_id, name=mod.name, remaining=value,
                source_id=src_id,
                modifier_id=modifier_id,
            ))
            self._engine.state.log.append(
                f"AV{self._engine.state.clock:.1f}: {target.actor.name} 获得护盾 {mod.name}（{value:,.0f}）")
        # 月茧解除条件之一：获得护盾（mechanics 11 §11.1）
        if MOON_COCOON_ID in target.modifiers:
            self._remove_modifier(target, MOON_COCOON_ID, "cocoon_release")
            self._engine.state.log.append(f"AV{self._engine.state.clock:.1f}: {target.actor.name} 的月茧解除（获得护盾）")
        current = next(shield for shield in target.shields if shield.modifier_id == modifier_id)
        self._emit_shield_changed(target, current, src_id, "gain", value)

    def _absorb_with_shields(self, target: ActorState, amount: float, source_id: str = "") -> float:
        """护盾并行吸收：返回溢出量（本体承伤）.

        规则（mechanics 01 §1.3，唯一事实来源）：
        - 所有护盾**同时吸收全额伤害**（各扣 min(自身剩余, amount)），互不转嫁
        - 有效护盾 = 最高实例剩余值（多盾不叠加）→ 本体承伤 = max(0, amount − 最高剩余)
        - 归零实例后台破裂：发 `shield_broken`，级联摘除关联 modifier（附带效果一并移除）
        - 真伤同走本层（mechanics 02 §2.13：护盾非乘区，是乘区结算后的吸收层）
        吸收单元推广（04_modifier §4.15 accumulate 池）：独立实例各自一单元、同池名实例
        合并一单元（单元值 = 成员剩余合计）——取最高在单元间进行；池作为一个整体吸收，
        成员按获得先后 FIFO 逐扣（独立实例 = 单成员单元，逐比特退化为旧语义）。
        """
        shield_owners = [(target, shield) for shield in target.shields]
        # 队伍盾按阵营对称辐射：真实战斗员吸本阵营载体上的盾——我方 light_team、
        # 敌方 dark_team（旧只查 light_team，敌人 InitShield on DarkTeam 写而不读）。
        # 伪实体（actor_id 带 $ 前缀：$dark_team/$battle_event/$level）非可吸盾成员，
        # 二分敌我会误吸，显式排除。敌方共享消耗无游戏内锚、待实测，见 04_modifier.md。
        if str(target.actor.actor_id).startswith("$"):
            team = None
        elif self._engine._is_enemy(target.actor):
            team = self._engine._dark_team_state_obj
        else:
            team = self._engine._light_team_state_obj
        if team is not None and team is not target:
            shield_owners.extend((team, shield) for shield in team.shields)
        if amount <= 0 or not shield_owners:
            return max(0.0, amount)
        units: Dict[str, List[tuple[ActorState, ShieldInstance]]] = {}
        for owner, shield in shield_owners:
            key = f"{owner.actor.actor_id}\x00{shield.pool or shield.shield_id}"
            units.setdefault(key, []).append((owner, shield))
        overflow = max(0.0, amount - max(
            sum(shield.remaining for _owner, shield in xs) for xs in units.values()))
        broken: List[tuple[ActorState, ShieldInstance]] = []
        for xs in units.values():
            left = amount
            for owner, shield in xs:
                take = min(shield.remaining, left)
                shield.remaining -= take
                left -= take
                self._engine.bus.emit("shield_absorbed", {
                    "shield_id": shield.shield_id, "amount": take,
                    "remaining": max(0.0, shield.remaining),
                    "source": source_id, "target": target.actor.actor_id,
                }, self._engine.state)
                self._emit_shield_changed(owner, shield, source_id, "absorb", take)
                if shield.remaining <= 1e-9:
                    shield.remaining = 0.0
                    broken.append((owner, shield))
                if left <= 0:
                    break
        for owner, shield in broken:
            self._break_shield(owner, shield, source_id, event_target=target.actor.actor_id)
        return overflow

    def _break_shield(self, owner: ActorState, shield: ShieldInstance,
                      source_id: str = "", event_target: str = "") -> None:
        """护盾破裂级联（单一来源）：移除实例 + shield_broken + 摘关联 modifier。

        吸收归零（_absorb_with_shields）与 modify_shield 设 0（F12）共用，
        不留活零值盾。event_target 缺省 = 持有者。
        """
        if shield in owner.shields:
            owner.shields.remove(shield)
        self._engine.bus.emit("shield_broken", {
            "shield_id": shield.shield_id, "source": source_id,
            "target": event_target or owner.actor.actor_id,
        }, self._engine.state)
        self._emit_shield_changed(owner, shield, source_id, "break", 0.0)
        self._engine.state.log.append(
            f"AV{self._engine.state.clock:.1f}: {owner.actor.name} 的护盾 {shield.name} 被击破")
        # 破盾级联摘关联件（modifier_id）与载体（shield_id）——InitShield 二者不同件，
        # 旧只摘 modifier_id → 留孤儿载体（has_modifier 仍 1 但无盾）
        if shield.modifier_id:
            self._remove_modifier(owner, shield.modifier_id, "shield_broken")
        if shield.shield_id and shield.shield_id != shield.modifier_id:
            self._remove_modifier(owner, shield.shield_id, "shield_broken")
