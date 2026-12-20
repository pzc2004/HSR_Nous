"""`_sync_speed` 无关件跳过闸：无关挂摘零全队重算，碰速度 / 速度动态件照旧全队扫.

性能向改动（实测全队重算占 effective_stats 调用近六成，而九成以上挂摘与速度无关）。
闸的语义保证：有效速度只可能因「碰速度的件挂摘」或「速度动态件在场」而变；两者皆无时
全队重算必然无变化，跳过与扫描逐位等价。
"""
from __future__ import annotations

import hashlib
from typing import Any, Dict

import pytest

from hsr_nous.sim.battles import load_battle, template_roots
from hsr_nous.sim.compile import compile_encounter_yaml
from hsr_nous.sim.debug import DebugController
from hsr_nous.sim.engine import CombatEngine
from hsr_nous.sim.modifiers import ModifierBook
from hsr_nous.sim.state import Modifier
from hsr_nous.sim_schema.expression import parse
from tests._builders import engine_vs_dummy, make_actor


def _atk_buff() -> Modifier:
    return Modifier(modifier_id="ATK_UP", name="加攻", modifier_type="buff", duration=0,
                    stat_effects={"atk": 500.0})


class _SyncProbe:
    """数 `_sync_speed` 内部扫了几个单位的面板（只数最外层 effective_stats）.

    条件件会让 effective_stats 内部再取一次「无条件件面板」（嵌套调用），那不是多扫一个
    单位，故按深度排除。
    """

    def __init__(self, eng: CombatEngine) -> None:
        self.calls = 0
        self._in_sync = False
        self._depth = 0
        orig_sync = eng._modifiers._sync_speed
        orig_eff = eng.pipeline.effective_stats

        def sync(*args: Any, **kwargs: Any) -> Any:
            self._in_sync = True
            try:
                return orig_sync(*args, **kwargs)
            finally:
                self._in_sync = False

        def eff(*args: Any, **kwargs: Any) -> Any:
            self._depth += 1
            try:
                if self._in_sync and self._depth == 1:
                    self.calls += 1
                return orig_eff(*args, **kwargs)
            finally:
                self._depth -= 1

        eng._modifiers._sync_speed = sync        # type: ignore[method-assign]
        eng.pipeline.effective_stats = eff       # type: ignore[method-assign]


def _team_size(eng: CombatEngine) -> int:
    """闸放行时该扫的面板数：存活且在调度器有句柄的单位."""
    return sum(1 for st in eng.state.actors.values()
               if st.alive and st.actor.actor_id in eng.scheduler._handles)


class TestSyncSpeedGateSkip:
    def test_unrelated_apply_and_remove_skip_resync(self):
        eng = engine_vs_dummy()
        probe = _SyncProbe(eng)
        st = eng.state.actors["hero"]

        eng._apply_modifier(st, _atk_buff())
        assert probe.calls == 0, "无关件挂上：不该扫任何面板"

        eng._remove_modifier(st, "ATK_UP")
        assert probe.calls == 0, "无关件摘除：不该扫任何面板"

    def test_dynamic_modifier_forces_resync_for_unrelated_changes(self):
        """场上有速度动态件（带条件的速度件）时，无关挂摘照旧全队扫."""
        eng = engine_vs_dummy()
        st = eng.state.actors["hero"]
        torch = Modifier(
            modifier_id="TORCH", name="倒置的火炬", modifier_type="buff", duration=0,
            stat_effects={"spd": 100.0},
            enable_if_expr=parse("$self.hp / $self.max_hp >= 0.5", layer="effect"))
        eng._apply_modifier(st, torch)

        probe = _SyncProbe(eng)
        eng._apply_modifier(st, _atk_buff())
        assert probe.calls == _team_size(eng), "速度动态件在场：无关挂摘也全队扫"

        eng._remove_modifier(st, "TORCH")
        probe.calls = 0
        eng._apply_modifier(st, _atk_buff())
        assert probe.calls == 0, "动态件摘掉后恢复跳过（对照）"

    def test_dead_holder_speed_aura_forces_resync(self):
        """速度光环挂在阵亡持有者身上：辐射随持有者状态开关，无关挂摘也须全队扫."""
        eng = engine_vs_dummy(allies=[make_actor("ally2")])
        holder = eng.state.actors["ally2"]
        eng._apply_modifier(holder, Modifier(
            modifier_id="TEAM_SPD", name="全队加速", modifier_type="buff", duration=0,
            stat_effects={"spd": 10.0}, effect_scope="team"))

        probe = _SyncProbe(eng)
        eng._apply_modifier(eng.state.actors["hero"], _atk_buff())
        assert probe.calls == 0, "持有者存活：辐射恒定，无关挂摘可跳过（对照）"

        holder.alive = False
        probe.calls = 0
        eng._apply_modifier(eng.state.actors["hero"], _atk_buff())
        assert probe.calls == _team_size(eng), "持有者阵亡：辐射状态待定，无关挂摘也全队扫"


class TestSyncSpeedGateResync:
    @pytest.mark.parametrize("fields", [
        {"stat_effects": {"spd": 20.0}},
        {"stat_effects": {"spd_pct": 0.5}},
        {"scaling_effects": {"spd": ("atk", 0.01)}},
        {"override_effects": {"spd": 150.0}},
        {"stat_exprs": {"spd": parse("20", layer="effect")}},
        {"override_exprs": {"spd": parse("150", layer="effect")}},
    ])
    def test_speed_touching_apply_resyncs(self, fields: Dict[str, Any]):
        """任一通道带速度键（flat/pct/转化/覆写/表达式）挂上 → 全队扫."""
        eng = engine_vs_dummy()
        probe = _SyncProbe(eng)
        st = eng.state.actors["hero"]

        eng._apply_modifier(st, Modifier(
            modifier_id="SPD_MOD", name="速度件", modifier_type="buff", duration=0, **fields))

        assert probe.calls == _team_size(eng)
        assert eng.scheduler.spd_of(eng.scheduler.handle_of("hero")) == \
            eng.pipeline.effective_stats(st)["spd"], "调度器速度与面板一致"

    def test_speed_touching_remove_resyncs(self):
        eng = engine_vs_dummy()
        st = eng.state.actors["hero"]
        eng._apply_modifier(st, Modifier(
            modifier_id="SPD_UP", name="加速", modifier_type="buff", duration=0,
            stat_effects={"spd": 20.0}))
        probe = _SyncProbe(eng)

        eng._remove_modifier(st, "SPD_UP")

        assert probe.calls == _team_size(eng)
        assert eng.scheduler.spd_of(eng.scheduler.handle_of("hero")) == st.actor.stats.spd

    def test_hp_event_resync_skips_without_dynamic(self):
        """HP 事件入口（changed=()）：场上无速度动态件时跳过，有则全队扫."""
        eng = engine_vs_dummy()
        st = eng.state.actors["hero"]
        eng._cond_aura_present = True            # 模拟「场上曾挂过条件件」（该标记只置位不清）
        probe = _SyncProbe(eng)

        eng._resync_cond_speed("on_hp_decrease", {}, None)
        assert probe.calls == 0, "无速度动态件：HP 变化翻不动任何速度"

        eng._apply_modifier(st, Modifier(
            modifier_id="TORCH", name="倒置的火炬", modifier_type="buff", duration=0,
            stat_effects={"spd": 100.0},
            enable_if_expr=parse("$self.hp / $self.max_hp >= 0.5", layer="effect")))
        probe.calls = 0
        eng._resync_cond_speed("on_hp_decrease", {}, None)
        assert probe.calls == _team_size(eng), "有速度动态件：HP 变化须全队扫"

    def test_non_apply_entry_always_full_sync(self):
        """非挂摘入口（HP 事件等，changed=None）一律全队扫."""
        eng = engine_vs_dummy()
        probe = _SyncProbe(eng)

        eng._modifiers._sync_speed(eng.state.actors["hero"])

        assert probe.calls == _team_size(eng)


class TestSyncSpeedGateEquivalence:
    def test_battle_identical_with_gate_forced_open(self, monkeypatch):
        """整场战斗：闸默认（跳过无关件）与强制全开逐位同结果."""
        build_yaml, stage_yaml = load_battle("demo_白厄队")
        compiled = compile_encounter_yaml(build_yaml, stage_yaml, template_roots=template_roots())

        def run(force_open: bool) -> str:
            if force_open:
                monkeypatch.setattr(ModifierBook, "_speed_dynamic_live", lambda self: True)
            ctl = DebugController.from_compiled(compiled, mode="expected", seed=1)
            for _ in range(200):
                if ctl.done:
                    break
                ctl.step_turn()
            state = ctl.engine.state
            log = hashlib.sha256("\n".join(state.log).encode()).hexdigest()
            return (f"{state.turn_count}|{state.clock!r}|{state.total_damage!r}|"
                    f"{sorted(state.damage_by_actor.items())}|{log}")

        assert run(False) == run(True)
