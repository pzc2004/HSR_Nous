"""复活 / 锁血 / 月茧（v0.9，受击链末段四层分工）.

四层各就各位（engine._check_death docstring 为分工锚点）：
- 免死：before_take_damage waterfall cancel 伤害本身（test_death_immunity 已覆盖，此处只对轴分工）
- 锁血（modifier.hp_lock）：伤害照算，HP 钳 1
- 月茧（modifier.moon_cocoon + state.moon_cocoon_used）：留 1 血进月茧态；下次回合开始前
  受治疗/获盾解除，否则到期真死。次数语义（实战确认 2026-08-22）：**全队每场共用 1 次**
  （战斗级状态）；同一伤害事件多人同时致死 → 一次全部进茧；茧中全队无次数，
  任何人（含茧中人）再受致命击 → 直接真死（无"延迟倒下"）
- 复活（modifier.revive_percent）：HP 归零后消费复活件按百分比回拉（发 on_revive）
另：B9 原语 set_hp_to_percent（hook effect）。
"""
from __future__ import annotations

import math

from hsr_nous.sim.engine import MOON_COCOON_ID
from hsr_nous.sim.pipeline import MODE_EXPECTED
from hsr_nous.sim.policy_api import ScriptedPolicy
from hsr_nous.sim.state import Modifier, StateConfig
from hsr_nous.sim_schema.action import Action
from hsr_nous.sim_schema.actor import Actor, StatBlock
from hsr_nous.sim_schema.encounter import Encounter, TerminationConfig
from tests._builders import engine_of_parts
from tests._scheduler_debug import preview


def _ally(actor_id: str = "h", name: str = "实验员"):
    return Actor(actor_id=actor_id, name=name, level=80,
                 stats=StatBlock(hp=3000, def_=1000, spd=100, max_energy=100))


def _enemy():
    return Actor(actor_id="e", name="强敌", actor_type="monster", level=80,
                 stats=StatBlock(hp=1e9, atk=100000, spd=50, max_toughness=9999,
                                 weakness=["fire"]))


def _enemy_atk():
    return Action(action_id="e_atk", name="灭世一击", action_type="basic", target_type="single",
                  damage_type="physical", scaling=[{"atk": 1.0}], toughness_dmg=0)


def _enemy_aoe():
    return Action(action_id="e_aoe", name="灭世狂澜", action_type="basic", target_type="aoe",
                  damage_type="physical", scaling=[{"atk": 1.0}], toughness_dmg=0)


def _engine():
    enc = Encounter(encounter_id="t", name="t", actors=[_ally(), _enemy()],
                    termination=TerminationConfig(mode="fixed_av", max_action_value=250))
    eng = engine_of_parts(enc, actions_by_actor={"e": [_enemy_atk()]},
                          policy=ScriptedPolicy(rotation=["basic"]), mode=MODE_EXPECTED,
                          initial_sp=10, initial_energy_ratio=0.0)
    eng.setup()
    return eng


def _engine_pair():
    """双队友夹具：h / h2 同嘲讽（期望模式敌方单体恒打存活列表首位）."""
    enc = Encounter(encounter_id="t", name="t",
                    actors=[_ally(), _ally("h2", "实验员乙"), _enemy()],
                    termination=TerminationConfig(mode="fixed_av", max_action_value=250))
    eng = engine_of_parts(enc, actions_by_actor={"e": [_enemy_atk(), _enemy_aoe()]},
                          policy=ScriptedPolicy(rotation=["basic"]), mode=MODE_EXPECTED,
                          initial_sp=10, initial_energy_ratio=0.0)
    eng.setup()
    return eng


def _hit(eng):
    eng._execute_action(eng.state.actors["e"], _enemy_atk())


def _grant(eng, actor_id: str = "h"):
    st = eng.state.actors[actor_id]
    eng._apply_modifier(st, Modifier(
        modifier_id="COCOON_GRANT", name="月茧之庇", modifier_type="buff",
        duration=0, dispellable=False, moon_cocoon=True))
    return st


class TestHpLock:
    def test_lethal_hit_clamps_to_one(self):
        """锁血：致命伤害照算（有伤害日志），HP 留 1 不死."""
        eng = _engine()
        st = eng.state.actors["h"]
        eng._apply_modifier(st, Modifier(
            modifier_id="LOCK", name="锁血", modifier_type="buff", duration=0, hp_lock=True))
        _hit(eng)
        assert st.alive and math.isclose(st.current_hp, 1.0)
        assert any("灭世一击" in l and "造成" in l for l in eng.state.log), \
            "锁血不取消伤害（与免死 cancel 的分工）"
        _hit(eng)  # 第二击仍钳 1
        assert st.alive and math.isclose(st.current_hp, 1.0)

    def test_lock_expires_then_dies(self):
        """锁血件被摘除后，致命击正常死亡."""
        eng = _engine()
        st = eng.state.actors["h"]
        eng._apply_modifier(st, Modifier(
            modifier_id="LOCK", name="锁血", modifier_type="buff", duration=0, hp_lock=True))
        eng._remove_modifier(st, "LOCK", "expire")
        _hit(eng)
        assert not st.alive


class TestHpLockThreshold:
    """lock_threshold 比例地板（敌人 LockHP/LockTargetHP 直译）：HP 钳到 MaxHP×阈值.

    与布尔钳 1 的分工：阈值件是**地板**——HP 低于 MaxHP×阈值即钳住，不论是否致死
    （旧引擎只致死钳 1、阈值被丢，300万血 Boss 该锁 3万实锁 1）。数据锚：
    Monster_SW_Boss_01 LockHP Threshold=0.01 + OnLockHPThresholdReached。
    """

    def _grant(self, eng, threshold):
        st = eng.state.actors["h"]  # MaxHP 3000
        eng._apply_modifier(st, Modifier(
            modifier_id="LOCK", name="锁血", modifier_type="buff", duration=0,
            hp_lock=True, lock_threshold=threshold))
        return st

    def test_lethal_hit_clamps_to_threshold_not_one(self):
        eng = _engine()
        st = self._grant(eng, 0.3)
        _hit(eng)  # 灭世一击致死
        assert st.alive and math.isclose(st.current_hp, 900.0), \
            "应钳到 30%MaxHP=900，而非布尔口径的 1"
        assert any("锁血" in l and "900" in l for l in eng.state.log)
        _hit(eng)  # 第二击仍钳地板
        assert st.alive and math.isclose(st.current_hp, 900.0)

    def test_floor_clamps_non_lethal_hp(self):
        """正血但低于地板也钳（地板语义，区别于只在致死时钳）."""
        eng = _engine()
        st = self._grant(eng, 0.3)
        st.current_hp = 800.0  # >0 但 < 地板 900
        eng._check_death(st, "e")
        assert st.alive and math.isclose(st.current_hp, 900.0)

    def test_above_floor_untouched(self):
        eng = _engine()
        st = self._grant(eng, 0.3)
        st.current_hp = 1500.0  # 高于地板
        eng._check_death(st, "e")
        assert math.isclose(st.current_hp, 1500.0), "高于地板不钳"

    def test_threshold_zero_keeps_bool_clamp_one(self):
        """阈值 0（缺省）= 布尔老口径：致死钳 1（遐蝶族回归 guard）."""
        eng = _engine()
        st = self._grant(eng, 0.0)
        _hit(eng)
        assert st.alive and math.isclose(st.current_hp, 1.0)

    def test_multiple_locks_take_highest_floor(self):
        eng = _engine()
        st = eng.state.actors["h"]
        eng._apply_modifier(st, Modifier(
            modifier_id="L1", name="锁血甲", modifier_type="buff", duration=0,
            hp_lock=True, lock_threshold=0.3))
        eng._apply_modifier(st, Modifier(
            modifier_id="L2", name="锁血乙", modifier_type="buff", duration=0,
            hp_lock=True, lock_threshold=0.5))
        _hit(eng)
        assert st.alive and math.isclose(st.current_hp, 1500.0), "多件取最高地板 50%=1500"


class TestRevive:
    def test_revive_consumes_modifier_and_pulls_hp(self):
        """复活：HP 归零 → 消费复活件 → 按生命上限 50% 回拉 + on_revive 载荷."""
        eng = _engine()
        st = eng.state.actors["h"]
        eng._apply_modifier(st, Modifier(
            modifier_id="REV", name="复活", modifier_type="buff", duration=0,
            revive_percent=0.5, source_id="h"))
        events = []
        eng.bus.subscribe("on_revive", lambda et, p, ctx: events.append(dict(p)))
        _hit(eng)
        assert st.alive and math.isclose(st.current_hp, 1500.0)
        assert "REV" not in st.modifiers, "复活件已消费"
        assert events == [{"target": "h", "percent": 0.5, "hp": 1500.0, "source": "h"}]
        # 第二次致命击：无复活件 → 真死
        _hit(eng)
        assert not st.alive

    def test_no_revive_means_death(self):
        eng = _engine()
        st = eng.state.actors["h"]
        _hit(eng)
        assert not st.alive


class TestMoonCocoon:
    def test_enter_cocoon_consumes_team_charge(self):
        """进月茧：留 1 血 + 授予件消耗 + 全队次数消耗（战斗级状态，进 snapshot）."""
        eng = _engine()
        st = _grant(eng)
        _hit(eng)
        assert st.alive and math.isclose(st.current_hp, 1.0)
        assert MOON_COCOON_ID in st.modifiers
        assert "COCOON_GRANT" not in st.modifiers, "授予件已消耗"
        assert eng.state.moon_cocoon_used is True, "全队每场 1 次的次数已消耗（战斗级状态）"
        assert eng.state.snapshot()["moon_cocoon_used"] is True, "次数进 snapshot（纯净不变量载体）"

    def test_cocooned_target_takes_lethal_dies(self):
        """茧中补刀真死：月茧期间全队无次数，茧中人再受致命击 → 直接真死（无延迟倒下）."""
        eng = _engine()
        st = _grant(eng)
        exits = []
        eng.bus.subscribe("actor_exit", lambda et, p, ctx: exits.append(dict(p)))
        _hit(eng)
        assert MOON_COCOON_ID in st.modifiers
        _hit(eng)  # 茧中第二击：不再保 1 血
        assert not st.alive
        assert any(p.get("reason") == "death" for p in exits)

    def test_cocoon_expires_at_owner_turn_start(self):
        """到期真死：月茧在下次回合开始前未受治疗/未获护盾 → 倒下."""
        eng = _engine()
        st = _grant(eng)
        exits = []
        eng.bus.subscribe("actor_exit", lambda et, p, ctx: exits.append(dict(p)))
        _hit(eng)
        assert MOON_COCOON_ID in st.modifiers
        eng._tick_modifiers(st, "owner_turn_start")
        assert not st.alive and math.isclose(st.current_hp, 0.0)
        assert any(p.get("reason") == "death" for p in exits)
        assert any("月茧到期" in l for l in eng.state.log)

    def test_cocoon_released_by_heal(self):
        """月茧中受治疗 → 解除存活（到期不再倒下）；次数不返还，再受致命击 → 真死."""
        eng = _engine()
        st = _grant(eng)
        _hit(eng)
        assert MOON_COCOON_ID in st.modifiers
        eng._run_hook_effect(st, {"effect_type": "heal_self", "ratio": 0.4}, {}, {})
        assert MOON_COCOON_ID not in st.modifiers
        assert math.isclose(st.current_hp, 1.0 + 1200.0), "茧中留 1 血，治疗 40% 上限叠加"
        eng._tick_modifiers(st, "owner_turn_start")
        assert st.alive
        _hit(eng)  # 全队每场 1 次不返还：解除后再受致命击 → 真死
        assert not st.alive

    def test_cocoon_released_by_shield(self):
        """月茧中获得护盾 → 解除存活."""
        eng = _engine()
        st = _grant(eng)
        _hit(eng)
        eng._apply_modifier_spec(st, {"modifier_id": "SH_A", "name": "盾", "duration": 3,
                                      "shield": {"flat": 500.0}}, st)
        assert MOON_COCOON_ID not in st.modifiers
        eng._tick_modifiers(st, "owner_turn_start")
        assert st.alive

    def test_simultaneous_aoe_deaths_all_enter_cocoon(self):
        """同时死亡多人一起救：一次 AoE 同时致死 2 人 → 这 1 次机会把 2 个全部送进月茧."""
        eng = _engine_pair()
        h1 = _grant(eng, "h")
        h2 = _grant(eng, "h2")
        eng._execute_action(eng.state.actors["e"], _enemy_aoe())
        assert h1.alive and math.isclose(h1.current_hp, 1.0) and MOON_COCOON_ID in h1.modifiers
        assert h2.alive and math.isclose(h2.current_hp, 1.0) and MOON_COCOON_ID in h2.modifiers
        assert eng.state.moon_cocoon_used is True
        # 茧中全队无次数：任一茧中人再受致命击 → 真死；另一人受治疗解除 → 存活
        _hit(eng)  # 期望模式敌方单体打存活首位 h1
        assert not h1.alive
        eng._run_hook_effect(h2, {"effect_type": "heal_self", "ratio": 0.4}, {}, {})
        assert MOON_COCOON_ID not in h2.modifiers
        eng._tick_modifiers(h2, "owner_turn_start")
        assert h2.alive

    def test_sequential_deaths_only_first_saved(self):
        """先后死只救第一个：首次致死用掉次数后，之后任何人受致命击 → 直接真死."""
        eng = _engine_pair()
        h1 = _grant(eng, "h")
        h2 = _grant(eng, "h2")
        _hit(eng)  # 第 1 击：h1 进茧，次数消耗
        assert h1.alive and MOON_COCOON_ID in h1.modifiers
        assert eng.state.moon_cocoon_used is True
        _hit(eng)  # 第 2 击：茧中 h1 补刀 → 真死
        assert not h1.alive
        _hit(eng)  # 第 3 击：h2 有授予件但全队次数已耗 → 真死，不进茧
        assert not h2.alive
        assert MOON_COCOON_ID not in h2.modifiers

    def test_cocoon_before_revive_priority(self):
        """优先级（记忆确认 2026-08-22）：先消耗月茧，再消耗复活——
        带月茧授予件+复活件：第一击进茧（复活件不动）；茧中第二击落复活层回拉；
        且复活后月茧态已结束（否则下次回合开始会被到期误杀）."""
        eng = _engine()
        st = _grant(eng)
        eng._apply_modifier(st, Modifier(
            modifier_id="REV", name="复活", modifier_type="buff", duration=0,
            revive_percent=0.5, source_id="h"))
        _hit(eng)  # 第一击：先月茧——进茧，复活件原封不动
        assert st.alive and math.isclose(st.current_hp, 1.0)
        assert MOON_COCOON_ID in st.modifiers
        assert "REV" in st.modifiers, "先消耗月茧：复活件未被触碰"
        assert eng.state.moon_cocoon_used is True
        _hit(eng)  # 茧中第二击：次数已耗 → 落复活层 → 回拉 50%，月茧态随之结束
        assert st.alive and math.isclose(st.current_hp, 1500.0)
        assert "REV" not in st.modifiers, "复活件已消费"
        assert MOON_COCOON_ID not in st.modifiers, "复活接住时月茧态结束"
        eng._tick_modifiers(st, anchor="owner_turn_start")  # 到期不再误杀
        assert st.alive and math.isclose(st.current_hp, 1500.0)

    def test_cocoon_expiry_in_state_full_death_funnel(self):
        """形态中茧到期必须走 _check_death 单漏斗（四轮实测撕裂现场逐项）：
        队友 unfreeze 回场 + 境界植入件清理 + state_config 摘除 + actor_exit/on_kill 发放."""
        enc = Encounter(encounter_id="t", name="t",
                        actors=[_ally(), _ally("h2", "实验员乙"), _enemy()],
                        termination=TerminationConfig(mode="fixed_av", max_action_value=250))
        eng = engine_of_parts(enc, actions_by_actor={"e": [_enemy_atk()]},
                              policy=ScriptedPolicy(rotation=["basic"]), mode=MODE_EXPECTED,
                              initial_sp=10, initial_energy_ratio=0.0)
        eng.setup()
        eng.register_state_config("h", StateConfig(
            state="test_form",
            exit_conditions=[{"trigger": "on_action_count", "value": 9}],
            exit_remove_modifiers=["IMPLANT"], banish_allies_on_enter=True))
        st = eng.state.actors["h"]
        mate = eng.state.actors["h2"]
        foe = eng.state.actors["e"]
        eng.enter_state(st, eng.state_configs_by_actor["h"][0])
        assert mate.banished, "前置：境界已 banish 队友"
        eng._apply_modifier(foe, Modifier(
            modifier_id="IMPLANT", name="境界植入", modifier_type="debuff", duration=0))
        # 形态中受致命击 → 进茧（形态保留；致死来源记入月茧件）
        _grant(eng)
        _hit(eng)
        assert st.alive and MOON_COCOON_ID in st.modifiers
        assert st.state_config is not None, "前置：茧中形态仍在"
        kills, exits = [], []
        eng.bus.subscribe("on_kill", lambda et, p, ctx: kills.append(dict(p)))
        eng.bus.subscribe("actor_exit", lambda et, p, ctx: exits.append(dict(p)))
        # 茧到期 → 真死（逐项断言单漏斗全效果）
        eng._tick_modifiers(st, "owner_turn_start")
        assert not st.alive and math.isclose(st.current_hp, 0.0)
        assert st.state_config is None, "形态必须随死亡摘除（exit_state 单漏斗）"
        assert "STATE_test_form" not in st.modifiers, "形态标记件已摘"
        assert mate.banished is False, "队友必须回场（_banished_by_state 不得孤儿化）"
        assert "h2" in dict(preview(eng.scheduler)), "队友 AV 必须解冻（可再行动）"
        assert "IMPLANT" not in foe.modifiers, "境界植入件必须随形态清理"
        assert any("实验员乙 回场" in l for l in eng.state.log), "缺回场日志"
        assert any("退出形态" in l for l in eng.state.log), "缺退出形态日志"
        assert any("月茧到期" in l for l in eng.state.log)
        assert any(p.get("reason") == "death" and p.get("actor") == "h" for p in exits), \
            "actor_exit 由 _check_death 统一发放"
        assert kills == [{"source": "e", "target": "h", "action_id": ""}], \
            "on_kill 按致死来源发放（payload 带 action_id 字段——0be9b8d 起，月茧到期非行动致死=空串）"


class TestSetHpToPercent:
    def test_set_hp_hook_effect(self):
        """B9 原语：set_hp_to_percent 0.5 → HP=上限一半；0 → 致死走四层."""
        eng = _engine()
        st = eng.state.actors["h"]
        eng._run_hook_effect(st, {"effect_type": "set_hp_to_percent", "percent": 0.5}, {}, {})
        assert math.isclose(st.current_hp, 1500.0)
        eng._run_hook_effect(st, {"effect_type": "set_hp_to_percent", "percent": 0.0}, {}, {})
        assert not st.alive
