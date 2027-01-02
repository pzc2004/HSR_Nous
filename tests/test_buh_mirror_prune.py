"""buh_mirror prune 钉版豁免（防 CI 数据快照 404 死锁）+ 钉版读数格式无关.

prune「只留最新 keep 个」旧无条件删旧——若钉版（pins.py SNAPSHOT_TAG）挪钉 PR 未及时合，
钉版被删 → CI 下载 404 → 挪钉 PR 的 CI 也 404 合不了 → 死锁。豁免钉版永不被删根治。

钉版读数走 runpy 执行真文件取常量，不字符串切分——换引号/加注释不该影响读数；
另钉「工作目录读数 == 模块常量」，防路径/安装方式漂移（不写死 tag，挪钉不过期）。
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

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


def _tar_bytes(files):
    bio = io.BytesIO()
    with tarfile.open(fileobj=bio, mode="w:gz") as tf:
        for name, content in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            tf.addfile(info, io.BytesIO(content))
    return bio.getvalue()


def test_restore_pinned_snapshot_extracts_safe_base_and_uses_pins_url(monkeypatch, tmp_path):
    monkeypatch.setattr(bm, "PINS_PATH", _pins_file(tmp_path, "data-full-20261205"))
    payload = _tar_bytes({
        "fandom_skill_data.json": b"old fandom",
        "starrailres/index_new/cn/manifest.json": b"{}",
    })
    urls = []
    monkeypatch.setattr(bm, "_download", lambda url: urls.append(url) or payload)
    work = tmp_path / "work"
    work.mkdir()

    bm._restore_pinned_snapshot(work)

    assert (work / "fandom_skill_data.json").read_bytes() == b"old fandom"
    assert urls == [bm._release_url("data-full-20261205", "data-snapshot.tar.gz")]


@pytest.mark.parametrize("member_name", ["../escape.txt", "/tmp/escape.txt", "other_dir/file.txt"])
def test_restore_pinned_snapshot_rejects_unsafe_archive(monkeypatch, tmp_path, member_name):
    monkeypatch.setattr(bm, "PINS_PATH", _pins_file(tmp_path, "data-full-20261205"))
    payload = _tar_bytes({member_name: b"bad"})
    monkeypatch.setattr(bm, "_download", lambda url: payload)
    work = tmp_path / "work"
    work.mkdir()

    with pytest.raises(ValueError, match="快照"):
        bm._restore_pinned_snapshot(work)


def test_cmd_build_keeps_old_failed_sources_and_updates_successful_sources(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(bm, "PINS_PATH", _pins_file(tmp_path, "data-full-20261205"))
    seed = _tar_bytes({
        "fandom_skill_data.json": b"old-fandom",
        "tbgd_skill_data.json": b"old-tbgd-skill",
        "stages/hakushin/monster.json": b"{}",
        "turnbasedgamedata/MonsterSkillConfig.json": b"{}",
    })
    monkeypatch.setattr(bm, "_download", lambda url: seed)
    base_dir = tmp_path / "work"
    monkeypatch.setattr(bm.tempfile, "mkdtemp", lambda prefix: str(base_dir))
    validated = []
    monkeypatch.setattr(bm, "_overlay_frozen_buh", lambda work: None)

    def fake_run(cmd, **kwargs):
        assert cmd[:3] == ["uv", "run", "hsr-data"]
        work = Path(kwargs["env"]["HSR_NOUS_DATA_DIR"])
        assert (work / "fandom_skill_data.json").read_bytes() == b"old-fandom"
        (work / "tbgd_skill_data.json").write_bytes(b"new-tbgd-skill")
        return subprocess.CompletedProcess(
            cmd, 1, stdout="  [ok] tbgd_skill\n  [failed] fandom_semantic\n", stderr="HTTP 429\n")

    def fake_validate(work):
        validated.append(work)
        assert (work / "fandom_skill_data.json").read_bytes() == b"old-fandom"

    monkeypatch.setattr(bm.subprocess, "run", fake_run)
    monkeypatch.setattr(bm, "_validate_gates", fake_validate)
    out_dir = tmp_path / "out"
    out_dir.mkdir()

    bm.cmd_build(argparse.Namespace(tag="data-full-20990101", out_dir=str(out_dir), with_fandom=True))

    assert len(validated) == 1
    with tarfile.open(out_dir / "data-snapshot.tar.gz", "r:gz") as tf:
        assert tf.extractfile("fandom_skill_data.json").read() == b"old-fandom"
        assert tf.extractfile("tbgd_skill_data.json").read() == b"new-tbgd-skill"
    meta = json.loads((out_dir / ".mirror_outputs.json").read_text(encoding="utf-8"))
    assert meta["failed_sources"] == ["fandom_semantic"]


def test_cmd_build_refuses_to_repack_when_live_sources_all_failed(monkeypatch, tmp_path):
    monkeypatch.setattr(bm, "PINS_PATH", _pins_file(tmp_path, "data-full-20261205"))
    seed = _tar_bytes({"fandom_skill_data.json": b"old-fandom"})
    monkeypatch.setattr(bm, "_download", lambda url: seed)
    base_dir = tmp_path / "work"
    monkeypatch.setattr(bm.tempfile, "mkdtemp", lambda prefix: str(base_dir))
    monkeypatch.setattr(bm, "_overlay_frozen_buh",
                        lambda work: pytest.fail("活源全失败时不应进入发布打包"))
    monkeypatch.setattr(bm.subprocess, "run", lambda cmd, **kwargs: subprocess.CompletedProcess(
        cmd, 1, stdout="  [failed] starrailres\n  [failed] fandom_semantic\n", stderr="offline"))

    with pytest.raises(RuntimeError, match="活源"):
        bm.cmd_build(argparse.Namespace(
            tag="data-full-20990101", out_dir=str(tmp_path / "out"), with_fandom=True))


def _fake_git_run(calls, pr_url="https://github.com/pzc2004/HSR_Nous/pull/99"):
    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        if cmd[:3] == ["gh", "pr", "create"]:
            return subprocess.CompletedProcess(cmd, 0, stdout=pr_url + "\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
    return fake_run


def test_bump_default_pushes_reusable_branch_without_pr_or_merge(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(bm, "PINS_PATH", _pins_file(tmp_path, "data-full-20261205"))
    monkeypatch.setattr(bm, "_remote_branch_exists", lambda branch: False)
    monkeypatch.setattr(bm, "_has_staged_changes", lambda: True)
    calls = []
    monkeypatch.setattr(bm, "_run", _fake_git_run(calls))

    bm.cmd_bump(argparse.Namespace(tag="data-full-20990102", create_pr=False))

    commands = [" ".join(cmd) for cmd in calls]
    assert f"git checkout -B data/snapshot-pin-data-full-20990102 origin/main" in commands
    assert any(cmd.startswith("git push ") for cmd in commands)
    assert not any("gh pr create" in cmd or "gh pr merge" in cmd for cmd in commands)
    assert "https://github.com/pzc2004/HSR_Nous/pull/new/data/snapshot-pin-data-full-20990102" in capsys.readouterr().err


def test_bump_existing_branch_and_unchanged_pin_skips_commit(monkeypatch, tmp_path):
    monkeypatch.setattr(bm, "PINS_PATH", _pins_file(tmp_path, "data-full-20990102"))
    monkeypatch.setattr(bm, "_remote_branch_exists", lambda branch: True)
    monkeypatch.setattr(bm, "_has_staged_changes", lambda: False)
    calls = []
    monkeypatch.setattr(bm, "_run", _fake_git_run(calls))

    bm.cmd_bump(argparse.Namespace(tag="data-full-20990102", create_pr=False))

    commands = [" ".join(cmd) for cmd in calls]
    assert "git fetch origin data/snapshot-pin-data-full-20990102" in commands
    assert "git checkout -B data/snapshot-pin-data-full-20990102 FETCH_HEAD" in commands
    assert not any(cmd.startswith("git commit ") for cmd in commands)
    assert not any(cmd.startswith("gh ") for cmd in commands)


def test_bump_explicit_create_pr_does_not_auto_merge(monkeypatch, tmp_path):
    monkeypatch.setattr(bm, "PINS_PATH", _pins_file(tmp_path, "data-full-20261205"))
    monkeypatch.setattr(bm, "_remote_branch_exists", lambda branch: False)
    monkeypatch.setattr(bm, "_has_staged_changes", lambda: True)
    monkeypatch.setattr(bm, "_gh_api", lambda path: [])
    calls = []
    monkeypatch.setattr(bm, "_run", _fake_git_run(calls))

    bm.cmd_bump(argparse.Namespace(tag="data-full-20990102", create_pr=True))

    creates = [cmd for cmd in calls if cmd[:3] == ["gh", "pr", "create"]]
    assert len(creates) == 1
    assert not any(cmd[:3] == ["gh", "pr", "merge"] for cmd in calls)
    assert "auto-merge 已开启" not in " ".join(creates[0])


def test_bump_explicit_create_pr_reuses_existing_open_pr(monkeypatch, tmp_path):
    monkeypatch.setattr(bm, "PINS_PATH", _pins_file(tmp_path, "data-full-20261205"))
    monkeypatch.setattr(bm, "_remote_branch_exists", lambda branch: False)
    monkeypatch.setattr(bm, "_has_staged_changes", lambda: True)
    existing = "https://github.com/pzc2004/HSR_Nous/pull/77"
    monkeypatch.setattr(bm, "_gh_api", lambda path: [{"html_url": existing}])
    calls = []
    monkeypatch.setattr(bm, "_run", _fake_git_run(calls))

    bm.cmd_bump(argparse.Namespace(tag="data-full-20990102", create_pr=True))

    assert not any(cmd[:3] == ["gh", "pr", "create"] for cmd in calls)
    assert not any(cmd[:3] == ["gh", "pr", "merge"] for cmd in calls)
