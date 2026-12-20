"""光锥白值三围：全族一张表 + 参数化。

白值 = 装备员底值（hp 3000 / atk 1000 / def 0）+ 光锥白值；有命途门的族命途不符时
机制不挂、白值照给，无命途门的族面板按 S1 常驻百分比件折算。
"""
from __future__ import annotations

import pytest
import yaml

from hsr_nous.common.paths import repo_root
from tests._kit import actor, make_engine, mods, stats, team, wearer
from tests._lc_white import FAMILIES, GATED, WHITE, panel_mult, white

LC_DIR = repo_root() / "data" / "library" / "light_cones"
OFF_PATH = {"destruction": "hunt"}          # 命途不符的对照命途
CASES = [(path, lc) for path, ids in FAMILIES.items() for lc in sorted(ids)]


def _engine(lc_id, path=None):
    return make_engine(team(wearer(lc_id, path=path)))


def _assert_panel(lc_id, path=None):
    hp, atk, dfn = white(lc_id)
    m = panel_mult(lc_id)
    p = stats(_engine(lc_id, path), "w")
    assert p["hp"] == pytest.approx((3000 + hp) * m.get("hp", 1.0)), f"{lc_id} hp"
    assert p["atk"] == pytest.approx((1000 + atk) * m.get("atk", 1.0)), f"{lc_id} atk"
    assert p["def_"] == pytest.approx(dfn * m.get("def", 1.0)), f"{lc_id} def"


@pytest.mark.parametrize("lc_id", sorted(WHITE))
def test_actor_white(lc_id):
    """基础白值（Layer 0）= 底值 + 光锥白值，不受常驻件扰动。"""
    hp, atk, dfn = white(lc_id)
    st = actor(_engine(lc_id), "w").actor.stats
    assert (st.hp, st.atk, st.def_) == pytest.approx((3000 + hp, 1000 + atk, dfn)), lc_id


@pytest.mark.parametrize("path,lc_id", [c for c in CASES if c[0] in GATED])
def test_off_path_panel(path, lc_id):
    """有命途门的族：命途不符时面板只有白值（机制件不挂）。"""
    _assert_panel(lc_id, OFF_PATH.get(path, "destruction"))


@pytest.mark.parametrize("path,lc_id", [c for c in CASES if c[0] not in GATED])
def test_panel(path, lc_id):
    """无命途门的族：面板 = 白值 × S1 常驻百分比件。"""
    _assert_panel(lc_id)


@pytest.mark.parametrize("lc_id", sorted(FAMILIES["shaman"]))
def test_shaman_off_path_no_mechanism(lc_id):
    """同谐族：命途不符时机制件一个不挂。"""
    assert not mods(_engine(lc_id, "destruction"), "w"), lc_id


@pytest.mark.parametrize("lc_id", sorted(WHITE))
def test_fixture_pinned(lc_id):
    """fixture 数值区 = 表值（防手滑）。"""
    f = next(LC_DIR.glob(f"{lc_id}_*.yaml"))
    base = yaml.safe_load(f.read_text(encoding="utf-8"))["base_stats"]
    assert (base["hp"], base["atk"], base["def"]) == pytest.approx(white(lc_id)), lc_id
