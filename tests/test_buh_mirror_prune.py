"""buh_mirror prune 钉版豁免（防 CI 数据快照 404 死锁）+ 钉版读数格式无关.

prune「只留最新 keep 个」旧无条件删旧——若钉版（pins.py SNAPSHOT_TAG）挪钉 PR 未及时合，
钉版被删 → CI 下载 404 → 挪钉 PR 的 CI 也 404 合不了 → 死锁。豁免钉版永不被删根治。

钉版读数走 runpy 执行真文件取常量，不字符串切分——换引号/加注释不该影响读数；
另钉「工作目录读数 == 模块常量」，防路径/安装方式漂移（不写死 tag，挪钉不过期）。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import buh_mirror as bm  # noqa: E402


def _pins_file(tmp_path, tag, *, single_quotes=False, comment=False):
    """造一份真 pins.py（runpy 要真文件，不能用只有 read_text 的假对象）."""
    q = "'" if single_quotes else '"'
    body = f"SNAPSHOT_TAG = {q}{tag}{q}"
    if comment:
        body = "#: 钉值\n" + body + "  # 行尾注释\n"
    p = tmp_path / "pins.py"
    p.write_text(body + "\n", encoding="utf-8")
    return p


def _releases(tags):
    # created_at 与 tag 日期一致（tags 按新→旧传入）
    return [{"tag_name": f"data-full-{d}", "created_at": f"2026-{d[4:6]}-{d[6:8]}"}
            for d in tags]


def test_prune_exempts_pinned_tag(monkeypatch, tmp_path):
    # 钉版 20261101 是旧版（不在最新 2 个里），须豁免不删
    monkeypatch.setattr(bm, "PINS_PATH", _pins_file(tmp_path, "data-full-20261101"))
    monkeypatch.setattr(bm, "_gh_api",
                        lambda url: _releases(["20261205", "20261203", "20261101", "20261015"]))
    deleted = []
    monkeypatch.setattr(bm, "_run", lambda cmd: deleted.append(cmd[3])
                        if cmd[:3] == ["gh", "release", "delete"] else None)
    bm.cmd_prune(argparse.Namespace(keep=2))
    assert "data-full-20261101" not in deleted, "钉版须豁免（防 404 死锁）"
    assert "data-full-20261015" in deleted, "更旧的须删"
    assert "data-full-20261205" not in deleted and "data-full-20261203" not in deleted


def test_prune_keeps_latest_when_pin_current(monkeypatch, tmp_path):
    # 钉版已是最新——正常留最新 keep 个，钉版自然在内
    monkeypatch.setattr(bm, "PINS_PATH", _pins_file(tmp_path, "data-full-20261205"))
    monkeypatch.setattr(bm, "_gh_api",
                        lambda url: _releases(["20261205", "20261203", "20261101"]))
    deleted = []
    monkeypatch.setattr(bm, "_run", lambda cmd: deleted.append(cmd[3])
                        if cmd[:3] == ["gh", "release", "delete"] else None)
    bm.cmd_prune(argparse.Namespace(keep=2))
    assert deleted == ["data-full-20261101"], "钉版最新时正常删最旧"


def test_pinned_tag_read_is_format_agnostic(monkeypatch, tmp_path):
    """单引号 + 注释仍读对——字符串切分口径在此会抠错或抛异常."""
    monkeypatch.setattr(bm, "PINS_PATH",
                        _pins_file(tmp_path, "data-full-20261205",
                                   single_quotes=True, comment=True))
    assert bm._pinned_tag() == "data-full-20261205"


def test_pinned_tag_matches_real_module():
    """工作目录读数 == 模块常量（真文件，不写死 tag——CD 挪钉后本测试不过期）."""
    from hsr_nous.pipeline import pins
    assert bm._pinned_tag() == pins.SNAPSHOT_TAG
