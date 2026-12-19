"""裂伤敌类型系数按敌人档位取值（02_damage_formula §裂伤：精英/首领 7%、普通 16%）.

数据链：monster.json rank → 敌人模板 `rank` → Actor.rank → 裂伤档位（rulebook
break_effects.physical.bleed_rank_tier）。未标注回落 actor_type 推导（怪物一律精英档——
手写沙包/测试假人/旧模板口径不变）；词表外的档位编译期与运行期都显式报错。
"""
from __future__ import annotations

import json

import pytest

from hsr_nous.adapters.template_generator import generate_enemy_template
from hsr_nous.pipeline.enemies.loader import get_monster_meta
from hsr_nous.sim.compile.stage_compiler import StageCompiler
from hsr_nous.sim.save_load import restore_into
from hsr_nous.sim_schema.config_ai import MONSTER_RANK_VALUES
from hsr_nous.sim_schema.rulebook import get_rulebook
from tests._builders import engine_vs_dummy, make_dummy

NORMAL_RANKS = ("Minion", "MinionLv2")
ELITE_RANKS = ("Elite", "LittleBoss", "BigBoss")


def _engine():
    # 低血量假人：让「系数 × 生命上限」项小于 cap，档位差异才看得见
    return engine_vs_dummy(enemies=[make_dummy("e1", hp=10000, max_toughness=100)])


class TestBleedTier:
    def test_rulebook_tier_table_covers_rank_vocabulary(self):
        table = get_rulebook().break_effects["physical"]["bleed_rank_tier"]
        assert set(table) == set(MONSTER_RANK_VALUES), "档位表须覆盖 monster.json rank 全词表"
        assert set(table.values()) == {"normal", "elite"}, "取值即 bleed_coeff 的键"

    @pytest.mark.parametrize("rank", NORMAL_RANKS)
    def test_normal_ranks(self, rank):
        eng = _engine()
        foe = eng.state.actors["e1"]
        foe.actor.rank = rank
        base, tier = eng.pipeline._bleed_base_multi(foe)
        assert tier == "normal"
        assert base == pytest.approx(0.16 * 10000), "普通 16%"

    @pytest.mark.parametrize("rank", ELITE_RANKS)
    def test_elite_and_boss_ranks(self, rank):
        eng = _engine()
        foe = eng.state.actors["e1"]
        foe.actor.rank = rank
        base, tier = eng.pipeline._bleed_base_multi(foe)
        assert tier == "elite"
        assert base == pytest.approx(0.07 * 10000), "精英/首领 7%"

    def test_unlabeled_falls_back_to_actor_type(self):
        eng = _engine()
        assert eng.pipeline._bleed_tier(eng.state.actors["e1"].actor) == "elite", "怪物未标注 → 旧口径"
        assert eng.pipeline._bleed_tier(eng.state.actors["hero"].actor) == "normal"

    def test_unknown_rank_raises(self):
        eng = _engine()
        foe = eng.state.actors["e1"]
        foe.actor.rank = "Boss"
        with pytest.raises(ValueError, match="裂伤档位未知"):
            eng.pipeline._bleed_tier(foe.actor)


class TestRankCompileChain:
    def test_inline_enemy_rank_reaches_actor(self):
        compiled = StageCompiler().compile({
            "stage_id": "t", "enemies": [{"actor_id": "e1", "name": "小怪", "rank": "MinionLv2"}],
        })
        assert compiled.enemies[0].rank == "MinionLv2"

    def test_inline_enemy_unknown_rank_rejected(self):
        with pytest.raises(ValueError, match="rank 非法"):
            StageCompiler().compile({
                "stage_id": "t", "enemies": [{"actor_id": "e1", "name": "小怪", "rank": "Boss"}],
            })

    def test_inline_enemy_without_rank_stays_unlabeled(self):
        compiled = StageCompiler().compile({"stage_id": "t", "enemies": [{"actor_id": "e1", "name": "沙包"}]})
        assert compiled.enemies[0].rank == ""

    def test_generated_enemy_template_carries_rank(self):
        meta = get_monster_meta("1002011")
        if meta is None:
            pytest.skip("monster.json 缺失")
        tpl = generate_enemy_template("1002011", level=80)
        assert tpl["rank"] == meta["rank"] == "MinionLv2"

    def test_save_restore_keeps_rank(self):
        eng = _engine()
        eng.state.actors["e1"].actor.rank = "Elite"
        save = json.loads(json.dumps(eng.save_state(), ensure_ascii=False))

        restored = _engine()
        restore_into(restored, save)

        assert restored.state.actors["e1"].actor.rank == "Elite"
