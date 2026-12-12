"""决策点窗口等待单源：web / segment / e2e 四个测试文件共用.

规矩「**断言几样等几样**」——等待条件必须覆盖调用方随后断言的内容，否则读到
过期或不符的窗口就炸（同相位复查尤甚：连放环 ultimate→ultimate、逐段
segment→segment、逐窗 skip）。此规矩 2026-10-15 立于 web_e2e，但四个文件各自
实现 helper、能力不一致，导致 web API 层漏到 2026-12-10 才炸（CI 并行拉宽
竞态窗口）。**能力集中在此**：加一种条件只改 `_PROJECTIONS` 一行，四个文件
自动都有，不会再出现「这边有那边没有」。

传输解耦：`read_state` 是零参函数返回 `/api/state` 的 dict——HTTP TestClient
与浏览器桥都能传。进程内拿得到会话信号时**阻塞等窗口变更再读**（不轮询空转），
拿不到（浏览器 / 假 client）退回定时轮询。
"""
from __future__ import annotations

import time
from typing import Any, Callable

#: 派生值投影：条件键 → 从 pending 取比较值。未列出的键按字段直接相等。
_PROJECTIONS: dict[str, Callable[[dict], Any]] = {
    "actor_id": lambda p: p.get("actor_id"),
    "ready_ids": lambda p: [r["actor_id"] for r in p.get("ready") or []],
    "choice_names": lambda p: [c["name"] for c in p.get("choices") or []],
}


def session_signal(client: Any) -> Any:
    """从 TestClient 取进程内会话信号（拿不到返回 None → 退回定时轮询）."""
    state = getattr(getattr(client, "app", None), "state", None)
    return getattr(state, "web_session", None)


#: 本进程内建过的 web 会话——autouse 收尾兜底用（任何阶段失败都放行在途线程）
_LIVE_SESSIONS: list = []


def tracked_app(factory: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """调 app 工厂并登记会话，供 `release_all_sessions` 收尾兜底.

    阻塞型请求（/api/step 等）跑在 TestClient 的执行器线程里；断言中途失败时
    handler 仍挂在决策点等 Event，`concurrent.futures` 的 atexit 钩子会 join
    执行器线程 → pytest 退不出。登记会话让 autouse fixture 无论测试死在哪一阶段
    都能放行。
    """
    app = factory(*args, **kwargs)
    session = getattr(getattr(app, "state", None), "web_session", None)
    if session is not None:
        _LIVE_SESSIONS.append(session)
    return app


def release_all_sessions() -> None:
    """放行所有登记会话的在途线程，并清空登记表.

    **先切自动再敲钟**：只敲钟的话，引擎在手动模式下被唤醒后会走到下一个决策点
    再次阻塞（各 hook 在 wait 前 clear()，之前敲的钟失效）→ 线程并未真正放行。
    切自动后引擎不再开新窗口，敲钟即收尾。

    不走 `_release_pending`——缺陷回归时它正是敲错钟的那一个，兜底会失效。
    切自动失败不中断收尾（收尾抛异常会盖掉测试本身的失败信息）。
    """
    for session in _LIVE_SESSIONS:
        ctl = getattr(session, "ctl", None)
        if ctl is not None:
            try:
                ctl.set_auto()
            except Exception:
                pass
        for event in ("_action_event", "_target_event", "_ult_event", "_segment_event"):
            ev = getattr(session, event, None)
            if ev is not None:
                ev.set()
    _LIVE_SESSIONS.clear()


def _matches(p: Any, phase: str, want: dict) -> bool:
    if not p or p.get("phase") != phase:
        return False
    for key, expected in want.items():
        got = _PROJECTIONS[key](p) if key in _PROJECTIONS else p.get(key)
        if got != expected:
            return False
    return True


def wait_pending(read_state: Callable[[], dict], phase: str, *,
                 signal: Any = None, timeout: float = 10.0, **want) -> dict:
    """等指定阶段的决策点窗口——条件不满足就继续等，绝不返回不符的窗口.

    read_state: 零参函数，返回 /api/state 的 dict（可顺带喂事件 drain）
    signal:     进程内会话（`pending_seq` + `wait_pending_change`）。有则阻塞等
                窗口变更再读；**先取序号再读状态**，顺序反了会漏唤醒
    want:       等待条件，须覆盖随后断言的内容（`_PROJECTIONS` 派生值 / 其余字段直比）
    timeout:    锚「永不满足」边界（真挂死才触），不锚典型耗时；带载下引擎推进
                可远慢于开发机，调超时是续命不是根治

    同相位复查（连放环 / 逐段 / 逐窗 skip）不需要「排除上一窗」参数：choose 与
    换局放行都**先关窗口再放行引擎**，旧窗在答复返回时已不存在，等到有窗口必是新的。
    """
    deadline = time.monotonic() + timeout
    while True:
        seq = signal.pending_seq if signal is not None else 0
        p = read_state().get("pending")
        if _matches(p, phase, want):
            return p
        left = deadline - time.monotonic()
        if left <= 0:
            raise AssertionError(
                f"{phase} 阶段决策点未出现（条件 {want}；当前 {p}）")
        if signal is None:
            time.sleep(min(0.05, left))
            continue
        try:
            signal.wait_pending_change(seq, timeout=left)
        except TimeoutError:
            raise AssertionError(
                f"{phase} 阶段决策点未出现（等窗口变更超时；当前 {p}）") from None
