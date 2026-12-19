"""调度核心：全局时钟 + 数组化红黑树（CFS 同构）——**主状态 = 目标路程（距离守恒）**.

距离制模型（KQM 通式 / mechanics 03）：
- 每个实体持有一份**目标路程 goal**（距离，守恒量）——拉条扣距离、推条加距离、行动后 += 10000
- 树的排序键 = **预计时刻 = goal / spd**（派生读数，不是主状态）
- 拉条 = goal -= 10000×pct（纯距离运算，与速度无关）
- **变速时 goal 纹丝不动**——只是派生键按新速度重算（主状态不随属性漂，稳固）
- AV（行动值）= max(0, goal/spd − clock)（前端读数，随速度即时变化）

规则锚点（docs/mechanics/03_action_sequence.md）：
- 距离 = 10000；拉条/推条 = 基础行动距离（10000）的 X% 绝对扣减/增加；剩余距离 ≤ 0 时拉条无效
- 额外回合两类型：正常回合类（吃回合事件）/ 倒计时类（不广播，但自身回合点存在）
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from hsr_nous.sim.avtree import AVTree
from hsr_nous.sim_schema.actor import Actor
from hsr_nous.sim_schema.rulebook import get_rulebook

# 行动总路程唯一来源 = rulebook constants.action_distance（mechanics 03 §3.1）——
# 引擎零硬编常数；旧 DISTANCE = 10000.0 硬编在调度模块放错地方（F26）。
DISTANCE = float(get_rulebook().constants["action_distance"])

# 额外回合类型
EXTRA_NORMAL = "normal_extra"  # 吃回合事件（与普通回合 kind="normal" 区分，发射 on_extra_turn）
EXTRA_COUNTDOWN = "countdown"  # 不广播，自身回合点存在
#: 「本回合不结束」战技类额外回合（grant_extra_turn 的 after_action 模式）：排在 insert
#: 队列之后、行动条之前；视同普通回合（buff 照走字）——mechanics 03 §3.4
EXTRA_AFTER_ACTION = "after_action_extra"


class Scheduler:
    """行动值调度器：绝对时刻键的有序平衡树 + 额外回合队列."""

    def __init__(self, actors: List[Actor]) -> None:
        self._tree = AVTree()
        self._actors: Dict[int, Actor] = {}
        self._handles: Dict[str, int] = {}  # actor_id → 实体句柄（int）
        self._tie_of: Dict[int, int] = {}   # 实体句柄 → 稳定 tie_break（我方先于敌方、编队位小者先）
        self._frozen: set[int] = set()       # banish/冻结：键保留，pop 时略过
        self._extra_queue: List[Tuple[int, str]] = []  # (实体句柄, 额外回合类型) FIFO
        self._after_action_queue: List[Tuple[int, str]] = []  # after_action 额外回合 FIFO（排在上一队列之后）
        self._countdown: Dict[int, Dict[str, float]] = {}  # 倒计时回合状态（句柄 → {left, spd}）
        # 波次重置豁免集（21_elation.md §21.4 阿哈时刻「转面不重跑」族——倒计时之外的
        # 第二类跨波续跑实体；句柄注册后 reset_action_gauge(except_countdown=True) 同豁免）
        self._wave_reset_exempt: set[int] = set()
        self._remaining: Dict[int, float] = {}  # 实体句柄 → 剩余距离（距离，守恒主状态）
        self._spd_now: Dict[int, float] = {}  # 实体句柄 → 当前速度（调度器口径；on_speed_change 更新）
        self.clock: float = 0.0
        for i, actor in enumerate(actors):
            handle = i + 1
            self._actors[handle] = actor
            self._handles[actor.actor_id] = handle
            self._tie_of[handle] = i
            self._remaining[handle] = DISTANCE
            self._spd_now[handle] = max(actor.stats.spd, 1e-6)
            self._tree.insert(self._eta(handle), tie=i, entity=handle)

    # ------------------------------------------------------------------
    # 基础
    # ------------------------------------------------------------------

    def _spd_of(self, handle: int) -> float:
        """调度器口径的当前速度（_spd_now；on_speed_change 更新）."""
        return max(self._spd_now[handle], 1e-6)

    def spd_of(self, handle: int, default: Optional[float] = None) -> Optional[float]:
        """公开访问器：调度器口径当前速度（ModifierBook `_sync_speed` 等外部读取走这里，不直读 _spd_now）."""
        return self._spd_now.get(handle, default)

    def _eff_spd(self, handle: int) -> float:
        """有效速度：倒计时期间用倒计时速度，否则用实体速度."""
        cd = self._countdown.get(handle)
        return cd["spd"] if cd is not None else self._spd_of(handle)

    def _eta(self, handle: int) -> float:
        """预计时刻（派生读数）= clock + remaining / 有效速度."""
        return self.clock + self._remaining[handle] / self._eff_spd(handle)

    def form_exit_eta(self, actor_id: str) -> Optional[float]:
        """退大倒计时终点（只读派生）：最后一次倒计时回合的预计时刻.

        倒计时耗尽（left 归零）即退出变身态——终点 = 当前回合点 + (left-1) 个满周期。
        非倒计时实体返回 None。
        """
        handle = self._handles.get(actor_id)
        if handle is None:
            return None
        cd = self._countdown.get(handle)
        if cd is None:
            return None
        return self.clock + (self._remaining[handle] + (cd["left"] - 1) * DISTANCE) / cd["spd"]

    def handle_of(self, actor_id: str) -> int:
        return self._handles[actor_id]

    def actor_of(self, handle: int) -> Actor:
        return self._actors[handle]

    def add_actor(self, actor: Actor) -> None:
        """波次新敌人登场：按当前时钟挂入行动条."""
        handle = max(self._actors, default=0) + 1
        self._actors[handle] = actor
        self._handles[actor.actor_id] = handle
        self._tie_of[handle] = handle
        self._remaining[handle] = DISTANCE
        self._spd_now[handle] = max(actor.stats.spd, 1e-6)
        self._tree.insert(self._eta(handle), tie=handle, entity=handle)

    def freeze(self, actor_id: str) -> None:
        self._frozen.add(self._handles[actor_id])

    def unfreeze(self, actor_id: str) -> None:
        self._frozen.discard(self._handles[actor_id])

    # ------------------------------------------------------------------
    # 推进
    # ------------------------------------------------------------------

    def grant_extra_turn(self, actor_id: str, kind: str = EXTRA_NORMAL) -> None:
        """授予额外回合（FIFO 队首执行；倒计时类不广播但自身回合点存在）.

        `kind=EXTRA_AFTER_ACTION` 入 after_action 队列：排在 insert 队列之后、行动条之前。
        """
        queue = self._after_action_queue if kind == EXTRA_AFTER_ACTION else self._extra_queue
        queue.append((self._handles[actor_id], kind))

    def grant_countdown(self, actor_id: str, n: int, spd: float, initial_ratio: float = 1.0) -> None:
        """倒计时回合（白厄变身族）：按**固定速度占 AV 流逝**，排入行动条不走即时队列.

        与 grant_extra_turn 的区别：倒计时是"连续 N 个真实回合"（怪在期间正常行动、
        队友 banish 真实持续），不是"同一时刻连插 N 动"。

        initial_ratio：首次倒计时初始行值占满条比例——官方 tooltip"倒计时的初始行动值
        平均设置在 0~100% 之间"（roll=uniform(0,1) 抽、expected=0.5 期望；引擎调用处给，
        缺省 1.0=满条后向兼容）。再排队（每次额外回合后）恒回满条，不走此参数。
        """
        handle = self._handles[actor_id]
        self._countdown[handle] = {"left": n, "spd": max(spd, 1e-6)}
        self._remaining[handle] = DISTANCE * min(max(initial_ratio, 0.0), 1.0)
        self._reschedule(self._actors[handle], self._eta(handle))

    def _extra_queues(self) -> Tuple[List[Tuple[int, str]], ...]:
        """待执行额外回合队列，按优先序（单一顺序来源）：insert 在前、after_action 在后.

        `next_actor` 与 `preview` 同读本序——两处各写一份顺序会漂移（mechanics 03 §3.4）。
        """
        return (self._extra_queue, self._after_action_queue)

    def next_actor(self) -> Tuple[Actor, str, float]:
        """取下一行动者，返回 (actor, 回合类型, now).

        额外回合队列优先于正常行动条（额外回合优先级高于普通回合，mechanics 03）。
        回合类型："normal"（正常回合）/ EXTRA_NORMAL / EXTRA_AFTER_ACTION / EXTRA_COUNTDOWN。
        """
        for queue in self._extra_queues():
            if queue:
                handle, kind = queue.pop(0)
                return self._actors[handle], kind, self.clock

        while True:
            time, _tie, handle = self._tree.pop_min()
            # 时钟推进：所有实体的剩余距离按各自有效速度统一扣减（∫spd dt 的事件驱动结算）
            delta = time - self.clock
            if delta > 0:
                for h, rem in self._remaining.items():
                    self._remaining[h] = max(0.0, rem - delta * self._eff_spd(h))
            self.clock = time
            if handle in self._frozen:
                # 冻结者键保留语义：按原周期重新挂起但跳过本次行动
                self._remaining[handle] = DISTANCE
                self._tree.insert(self._eta(handle), tie=_tie, entity=handle)
                continue
            cd = self._countdown.get(handle)
            if cd is not None:
                # 倒计时回合：按倒计时速度流逝，耗尽后恢复正常速度
                cd["left"] -= 1
                self._remaining[handle] = DISTANCE
                if cd["left"] <= 0:
                    # 先摘倒计时再挂键：耗尽后下一动是普通回合，eta 必须按实体速度算
                    # （先 insert 后 del 会让 `_eta` 错用倒计时速度——0.6× 时晚 ~50AV）
                    del self._countdown[handle]
                self._tree.insert(self._eta(handle), tie=_tie, entity=handle)
                return self._actors[handle], EXTRA_COUNTDOWN, self.clock
            # 行动后剩余距离重置 10000，派生键 = clock + remaining/spd
            self._remaining[handle] = DISTANCE
            self._tree.insert(self._eta(handle), tie=_tie, entity=handle)
            return self._actors[handle], "normal", self.clock

    def preview(self, n: int = 10) -> List[Tuple[Actor, str, float]]:
        """行动条预览（只读，不推进任何状态）：额外回合队列在前，其后按预计时刻升序.

        返回 [(actor, 回合类型, 预计时刻)]；冻结单位略过（与 next_actor 的跳过口径一致），
        倒计时中的单位按倒计时速度折算时刻并标注 EXTRA_COUNTDOWN。
        """
        items: List[Tuple[Actor, str, float]] = [
            (self._actors[h], kind, self.clock)
            for queue in self._extra_queues() for h, kind in queue if h not in self._frozen
        ]
        rest = [
            (self._actors[h], EXTRA_COUNTDOWN if h in self._countdown else "normal", self._eta(h))
            for h in self._actors if h not in self._frozen
        ]
        rest.sort(key=lambda t: (t[2], self._tie_of[self._handles[t[0].actor_id]]))
        return (items + rest)[:n]

    # ------------------------------------------------------------------
    # 拉条/推条/速度变化
    # ------------------------------------------------------------------

    def _reschedule(self, actor: Actor, new_time: float) -> None:
        handle = self._handles[actor.actor_id]
        self._tree.delete(handle)
        self._tree.insert(new_time, tie=self._tie_of[handle], entity=handle)

    def reset_action_gauge(self, *, except_countdown: bool = False) -> None:
        """行动条整体重置（忘却之庭转波次）：全体剩余距离置 10000 重排.

        except_countdown=True 时倒计时实体与豁免集实体除外——跨波按原行动值续跑
        （mechanics 03 §3.4 倒计时类额外回合 + 21_elation.md §21.4 阿哈时刻「转面
        不重跑」；实战确认 2026-08-24）。
        """
        for handle in list(self._remaining):
            if except_countdown and (handle in self._countdown
                                     or handle in self._wave_reset_exempt):
                continue
            self._remaining[handle] = DISTANCE
            self._tree.delete(handle)
            self._tree.insert(self._eta(handle), tie=self._tie_of[handle], entity=handle)

    def advance_action(self, actor: Actor, pct: float) -> None:
        """拉条（行动提前 pct）：remaining -= 10000×pct（纯距离运算，与速度无关）；剩余距离 ≤ 0 时无效."""
        handle = self._handles[actor.actor_id]
        if self._remaining[handle] <= 1e-9:
            return  # 剩余距离 ≤ 0 拉条无效（mechanics 03 钉死；epsilon 容差防浮点假非零）
        self._remaining[handle] = max(0.0, self._remaining[handle] - DISTANCE * pct)
        self._reschedule(actor, self._eta(handle))

    def delay_action(self, actor: Actor, pct: float) -> None:
        """推条（行动延后 pct）：remaining += 10000×pct."""
        handle = self._handles[actor.actor_id]
        self._remaining[handle] += DISTANCE * pct
        self._reschedule(actor, self._eta(handle))

    def set_action_delay(self, actor: Actor, pct: float) -> None:
        """剩余行动条直接设为整条的 pct%；不是增减，也不受既有推条量影响。"""
        if not math.isfinite(pct) or pct < 0:
            raise ValueError(f"行动条设值必须是非负有限比例：{pct!r}")
        handle = self._handles[actor.actor_id]
        self._remaining[handle] = DISTANCE * pct
        self._reschedule(actor, self._eta(handle))

    def set_action_delay_near(self, actor: Actor, near_actor: Actor) -> None:
        # 紧随近目标 = 到达时刻**严格晚于**近目标：调度按 eta=clock+remaining/spd 排序，
        # 旧按 remaining 距离 nextafter 仅同速成立（异速时距离序≠到达序）。
        # 先按近目标 eta 的下一档换算回自身剩余距离；乘 spd 再除回 spd 有浮点舍入，
        # 还原结果可能落回与近目标**并列**（现实速度样例可复现），并列时先后由 _tie_of
        # 决定，「紧随」会变成同时或抢先——故逐 ULP 抬升 remaining 直到严格晚于为止。
        handle = self._handles[actor.actor_id]
        near_handle = self._handles[near_actor.actor_id]
        near_eta = self._eta(near_handle)
        spd = self._eff_spd(handle)
        remaining = (math.nextafter(near_eta, math.inf) - self.clock) * spd
        while self.clock + remaining / spd <= near_eta:
            remaining = math.nextafter(remaining, math.inf)
        self._remaining[handle] = remaining
        self._reschedule(actor, self._eta(handle))

    def act_now(self, actor: Actor) -> None:
        """立即行动：剩余距离置 0（预计时刻 = clock，无视推条）."""
        handle = self._handles[actor.actor_id]
        self._remaining[handle] = 0.0
        self._reschedule(actor, self._eta(handle))

    def undo_gauge_reset(self, actor: Actor) -> None:
        """撤回 next_actor 弹出处无条件写入的 10000 重置（未行动单位专用——残梅绽阻恢复族）.

        回合弹出时剩余距离已被重置满条；单位本次未行动（恢复被 cancel）不该白赚整条约——
        退回该重置，只保留 hook 推条（残梅绽延后）后的余量。

        护栏：**cancel 恢复必须配 delay（推条）或 act_now 语义**——hook 未推条时余量
        归零，该单位会在同一时刻无限重弹（每次弹出都被 cancel、时钟不走，直撞
        MAX_TURNS 截断毒数据）；归零兜底按"本次行动被消耗"重置满条（mechanics 04
        "真跳过"口径），不白赚也不重弹。
        """
        handle = self._handles[actor.actor_id]
        self._remaining[handle] = max(0.0, self._remaining[handle] - DISTANCE)
        if self._remaining[handle] <= 1e-9:
            self._remaining[handle] = DISTANCE
        self._reschedule(actor, self._eta(handle))

    def on_speed_change(self, actor: Actor, old_spd: float, new_spd: float) -> None:
        """速度变化：**remaining 纹丝不动**（距离守恒），更新调度口径速度并按新速度重算派生键（主状态不随属性漂）.

        经 `_eta` 重挂：`_eff_spd` 对倒计时实体自然返回倒计时速度（倒计时速度固定，
        实体变速期间键不动）；手写 clock + remaining/new_spd 会错用实体新速度。
        """
        if new_spd < 0:
            return  # 负速度非法；0 与初始化一致，经 _spd_of 下限呈现为近似冻结
        handle = self._handles[actor.actor_id]
        self._spd_now[handle] = new_spd
        self._reschedule(actor, self._eta(handle))
