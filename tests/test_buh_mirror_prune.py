"""buh_mirror prune 钉版豁免（防 CI 数据快照 404 死锁）.

prune「只留最新 keep 个」旧无条件删旧——若钉版（pins.py SNAPSHOT_TAG）挪钉 PR 未及时合，
钉版被删 → CI 下载 404 → 挪钉 PR 的 CI 也 404 合不了 → 死锁。豁免钉版永不被删根治。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import buh_mirror as bm  # noqa: E402


class _FakePins:
    def __init__(self, tag):
        self._text = f'SNAPSHOT_TAG = "{tag}"\n'

    def read_text(self, encoding="utf-8"):
        return self._text


def _releases(tags):
    # created_at 与 tag 日期一致（tags 按新→旧传入）
    return [{"tag_name": f"data-full-{d}", "created_at": f"2026-{d[4:6]}-{d[6:8]}"}
            for d in tags]


def test_prune_exempts_pinned_tag(monkeypatch):
    # 钉版 20261101 是旧版（不在最新 2 个里），须豁免不删
    monkeypatch.setattr(bm, "PINS_PATH", _FakePins("data-full-20261101"))
    monkeypatch.setattr(bm, "_gh_api",
                        lambda url: _releases(["20261205", "20261203", "20261101", "20261015"]))
    deleted = []
    monkeypatch.setattr(bm, "_run", lambda cmd: deleted.append(cmd[3])
                        if cmd[:3] == ["gh", "release", "delete"] else None)
    bm.cmd_prune(argparse.Namespace(keep=2))
    assert "data-full-20261101" not in deleted, "钉版须豁免（防 404 死锁）"
    assert "data-full-20261015" in deleted, "更旧的须删"
    assert "data-full-20261205" not in deleted and "data-full-20261203" not in deleted


def test_prune_keeps_latest_when_pin_current(monkeypatch):
    # 钉版已是最新——正常留最新 keep 个，钉版自然在内
    monkeypatch.setattr(bm, "PINS_PATH", _FakePins("data-full-20261205"))
    monkeypatch.setattr(bm, "_gh_api",
                        lambda url: _releases(["20261205", "20261203", "20261101"]))
    deleted = []
    monkeypatch.setattr(bm, "_run", lambda cmd: deleted.append(cmd[3])
                        if cmd[:3] == ["gh", "release", "delete"] else None)
    bm.cmd_prune(argparse.Namespace(keep=2))
    assert deleted == ["data-full-20261101"], "钉版最新时正常删最旧"
