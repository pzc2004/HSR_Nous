"""宿主函数表：单条目记忆 + 惰性只读视图（`_hook_functions`）.

性能向改动的行为钉。记忆命中必须与重建等价——前提是函数表里全是调用时读活对象的闭包
（构建期零求值）；记忆也不得跨深拷贝泄漏到克隆引擎（否则克隆会拿到绑着旧引擎的闭包）；
返回的表是惰性只读视图：不读不建，调用方改不了、也就伤不到记忆。
"""
from __future__ import annotations

import copy

import pytest

from hsr_nous.sim.engine import CombatEngine
from tests._builders import engine_vs_dummy


def _counting(eng: CombatEngine):
    """包一层构建体计数（只装在本实例上；深拷贝用例不装，避免计数闭包跟着拷过去）."""
    calls = {"n": 0}
    orig = eng._hooks._build_hook_functions

    def counting(*args, **kwargs):
        calls["n"] += 1
        return orig(*args, **kwargs)

    eng._hooks._build_hook_functions = counting  # type: ignore[method-assign]
    return calls


def _foe(eng: CombatEngine):
    return next(a for aid, a in eng.state.actors.items() if aid != "hero")


def _touch(table) -> None:
    """读一次表 → 触发惰性构建（计数用例靠它把「请求」变成「构建」）."""
    table["stacks"]


class TestHookFnMemoReuse:
    def test_same_args_reuses_build_and_shares_table(self):
        eng = engine_vs_dummy()
        calls = _counting(eng)
        st = eng.state.actors["hero"]
        payload = {"flag": True}

        first = eng._hooks._hook_functions(st, payload)
        second = eng._hooks._hook_functions(st, payload)

        assert calls["n"] == 0, "没读到表就不该构建"
        assert first is second, "同参连续索取共用同一张惰性表"
        assert first["stacks"] is second["stacks"], "首次读取才构建，闭包只建一次"
        assert calls["n"] == 1

    def test_any_arg_change_rebuilds(self):
        eng = engine_vs_dummy()
        calls = _counting(eng)
        st = eng.state.actors["hero"]
        foe = _foe(eng)
        payload = {"flag": True}

        _touch(eng._hooks._hook_functions(st, payload))
        _touch(eng._hooks._hook_functions(st, dict(payload)))                  # payload 换了对象
        _touch(eng._hooks._hook_functions(foe, payload))                       # st 换了
        _touch(eng._hooks._hook_functions(st, payload, _roll_readonly=True))   # 求值域换了
        assert calls["n"] == 4

        _touch(eng._hooks._hook_functions(st, payload))                        # 只记一条 → 回头要重建
        assert calls["n"] == 5

    def test_equal_but_distinct_payload_is_not_reused(self):
        """按身份比、不按值比——等值的新 dict 是另一次求值语境."""
        eng = engine_vs_dummy()
        calls = _counting(eng)
        st = eng.state.actors["hero"]

        _touch(eng._hooks._hook_functions(st, {"flag": True}))
        _touch(eng._hooks._hook_functions(st, {"flag": True}))

        assert calls["n"] == 2

    def test_equal_but_distinct_state_is_not_reused(self):
        """st 同理：ActorState 是逐字段比等的 dataclass，深拷贝后 `==` 成立但不是同一对象.

        按值比会把闭包绑到另一个状态上——后果钉：换掉 twin 的 actor_id 后，来源计数
        必须跟着 twin 走。
        """
        eng = engine_vs_dummy()
        calls = _counting(eng)
        st = eng.state.actors["hero"]
        payload = {"flag": True}

        _touch(eng._hooks._hook_functions(st, payload))
        twin = copy.deepcopy(st)
        assert twin == st and twin is not st and twin.actor is not st.actor
        fns = eng._hooks._hook_functions(twin, payload)

        assert calls["n"] == 1, "twin 的表还没读到，尚未构建"
        _touch(fns)
        assert calls["n"] == 2, "等值不同一的 st 必须各建各的"
        twin.actor.actor_id = "twin"
        eng._resource_provenance[("twin", "R")] = {"src"}
        assert fns["unique_sources"]("R") == 1.0, "闭包绑的是 twin 自己"

    def test_closures_read_live_state_not_build_snapshot(self):
        """命中记忆拿到的闭包读的仍是活对象：引擎状态与 payload 原地改写都即时生效."""
        eng = engine_vs_dummy()
        st = eng.state.actors["hero"]
        payload = {"flag": True}

        probe = eng._hooks._hook_functions(st, payload)
        assert (probe["unique_sources"]("R"),
                probe["count_selected"]("enemies", "$event.flag")) == (0.0, 1.0)

        # 重新起一次构建，紧接着同参再取——中间不许有别的索取（嵌套求值会把单条记忆挤掉）
        prime = eng._hooks._hook_functions(st, payload)
        hit = eng._hooks._hook_functions(st, payload)
        assert hit["stacks"] is prime["stacks"], "确实是记忆命中"

        # 命中之后才原地改写（对象身份不变）：闭包读活对象，结果必须跟着变
        eng._resource_provenance[(st.actor.actor_id, "R")] = {"src"}
        payload["flag"] = False
        assert hit["unique_sources"]("R") == 1.0, "读的是活引擎状态"
        assert hit["count_selected"]("enemies", "$event.flag") == 0.0, "读的是活 payload"

    def test_unused_table_never_builds(self):
        """不读不建；真值判断（求值器 `functions or {}`）也不得触发构建."""
        eng = engine_vs_dummy()
        calls = _counting(eng)
        st = eng.state.actors["hero"]

        table = eng._hooks._hook_functions(st, {"flag": True})

        assert calls["n"] == 0, "只索取不读：零构建"
        assert bool(table) is True and calls["n"] == 0, "真值判断不触发构建"
        assert "stacks" in table and calls["n"] == 1, "读到才建，且只建一次"

    def test_evaluator_builds_only_when_expression_calls_a_function(self):
        """端到端：不调宿主函数的表达式零构建，调了才建."""
        eng = engine_vs_dummy()
        calls = _counting(eng)
        st = eng.state.actors["hero"]
        ctx = eng._hook_ctx(st, {})

        plain = eng._expr.compile("1 + 1", layer="effect")
        with_fn = eng._expr.compile("enemies_alive()", layer="effect")
        eng._expr.evaluate(plain, ctx, functions=eng._hooks._hook_functions(st, {}))
        assert calls["n"] == 0, "不调宿主函数的表达式：零构建"

        eng._expr.evaluate(with_fn, ctx, functions=eng._hooks._hook_functions(st, {}))
        assert calls["n"] == 1, "调宿主函数：构建一次"

    def test_returned_table_is_read_only(self):
        """返回的是只读视图：调用方改不动（当场 TypeError），记忆里的表原样."""
        eng = engine_vs_dummy()
        st = eng.state.actors["hero"]
        payload = {"flag": True}

        table = eng._hooks._hook_functions(st, payload)
        with pytest.raises(TypeError):
            table["stacks"] = None
        with pytest.raises(TypeError):
            del table["roll"]

        again = eng._hooks._hook_functions(st, payload)
        assert again is table, "命中拿到的还是那张表"
        assert callable(again["stacks"]) and callable(again["roll"])


class TestHookFnMemoDeepcopy:
    def test_clone_never_serves_original_closures(self):
        """深拷贝（debug 检查点）后，克隆引擎拿到的是自己新建的闭包。

        记忆若跟着拷过去，克隆自己的 st 恰是记忆里那个 st 的深拷贝，载荷也可能是同一个
        对象——累积队列里的载荷快照与记忆是同一次深拷贝产出的同一份，`is` 会命中并返回
        绑着旧引擎的闭包。下面照这条真实路径走，并用「只有克隆引擎才有的来源记录」钉死：
        读不到即说明闭包还绑在原引擎上。
        """
        eng = engine_vs_dummy()
        st = eng.state.actors["hero"]
        payload = {"flag": True}
        original = eng._hooks._hook_functions(st, payload)
        eng._hooks._acc_queues[0] = [payload]           # 载荷也会被深拷贝走（如累积队列快照）

        clone = copy.deepcopy(eng)
        clone_st = clone.state.actors["hero"]
        carried = clone._hooks._acc_queues[0][0]        # 克隆自己那份载荷
        assert clone_st is not st and carried is not payload

        clone._resource_provenance[(clone_st.actor.actor_id, "R")] = {"src"}
        served = clone._hooks._hook_functions(clone_st, carried)

        assert served["stacks"] is not original["stacks"], "克隆不得复用原引擎的闭包"
        assert served["unique_sources"]("R") == 1.0, "闭包必须绑克隆自己的引擎"

    def test_original_memo_survives_deepcopy(self):
        eng = engine_vs_dummy()
        calls = _counting(eng)
        st = eng.state.actors["hero"]
        payload = {"flag": True}

        first = eng._hooks._hook_functions(st, payload)
        copy.deepcopy(eng)
        second = eng._hooks._hook_functions(st, payload)
        assert second is first, "拷走一份不影响原引擎自己的记忆"

        _touch(second)
        assert calls["n"] == 1, "记忆还在：首次读取只建一次"
