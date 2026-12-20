"""额外回合与 buff 走字（03_actor §3.5 / mechanics 03 §3.4 / 05_effects grant_extra_turn）.

额外回合（insert / after_action / countdown）一律不计入回合数 → owner / source 两类 buff
tick 都不跑；after_action（「本回合不会结束」战技类）只排在 insert 队列之后。
"""
from __future__ import annotations

import pytest

from hsr_nous.sim.compile.build_compiler import BuildCompiler
from hsr_nous.sim.save_load import restore_into
from hsr_nous.sim.scheduler import EXTRA_AFTER_ACTION, EXTRA_COUNTDOWN, EXTRA_NORMAL
from hsr_nous.sim.state import Modifier
from tests._builders import engine_vs_dummy

#: (回合类型, 该回合是否走 buff tick)
KINDS = [("normal", True), (EXTRA_NORMAL, False), (EXTRA_AFTER_ACTION, False),
         (EXTRA_COUNTDOWN, False)]


def _foe(eng):
    return next(a for aid, a in eng.state.actors.items() if aid != "hero")


class TestExtraTurnBuffTick:
    @pytest.mark.parametrize("kind,ticks", KINDS)
    def test_owner_buff_tick_by_turn_kind(self, kind, ticks):
        eng = engine_vs_dummy()
        st = eng.state.actors["hero"]
        eng._apply_modifier(st, Modifier(
            modifier_id="BUFF", name="b", modifier_type="buff", duration=2))

        eng._run_turn(st, kind)

        assert st.modifiers["BUFF"].duration == (1 if ticks else 2), (
            f"{kind} 回合的 buff 走字口径不对（额外回合一律不消耗，只有普通回合走字）")

    @pytest.mark.parametrize("kind,ticks", KINDS)
    def test_source_anchored_buff_tick_by_turn_kind(self, kind, ticks):
        """施加者回合锚（tick_on=$modifier.source）：施加者的额外回合同样不走字."""
        eng = engine_vs_dummy()
        hero, foe = eng.state.actors["hero"], _foe(eng)
        assert eng._apply_modifier_spec(foe, {
            "modifier_id": "SRC_BUFF", "name": "src", "modifier_type": "buff",
            "duration": {"value": 2, "tick_on": "$modifier.source"},
        }, hero) is True

        eng._run_turn(hero, kind)

        assert foe.modifiers["SRC_BUFF"].duration == (1 if ticks else 2)

    def test_insert_extra_turn_keeps_buff_on_real_path(self):
        """调度器真实路径：普通回合扣 1 → insert 额外回合不扣 → 下个普通回合到期."""
        eng = engine_vs_dummy(max_av=500)                   # 缺省 50AV 只够 hero 动一次
        st = eng.state.actors["hero"]
        eng._apply_modifier(st, Modifier(
            modifier_id="BUFF", name="b", modifier_type="buff", duration=2))

        assert eng.step() is not None                       # hero 普通回合（spd 200 先动）
        assert st.modifiers["BUFF"].duration == 1

        eng.scheduler.grant_extra_turn("hero", EXTRA_NORMAL)
        assert eng.step() is not None                       # insert 额外回合
        assert st.modifiers["BUFF"].duration == 1, "insert 额外回合不消耗 buff 回合数"

        assert eng.step() is not None                       # 假人回合
        assert eng.step() is not None                       # hero 下个普通回合
        assert "BUFF" not in st.modifiers

    def test_after_action_extra_turn_keeps_buff_on_real_path(self):
        """调度器真实路径：普通回合扣 1 → after_action 额外回合不扣 → 下个普通回合到期."""
        eng = engine_vs_dummy(max_av=500)
        st = eng.state.actors["hero"]
        eng._apply_modifier(st, Modifier(
            modifier_id="BUFF", name="b", modifier_type="buff", duration=2))

        assert eng.step() is not None                       # hero 普通回合（spd 200 先动）
        assert st.modifiers["BUFF"].duration == 1

        eng.scheduler.grant_extra_turn("hero", EXTRA_AFTER_ACTION)
        assert eng.step() is not None                       # after_action 额外回合
        assert st.modifiers["BUFF"].duration == 1, "after_action 额外回合不消耗 buff 回合数"

        assert eng.step() is not None                       # 假人回合
        assert eng.step() is not None                       # hero 下个普通回合
        assert "BUFF" not in st.modifiers


class TestExtraTurnQueueOrder:
    def test_insert_before_after_action_before_normal(self):
        """after_action 排在 insert 队列之后、行动条之前（mechanics 03 §3.4）."""
        eng = engine_vs_dummy()
        eng.scheduler.grant_extra_turn("hero", EXTRA_AFTER_ACTION)
        eng.scheduler.grant_extra_turn("hero", EXTRA_NORMAL)

        kinds = [eng.scheduler.preview(3)[i][1] for i in range(3)]
        assert kinds == [EXTRA_NORMAL, EXTRA_AFTER_ACTION, "normal"]

    def test_next_actor_order_on_real_path(self):
        """真实路径（eng.step）也钉住顺序：insert 先于 after_action（不只 preview）."""
        eng = engine_vs_dummy(max_av=500)
        eng.scheduler.grant_extra_turn("hero", EXTRA_AFTER_ACTION)
        eng.scheduler.grant_extra_turn("hero", EXTRA_NORMAL)

        kinds = [eng.step()["kind"] for _ in range(2)]

        assert kinds == [EXTRA_NORMAL, EXTRA_AFTER_ACTION]

    def test_hook_queue_mode_maps_to_kind(self):
        eng = engine_vs_dummy()
        st = eng.state.actors["hero"]
        payload = {"source": "hero"}

        eng._run_hook_effect(st, {"effect_type": "grant_extra_turn"}, payload, {})
        eng._run_hook_effect(
            st, {"effect_type": "grant_extra_turn", "queue_mode": "after_action"}, payload, {})

        assert len(eng.scheduler._extra_queue) == 1, "缺省 insert"
        assert len(eng.scheduler._after_action_queue) == 1, "after_action 入独立队列"

    def test_hook_rejects_unknown_queue_mode(self):
        eng = engine_vs_dummy()
        st = eng.state.actors["hero"]
        with pytest.raises(ValueError, match="queue_mode 非法"):
            eng._run_hook_effect(
                st, {"effect_type": "grant_extra_turn", "queue_mode": "bogus"}, {"source": "hero"}, {})

    def test_save_restore_keeps_after_action_queue(self):
        eng = engine_vs_dummy()
        eng.scheduler.grant_extra_turn("hero", EXTRA_AFTER_ACTION)
        save = eng.save_state()

        restored = engine_vs_dummy()
        restore_into(restored, save)

        assert len(restored.scheduler._after_action_queue) == 1
        assert restored.scheduler._after_action_queue[0][1] == EXTRA_AFTER_ACTION


class TestQueueModeCompileGate:
    def test_modes_accepted(self):
        for mode in ("insert", "after_action"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "grant_extra_turn", "queue_mode": mode}], "模板 X hook(on_skill)")

    def test_unknown_mode_rejected(self):
        with pytest.raises(ValueError, match="queue_mode 非法"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "grant_extra_turn", "queue_mode": "bogus"}], "模板 X hook(on_skill)")

    def test_unknown_key_rejected(self):
        with pytest.raises(ValueError, match="未知键"):
            BuildCompiler()._validate_effects(
                [{"effect_type": "grant_extra_turn", "queue_mod": "insert"}], "模板 X hook(on_skill)")
