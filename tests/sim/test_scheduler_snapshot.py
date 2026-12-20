"""scheduler 快照辅助测试：_countdown（倒计时状态）+ _spd_now（调度口径速度）进快照.

两字段曾是两局全等比对盲区——倒计时剩余动数/倒计时速度、on_speed_change 后的调度口径
速度不进快照，同种子两局全等校验盖不住它们。句柄是 int，序列化转 str 键保持风格一致。
（快照函数原在 sim/scheduler.py 上，生产零调用，已挪 tests/_scheduler_debug.py）
"""
from __future__ import annotations

import math

from hsr_nous.sim.scheduler import Scheduler
from hsr_nous.sim_schema.actor import Actor, StatBlock
from tests._scheduler_debug import snapshot


def _actor(aid, spd, atype="ally"):
    return Actor(actor_id=aid, name=aid, actor_type=atype, level=80,
                 stats=StatBlock(atk=1000, spd=spd, hp=3000, max_energy=100))


def _build() -> Scheduler:
    """确定性操作序列：倒计时授予 + 变速 + 三次弹出（时钟/余距/倒计时均推进）."""
    sch = Scheduler([_actor("a", 100), _actor("b", 80), _actor("e", 50, "monster")])
    sch.grant_countdown("a", 3, 120.0)
    sch.on_speed_change(_actor("b", 80), 80.0, 90.0)
    for _ in range(3):
        sch.next_actor()
    return sch


class TestSetActionDelayNearEta:
    def test_near_orders_by_eta_across_speeds(self):
        """紧随近目标按到达时刻（eta）排序，异速也成立（旧按 remaining 距离仅同速）."""
        fast = _actor("fast", 200)
        near = _actor("near", 100)
        sch = Scheduler([fast, near])
        sch.set_action_delay(near, 0.5)
        sch.set_action_delay_near(fast, near)
        eta_fast = sch._eta(sch.handle_of("fast"))
        eta_near = sch._eta(sch.handle_of("near"))
        assert eta_fast > eta_near, "异速下仍紧随近目标 eta"
        # 不钉「恰好 nextafter 一档」：eta=clock+remaining/spd 未必能表示那一档，
        # 收口保证的是严格晚于 + 不引入任意 epsilon（至多两档浮点）。
        assert eta_fast <= math.nextafter(math.nextafter(eta_near, math.inf), math.inf)

    def test_near_strictly_after_across_speed_sweep(self):
        """浮点还原收口：现实速度 × 行动条比例全扫描，自身 eta 须严格晚于近目标.

        修前红：旧实现 (nextafter(near_eta) - clock) * spd 再除回 spd 有舍入，
        本扫描有多组还原后与近目标 eta **完全相等**——并列时先后由 _tie_of 决定，
        「紧随」会变成同时或抢先（具体样例见 test_near_tie_case_pinned）。
        """
        bad = []
        for near_spd in (100, 101, 102, 105, 110, 120, 134, 150, 160, 180, 200):
            for self_spd in (90, 95, 100, 103, 111, 125, 140, 155, 170, 190, 200):
                for amount in (0.0, 0.1, 0.25, 0.33, 0.5, 0.6, 0.75, 0.9, 1.0):
                    near, fast = _actor("near", near_spd), _actor("fast", self_spd)
                    sch = Scheduler([fast, near])
                    sch.set_action_delay(near, amount)
                    sch.set_action_delay_near(fast, near)
                    eta_near = sch._eta(sch.handle_of("near"))
                    eta_fast = sch._eta(sch.handle_of("fast"))
                    if eta_fast <= eta_near:
                        bad.append((near_spd, self_spd, amount, eta_near, eta_fast))
        assert not bad, f"紧随须严格晚于近目标 eta：违例 {len(bad)} 组，首例 {bad[0]}"

    def test_near_tie_case_pinned(self):
        """钉一个修前必并列的具体样例（近目标 spd101 / 自身 spd100 / 行动条 60%）."""
        near, fast = _actor("near", 101), _actor("fast", 100)
        sch = Scheduler([fast, near])
        sch.set_action_delay(near, 0.6)
        sch.set_action_delay_near(fast, near)
        eta_near = sch._eta(sch.handle_of("near"))
        eta_fast = sch._eta(sch.handle_of("fast"))
        assert eta_fast > eta_near, "修前此组两 eta 完全相等（并列）"
        assert eta_fast <= math.nextafter(math.nextafter(eta_near, math.inf), math.inf)


class TestSchedulerSnapshot:
    def test_snapshot_contains_countdown_and_spd_now(self):
        snap = snapshot(_build())
        assert "countdown" in snap and "spd_now" in snap
        # 句柄 int → str 键（序列化风格一致）
        assert all(isinstance(k, str) for k in snap["countdown"])
        assert all(isinstance(k, str) for k in snap["spd_now"])
        # 全体实体都有调度口径速度
        assert len(snap["spd_now"]) == 3

    def test_countdown_state_visible(self):
        sch = Scheduler([_actor("a", 100)])
        sch.grant_countdown("a", 2, 150.0)
        snap = snapshot(sch)
        h = str(sch.handle_of("a"))
        assert snap["countdown"][h]["left"] == 2
        assert snap["countdown"][h]["spd"] == 150.0

    def test_determinism_identical_ops_equal_snapshot(self):
        """确定性：同构调度器 + 同操作序列 → snapshot 逐字段全等（含两新字段）."""
        s1, s2 = snapshot(_build()), snapshot(_build())
        assert s1 == s2
        assert s1["countdown"], "倒计时状态必须非空——比对才真盖住盲区"
