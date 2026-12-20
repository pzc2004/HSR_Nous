"""聊天桥测试共享件：假 ACP 对端 client、预设 handler 与 SSE 事件读取."""

from __future__ import annotations

import asyncio
import json
import socket
import threading
from collections.abc import Callable
from typing import Any

from hsr_nous.agents.acp_client import AcpClient
from tests._acp_fake import Handler, Peer, _PipeTransport

SESSION_ID = "srv-sid-1"


def make_fake_client(
    handler: Handler, holder: dict[str, Any], ready: threading.Event
) -> AcpClient:
    """造注入假对端的 AcpClient：spawn 在 app 事件循环里同时起 handler 任务。

    ``holder["peer"]`` 拿到假对端句柄（断言收到的帧），``ready`` 在管道就绪时 set。
    """

    client_sock, server_sock = socket.socketpair()

    async def spawn() -> _PipeTransport:
        reader, writer = await asyncio.open_connection(sock=client_sock)
        server_reader, server_writer = await asyncio.open_connection(sock=server_sock)
        peer = Peer(server_reader, server_writer)
        holder["peer"] = peer
        ready.set()

        async def run() -> None:
            try:
                await handler(peer)
            finally:
                await peer.aclose()

        asyncio.create_task(run(), name="acp-fake-peer")
        return _PipeTransport(reader, writer)

    return AcpClient(argv=["fake"], env={}, cwd="/", spawn=spawn)


def _read_events(stream, stop: Callable[[dict[str, Any]], bool]) -> list[dict[str, Any]]:
    """从 TestClient SSE 流里收事件，直到 stop(event) 为真（或流断）。"""
    events: list[dict[str, Any]] = []
    for line in stream.iter_lines():
        if not line.startswith("data: "):
            continue
        event = json.loads(line[len("data: "):])
        events.append(event)
        if stop(event):
            break
    return events


# ---------------------------------------------------------------------------
# 假对端 handler：交错推 update 再结算（验桥在 prompt 在途期间持续泵）
# ---------------------------------------------------------------------------


async def chatty_handler(peer: Peer) -> None:
    while True:
        message = await peer.read()
        if message is None:
            return
        method = message.get("method")
        if method == "session/new":
            peer.respond(message, {
                "sessionId": SESSION_ID,
                "configOptions": [{
                    "id": "model", "type": "select", "currentValue": "deepseek",
                    "options": [
                        {"group": "deepseek-official", "name": "DS",
                         "options": [{"value": "ds", "name": "ds"}]},
                        {"group": "openai-gateway", "name": "GW",
                         "options": [{"value": '["openai-gateway","m"]', "name": "m"}]},
                    ],
                }],
            })
            await peer.drain()
        elif method == "session/set_config_option":
            peer.respond(message, {"configOptions": []})
            await peer.drain()
        elif method == "session/list":
            peer.respond(message, {"sessions": []})
            await peer.drain()
        elif method == "session/prompt":
            assert message["params"]["sessionId"] == SESSION_ID
            peer.notify_update(SESSION_ID, {
                "sessionUpdate": "agent_message_chunk", "messageId": "m1",
                "content": {"type": "text", "text": "你好"}})
            peer.notify_update(SESSION_ID, {
                "sessionUpdate": "tool_call", "toolCallId": "t1",
                "title": "mcp__nous__read_report", "status": "in_progress",
                "rawInput": {"trial_id": "x"}})
            peer.notify_update(SESSION_ID, {
                "sessionUpdate": "tool_call_update", "toolCallId": "t1",
                "status": "completed"})
            peer.notify_update(SESSION_ID, {
                "sessionUpdate": "usage_update", "used": 42, "size": 128})
            await peer.drain()
            await asyncio.sleep(0.05)
            peer.respond(message, {"stopReason": "end_turn"})
            await peer.drain()


async def resumable_handler(peer: Peer) -> None:
    """模拟带一个已落盘（可恢复）会话的对端：session/list 报 disk-1。"""

    while True:
        message = await peer.read()
        if message is None:
            return
        method = message.get("method")
        if method == "session/new":
            peer.respond(message, {"sessionId": SESSION_ID, "configOptions": []})
            await peer.drain()
        elif method == "session/list":
            peer.respond(message, {"sessions": [{"sessionId": "disk-1"}]})
            await peer.drain()
        elif method == "session/resume":
            assert message["params"]["sessionId"] == "disk-1"
            peer.respond(message, {"sessionId": "disk-1", "configOptions": []})
            await peer.drain()
        elif method == "session/prompt":
            peer.notify_update(SESSION_ID, {
                "sessionUpdate": "usage_update", "used": 42, "size": 128})
            await peer.drain()
            peer.respond(message, {"stopReason": "end_turn"})
            await peer.drain()
