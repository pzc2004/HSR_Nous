"""Research MCP 测试共享件：子进程启动参数与工具结果载荷解包."""

from __future__ import annotations

from pathlib import Path
import sys

from mcp import StdioServerParameters
from mcp.client.stdio import get_default_environment

from hsr_nous.common import repo_root


def server_parameters(root: Path) -> StdioServerParameters:
    env = get_default_environment()
    env.update({
        "HOME": str(root),
        "HSR_NOUS_RESEARCH_ROOT": str(root),
        "PYTHONPATH": str(repo_root() / "src"),
    })
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "hsr_nous.research.permissions.mcp"],
        env=env,
        cwd=root,
    )


def payload(result):
    assert not result.isError, result.content
    data = result.structuredContent
    assert data is not None
    if set(data) == {"result"}:
        return data["result"]
    return data
