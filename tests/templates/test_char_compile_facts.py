"""角色模板编译产物事实表：编译后直读产物的断言，全族一张表。

只收「编译后直读产物」的断言——不起引擎、不施放；带行为的断言留在各族 e2e 文件。

路径 = 根.键.键…（键可以是 dict 键、属性名或列表下标）。根：
- `actions` / `actions@<actor>`  动作表（键 = action_id）
- `decls` / `decls@<actor>`      资源声明表
- `levels`                       技能等级表
- `summon_defs`                  忆灵 / 召唤定义表
- `state` / `state_entry`        状态机配置与入场 action
- `modifiers` / `hooks`          修正器 id 集 / `owner:event` 集

期望值：相等即过；浮点按 1e-9 相对容差；布尔期望配非布尔值 = 存在性（存在且非 None）；
标量列表 / 元组 / 集合 / 字符串的末段键 = 成员判定；字典列表的非数字键 = 按 `modifier_id` 取元素；
根表配集合期望 = 键集相等。断言消息里原来带的口径说明，改成行尾注释。
"""
from __future__ import annotations

from collections.abc import Mapping

import pytest

from tests._kit import compile_build, hero, team

#: cid → {路径: 期望值}
FACTS = {
    "1003": {
        "decls.charge.max": 3,  # Charge 上限 3 = param(100304,2) 全档恒 3
        "actions.100304.action_type": "follow_up",  # 天赋追击归 follow_up（无 talent 键）
        "actions.100304.energy_gain": 10,
        "actions.100303.energy_cost": 120,
        "actions.100303.energy_gain": 5,
        "actions.100302.skill_point_cost": 1,
    },
    "1004": {
        "decls._welt_slow_p": True,  # 概率宿主/延后计数/E1 递归闩齐备
        "decls._wl_n": True,  # 概率宿主/延后计数/E1 递归闩齐备
        "decls._e1_proc": True,  # 概率宿主/延后计数/E1 递归闩齐备
        "actions": {"1100401", "1100402", "1100403"},  # 天赋 1100404 无行动块（hook 真伤）
        "actions.1100403.energy_cost": 120,
        "actions.1100403.apply_modifiers.WELT_IMPRISON": True,
        "actions.1100403.apply_modifiers.WELT_WEIGHTLESS": True,
    },
    "1005": {
        "decls._fua_charges.max": 2,  # FUA 充能上限 2（1100504 #5）
        "decls._e4": True,
        "decls._e6_shock": True,
        "actions.1100504.action_type": "follow_up",
        "actions.1100504.energy_gain": 10,
        "actions.1100503.energy_cost": 120,
    },
    "1006": {
        "actions": {"1100601", "1100602", "1100603"},  # 原版 100601/100602/100603 已摘除（双轨并列复核修正）
        "actions.1100603.target_type": "aoe",  # 官方 all enemies——draft 误 single 修正
        "actions.1100603.energy_cost": 110,
        "actions.1100602.apply_modifiers": [],  # 抗性双降死件摘除落未实现
        "actions.1100603.apply_modifiers.SW_DEF_DOWN": True,
    },
    "1008": {
        "actions.100802.skill_point_cost": 0,  # 战技不耗点不产点（tbgd 权威——starguide'产点'表述不采纳）
        "actions.100802.skill_point_gain": 0,  # 战技不耗点不产点（tbgd 权威——starguide'产点'表述不采纳）
        "actions.100803.energy_cost": 110,
        "decls._repel_active": True,
    },
    "1009": {
        "decls._charge.max": 5,
        "decls._asta_turns": True,
        "actions.100903.energy_cost": 120,
        "actions.100903.target_type": "self",
        "actions.100902.skill_point_cost": 1,
        "actions.100902.energy_gain": 6,
    },
    "1013": {
        "actions": {"101301", "101302", "101303"},
        "actions.101303.target_type": "aoe",
        "actions.101303.energy_cost": 110,
        "actions.101302.target_type": "aoe",
        "actions.101302.skill_point_cost": 1,
    },
    "1015": {
        "decls.charge.max": 4,
        "decls._circuit.max": 1,
        "decls._skill_casts.max": 5,
        "decls._e1_casts.max": 5,
        "actions.101502.skill_point_cost": 2,
        "actions.101503.energy_cost": 220,
        "actions.101503.target_type": "single",
        "actions.101509.available_if": "res__circuit >= 1",  # 结束技仅回路连接可用
    },
    "1101": {
        "actions.110102.target_type": "ally_single",
        "actions.110103.target_type": "self",
        "actions.110103.energy_cost": 120,
        "decls._e1_cd": True,
    },
    "1102": {
        "actions": {"1110201", "1110202", "1110203"},
        "decls._auto_skill_used": True,
        "decls._bf_proc": True,
        "decls._seele_extra": True,
    },
    "1104": {
        "decls._talent_used": True,
        "actions.110403.energy_cost": 100,
    },
    "1106": {
        # def_shred→def_pct 负值修正（lv10=−0.4，编译期 param 求值）
        "actions.110603.apply_modifiers.PELA_EXPOSED.stat_effects.def_pct": -0.4,
    },
    "1107": {
        "actions.110704.action_type": "follow_up",
        "decls._enh_counter_left.max": 5,
    },
    "1108": {
        "actions.110802.scaling.9.atk": 0.56,
        "actions.110803.energy_cost": 120,
    },
    "1109": {
        "decls._enhanced_skill": True,
        "decls._talent_lock": True,
        "actions.110902.available_if": "res__enhanced_skill < 1",
        "actions.110909.available_if": "res__enhanced_skill >= 1",
    },
    "1110": {
        "actions.111002.target_type": "ally_single",  # 治疗技目标池修正实证
        "actions.111001.scaling.5": {"hp": 0.5},  # 普攻 lv6=0.5×Max HP
    },
    "1112": {
        "decls._tech_armed": True,
        "decls._wf_active": True,
        "decls._wf_hits": True,
        "decls._wf_cap": True,
        "summon_defs.1112_numby.inheritance": "none",  # 账账独立面板 + spd 80（Talent #1 恒值）
        "summon_defs.1112_numby.actor.stats.spd": 80.0,  # 账账独立面板 + spd 80（Talent #1 恒值）
        "summon_defs.1112_numby.control": "auto",  # 账账全自动（12_summon §12.6）
        "actions.111202.skill_point_cost": 1,
        "actions.111202.toughness_dmg": 20,
        "actions@1112_numby.111204.toughness_dmg": 20,  # 账账基础削韧 20（fandom 回填）
        "actions@1112_numby.111204.action_type": "follow_up",  # 天赋类攻击归 follow_up（无 talent 键）
    },
    "1201": {
        "decls._tiles_hand.max": 4,
        "decls._is_angang.max": 1,
        "decls._tile_war_used": True,  # 牌战每场闩（落地件）
        "actions.120102.available_if": "res__is_angang < 1",
        "actions.120108.available_if": "res__is_angang >= 1",
    },
    "1202": {
        "actions.120202.target_type": "ally_single",
        "actions.120203.target_type": "ally_single",
        "decls._e2_kills": True,
    },
    "1205": {
        "decls._talent_charge.max": 5,
        "decls._hp_tally.max": "inf",
        "actions.1120508.scaling.5": {"hp": 1.3},  # 主倍率 lv6=1.3×Max（params 第 2 列——耗血列幻视修正实证）
    },
    "1206": {
        "decls._stance_extra.max": 2,
        "decls._riposte.max": 10,
        "actions.120603.energy_cost": 120,
        "actions.120603.apply_modifiers.SUSHANG_ULT_ATK.stat_effects.atk_pct": 0.3,  # 终结技 ATK+30% lv10（编译期 param 求值）
    },
    "1207": {
        "decls._bowstrings.max": 2,
        "decls._skill_turn": True,
        "decls._talent_cd": True,
        "decls._archerion_cd": True,
    },
    "1208": {
        "decls._fx_restore.max": 2,
        "decls._fx_cc_block": True,
        "decls._e2_used": True,
        "decls._e2_window": True,
        "decls._e2_pending": True,
        "decls._e6_pool": True,
    },
    "1209": {
        "decls._e1_lock": True,
        "decls._tech_lock": True,
    },
    "1210": {
        "decls._s2_burn": True,
        "decls._s6_fk": True,
    },
    "1211": {
        "decls._inv_heal_left": True,
        "decls._revive_left": True,
    },
    "1212": {
        "actions": {"1121201", "1121202", "1121203", "1121209"},
        "decls.syzygy.max": 4,
        "decls._hit_count": True,
    },
    "1213": {
        "decls.squama.max": 3,
    },
    "1214": {
        "decls._karma.max": 8,
        "decls._karma_cap": False,  # 上限字面化+记账池删除（装填钩序病/只进不出双案）
        "decls._karma_overflow": False,  # 上限字面化+记账池删除（装填钩序病/只进不出双案）
    },
    "1215": {
        "decls._burden_a": True,
        "decls._burden_b": True,
        "decls._burden_on": True,
    },
    "1217": {
        "decls.divine_provision": True,
        "decls.divine_trigger_count": True,
        "decls._e2_used": True,
    },
    "1218": {
        "decls._zone_proc.max": 6,
    },
    "1220": {
        "decls.flying_aureus.max": 12,
        "decls._fua_turn_used": True,
        "decls._attack_tally": True,
        "decls._e2_count": True,
        "decls._e1_flag": True,
        "decls._e1_stacks": True,
    },
    "1222": {
        "decls._fy_count": True,
        "decls._echo_cd": True,
        "decls._fy_count.max": 5,
        "decls._fy_on_field": False,  # 在场闩已绝育——actor_alive 谓词落地（2026-09-17）
    },
    "1223": {
        "decls._prey_charge.max": 9,
        "decls._prey_used": True,
        "decls._prey_active": True,
        "decls._e6_flag": True,
        "decls._nightfeather_cd": True,
    },
    "1224": {
        "decls.charge.max": 10,
        "decls._hit_chance": True,
        "decls._extra_hits": True,
        "decls._e2_used": True,
    },
    "1301": {
        "actions": {"130101", "130102", "130103", "130108"},
        "decls._enhanced_armed.max": 1,
        "actions.130102.target_type": "ally_single",
    },
    "1302": {
        "actions": {"130201", "130202", "130203", "130214"},
        "decls.apotheosis": True,
        "levels": {"basic": 6, "skill": 10, "ultimate": 10, "talent": 10, "elation_skill": 10, "memosprite_skill": 6, "memosprite_talent": 6},
    },
    "1304": {
        "actions": {"130401", "130402", "130403", "130404"},
        "actions.130404.action_type": "follow_up",
        "actions.130404.target_type": "bounce",
        "actions.130404.instances": 7,
        "actions.130404.energy_gain": 7,
        "actions.130404.toughness_dmg": 3,
        "decls.blind_bet.max": 10,
        "decls.bingo_stack.max": 3,
        "decls.cc_immune_cd.max": 2,
    },
    "1306": {
        "actions": {"1130601", "1130602", "1130603"},
        "decls.sp_overflow.max": 10,
    },
    "1307": {
        "actions": {"1130701", "1130702", "1130703"},
        "decls._epiphany_saved": True,
        "decls._e6_guard": True,
        "decls._ch_talent_dot": True,
        "decls._ch_trace1": True,
        "decls._ch_trace2_enter": True,
        "decls._ch_trace2_def": True,
        "decls._ch_e6_team": True,
    },
    "1308": {
        "actions": {"130801", "130802", "130803"},  # 130814-130817 散装零成本 action 已摘除（免费终结技后门）
        "actions.130803.instances": 4,
        "actions.130803.segment_confirm": True,
        "actions.130803.instance_variants.3": True,
        "actions.130803.ult_cost_resource": "slashed_dream",
        "actions.130803.ult_cost_amount": 9,
    },
    "1309": {
        "actions": {"130901", "130902", "130903", "130906"},
        "actions.130903.energy_cost": 160,
        "actions.130901.skill_point_gain": 1,
        "levels": {"basic": 6, "skill": 10, "ultimate": 10, "talent": 10, "elation_skill": 10, "memosprite_skill": 6, "memosprite_talent": 6},
    },
    "1312": {
        "actions": {"131201", "131202", "131203"},
        "actions.131203.target_type": "single",
        "decls": {"_e6_sp_armed", "_ult_bonus", "_ult_hit_dmg_bonus"},
        "decls._ult_hits": False,  # 同事件 set→读快照死链资源已整只摘除（修正①）
    },
    "1314": {
        "actions": {"131401", "131402", "131403", "131404"},
        "actions.131402.target_type": "ally_single",  # 战技=我方单体（复核⑱）
        "actions.131402.skill_point_cost": 1,
        "actions.131402.energy_gain": 30,
        "actions.131403.energy_cost": 140,
        "actions.131403.scaling.9": {"atk": 2.4},  # 终结技 scaling=第 3 列 lv10（复核①）
        "actions.131404.action_type": "follow_up",
        "actions.131404.level_key": "talent",  # 天赋追击走天赋轨道（复核⑲）
        "actions.131404.scaling.9": {"atk": 1.2},  # 天赋 scaling=第 5 列 lv10（复核①）
        "decls._charge": True,
        "decls._mortgage": True,
        "decls._ult_stacks": True,
        "decls._debtor_on_field": True,
        "decls._debtor_turns": True,
        "decls._in_fua": True,
        "decls._mortgage.max": 50,
    },
    "1315": {
        "actions": {"131501", "131502", "131503", "131508"},
        "actions.131501.available_if": "has_modifier($self, 'STANDOFF') < 1",
        "actions.131502.available_if": "has_modifier($self, 'STANDOFF') < 1",
        "actions.131508.available_if": "has_modifier($self, 'STANDOFF') >= 1",
        "decls._e2_cd.max": 1,
        "actions.131501.toughness_dmg": 10.0,
        "actions.131508.toughness_dmg": 20.0,
        "actions.131503.toughness_dmg": 30.0,
    },
    "1317": {
        "actions": {"131701", "131702", "131703", "131718"},
        "decls.chroma_ink.max": 3,
        "decls.talent_stacks.max": 10,
        "decls._sealform.max": 1,
    },
    "1321": {
        "actions": {"132101", "132102", "132103", "132104"},
        "actions.132104.action_type": "follow_up",
        "actions.132104.instances": 5,  # 天赋 FUA 5 段（官方 params #2 全档恒 5）
        "actions.132103.split": "even",  # 终结技均分（修正⑦）
        "decls._fua_turns.max": 1,
        "decls._fua_sp_count.max": 2,
    },
    "1402": {
        "actions": {"140201", "140202", "140203", "140208", "140209"},
        "summon_defs.1402_garmentmaker.inheritance.atk": True,  # 部分继承列表（1413/1415 先例）
        "summon_defs.1402_garmentmaker.inheritance.crit_rate": True,  # 部分继承列表（1413/1415 先例）
        "summon_defs.1402_garmentmaker.actor.stats.spd": 35.7,  # 衣匠初速 = 阿格莱雅 ×35%（烘焙）
        "decls._spd_stacks.max": 7,
        "decls._e2_stacks.max": 3,
    },
    "1404": {
        "decls.charge": True,
        "decls._vendetta": True,
        "decls._gsb_busy": True,
        "decls._e6_gsb": True,
        "decls._e2_heal_accum": True,
        "decls.mud_soil": True,
        "decls.mud_soil.max": 3,  # 1404101 水与泥土：单场 3 次
        "decls.mud_soil.current": 3.0,  # 1404101 水与泥土：单场 3 次
        "actions.140402.skill_point_cost": 0,  # 万死无悔不耗点（tbgd BPNeed 权威 + 米游社双源，常识冲突待实测不改）
        "actions.140402.toughness_dmg": 20,
        "actions.140402.toughness_dmg_blast": 10,
        "actions.140409.toughness_dmg": 20,
        "actions.140409.toughness_dmg_blast": 10,
        "actions.140411.toughness_dmg": 30,
        "actions.140411.toughness_dmg_blast": 20,
        "actions.140403.energy_cost": 160,
        "actions.140403.toughness_dmg": 20,
        "actions.140403.toughness_dmg_blast": 20,  # 削韧全（tbgd stance÷3 显示口径）
    },
    "1405": {
        "actions": {"140501", "140502", "140503"},
    },
    "1406": {
        "actions": {"140601", "140602", "140603"},
        "decls.tally": True,
        "decls._fua_used": True,
        "decls._e1_tally": True,
        "decls._e6_flag": True,
        "actions.140603.instances": 2,
        "actions.140603.target_type": "single",
        "actions.140603.instance_variants.1.target_type": "blast",  # 修正⑩：seg1 单体 #1 / seg2 blast #4——官方 #4 覆盖主+邻
        "actions.140602.apply_modifiers.0.modifier_id": "SKILL_ATK_UP",  # 修正①：战技自身 ATK+30% 落 apply_modifiers（伤害段前挂载）
    },
    "1407": {
        "summon_defs.1407_netherwing.owner_id": "1407",  # Max HP=新蕊上限×100% 常量基数——hp 分量不继承
        "summon_defs.1407_netherwing.inheritance": "none",  # Max HP=新蕊上限×100% 常量基数——hp 分量不继承
        "summon_defs.1407_netherwing.actor.stats.hp": 34000.0,
        "summon_defs.1407_netherwing.actor.stats.spd": 165.0,  # 140703 #1：初始速度 165
        "summon_defs.1407_netherwing.actor.stats.crit_rate": 0.237,  # 其余面板照忆师烘焙（12.4 继承口径）
        "decls@1407_netherwing._breath_n": True,
        "decls@1407_netherwing._nw_turns": True,
        "decls.newbud": True,
        "decls._nw_on_field": False,  # 在场闩已绝育——actor_alive 谓词落地（2026-09-17）
        "actions.140701": True,
        "actions.140702": True,
        "actions.140703": True,
        "actions.140709": True,
        "actions.140702.available_if": "actor_alive('1407_netherwing') < 1",  # 换技能互斥半：死龙不在场才可用（available_if——03_actor §3.8.1）
        "actions.140702.available_if_expr": True,  # 编译期预编译产物随 Action 携带
        "actions.140709.available_if": "actor_alive('1407_netherwing') >= 1",  # 换技能互斥半：仅死龙在场可用（与 140702 互补——同槽替换）
        "actions.140701.available_if": "",
        "actions.140703.available_if": "",
        "actions.140703.ult_cost_resource": "newbud",
        "actions.140703.ult_cost_amount": 34000.0,
        "actions.140703.apply_modifiers.0.modifier_id": "LOST_NETHERLAND",
        "actions.140703.apply_modifiers.0.effect_scope": "team",  # 境界挂遐蝶辐射全队（含后入场死龙）
    },
    "1409": {
        "summon_defs.1409_ika.owner_id": "1409",
        "summon_defs.1409_ika.inheritance": "full",
        "summon_defs.1409_ika.max_hp_ratio": 0.5,  # 140904：初始上限 = 风堇 ×50%
        "summon_defs.1409_ika.actor.summon_flags": {"av": False},  # 1140903：不上行动条
        # tally 已迁出忆灵侧（曾=忆灵 custom_resources v1.2 首实例——布场重置清账偏离）
        "summon_defs.1409_ika.resource_decls.hyacine_cumulative_heal": False,
        "decls.hyacine_cumulative_heal": True,
        "decls._ika_first_summon": True,
        "actions.140901": True,
        "actions.140902": True,
        "actions.140903": True,
        "actions.140903.energy_cost": 140,
        "actions.140903.apply_modifiers.0.modifier_id": "AFTER_RAIN",
    },
    "1410": {
        "actions": {"141001", "141002", "141003"},
        "decls._dot_idx": True,
        "decls._zone_trigs": True,
        "decls._zone_cap.current": 8.0,
        "decls._zone_cap.max": 12,
    },
    "1415": {
        # 1141503：SPD 0 不上条 + 界外（双方皆不可选）
        "summon_defs.1415_dem.actor.summon_flags": {"av": False, "enemy_targetable": False, "ally_targetable": False},
        "summon_defs.1415_dem.inheritance.spd": False,
        "summon_defs.1415_dem.actor.stats.spd": 0.0,  # 1141503：速度保持为 0
        # 忆灵白值=忆师白值（R-CY1 收口 2026-09-23——白值×(1+HP_P%) 活同步，非 max_hp_ratio 定格；141503 #1「初始生命上限=昔涟×100%」由本白值承载）
        "summon_defs.1415_dem.actor.stats.hp": 1397.088,
        "summon_defs.1415_dem.max_hp_ratio": 0.0,  # max_hp_ratio 已退役（定格口径作废——R-CY1 收口）
        "decls.recollection.max": 27.0,
        "decls.recollection.ult_threshold": 24.0,
        "decls@1415_dem.story.max": 3.0,
        "state.state": "ripples",
        "state_entry": "141503",
        "state.replaces_actions": {"basic": "141508", "ultimate": "141514"},
        "state.locked_actions": ["skill"],
        "state.entry_end_turn": False,
        "state.stat_effects.crit_rate": 0.5,
        "actions.141503.ult_cost_amount": 24.0,  # 首开门槛 24（141504 #4）
        "actions.141503.ult_consume_amount": 12.0,  # 实扣 12（fandom/params 双源）
        "actions.141514.ult_cost_amount": 12.0,  # 涟漪态再开门槛 12（141504 #5）
        "actions.141501.resource_gain": {"recollection": 1.0},
        "actions.141502.resource_gain": {"recollection": 3.0},
        "actions.141508.resource_gain": {"recollection": 3.0},
        "actions.141508.skill_point_gain": 0,  # 强化普攻不能恢复战技点（官方文本）
        "actions@1415_dem.1141501": True,
        "actions@1415_dem.1141502": True,
    },
    "1501": {
        "actions": {"150101", "150102", "150103", "150108", "150109", "150110", "150120"},
        "actions.150120.action_type": "elation_skill",  # 欢愉技 action_type 正身（迁移记⓵）
        "actions.150120.level_key": "elation_skill",  # 修正⑨：欢愉技独立取档键
        "decls": {"_engagement", "_live", "banger_turns", "thrill"},  # 笑点=队伍账/好活当赏=引擎原生条目列表——punchline 声明退役（迁移记⓶）
        "decls.thrill.max": 10,
        "decls._live.max": 1,
        "decls._engagement.max": 20,  # 互动陷阱本次技能内上限 param(150102,1)
        "decls.banger_turns.current": 2,  # spec 固定 2 回合缺省档（8009 先例）
    },
    "1502": {
        "actions": {"150201", "150202", "150203", "150220"},
        "actions.150220.action_type": "elation_skill",  # 欢愉技 action_type 正身（迁移记⓵）
        "actions.150220.scaling.9": {"elation": 1.0},  # scaling elation 行键纯倍率（ATK 占位退役）
        # 笑点=队伍账/好活当赏=引擎原生条目列表——punchline/aha_turn 声明退役（迁移记⓵⓶）；_e1_pool_up=E1① 结算档倍加闩（2026-10-11 aha_instant amount 槽落地）
        "decls": {"_e1_pool_up", "banger_turns"},
        "decls.banger_turns.current": 3.0,  # 行迹 1502103：好活当赏 2+1=3 回合档
        "decls._e1_pool_up.current": 0.0,  # E1① 闩缺省 0（E0=档 20 行为不变）
    },
    "1504": {
        "actions": {"150401", "150402", "150403", "150404"},
        "decls.charge.max": 3,
        "decls.charge.current": 2,
        "decls.gluttony.max": 12,
    },
    "1505": {
        "actions": {"150501", "150502", "150503", "150520"},  # 欢愉技 150520 正身落 actions（迁移记⓵——修正⑨翻案）
        "actions.150520.action_type": "elation_skill",  # 欢愉技 action_type 正身（迁移记⓵）
        "actions.150520.scaling.9.elation": 1.1,  # 欢愉技 lv10 #2=1.1 纯倍率（elation 行键路由）
        "actions.150503.energy_cost": 240,  # 终结技耗能 240（修正②——上限 480 另物）
        "actions.150502.scaling.9.atk": 3.0,  # 战技 lv10 主目标 #2=3.0（修正①错列）
        "actions.150502.scaling_blast.9.atk": 1.5,
        "actions.150502.resource_gain.punchline": 10.0,  # 战技 #4=笑点 10（修正③）
        "decls": {"_e6_n", "_fox_meter", "banger_turns"},  # 自制 banger/punchline decl 摘除——条目列表/队伍账引擎原生（迁移记⓶⓷）
    },
    "1506": {
        "actions": {"150601", "150602", "150603", "150608", "150610", "150612", "150618", "150620", "150621"},
        "actions.150621.action_type": "elation_skill",  # 欢愉技 action_type 正身（迁移记⓵）
        "actions.150608.scaling": [],  # 强化普攻本体欢愉伤 hook 承载——action 层 elation 行键=笑点池错槽不用（迁移记⓷）
        "decls.punchline": False,  # 笑点=队伍账引擎原生——声明退役（迁移记⓶）
        "decls.hidden_mmr.max": 300,
        "decls._lootbox_p.current": 1.0,
        "decls._e4_pl_mult.current": 0.0,  # E4 计入倍加闩缺省 0（E0 不计）
        "decls.banger_turns.current": 2.0,  # 好活当赏缺省 2 回合档
        "actions.150603.ult_cost_resource": "hidden_mmr",
        "actions.150603.ult_cost_amount": 60,
        "actions.150621.level_key": "elation_skill",
    },
    "1507": {
        "decls.charge": True,
        "decls._zone_on": True,
        "decls._fury_on": True,
        "decls._e6_icd": True,
        "actions.150701.available_if": "res__fury_on < 1",
        "actions.150708.available_if": "res__fury_on >= 1",
        "actions.150714.available_if": "res__fury_on >= 1",  # 150714 仅 Fury 内可用
        "actions.150702.skill_point_cost": 0,  # 战技不耗点（tbgd+官方双证）
    },
    "1508": {
        "actions": {"150801", "150802", "150803", "150809"},
        "decls.gem_energy.max": 99,
        "actions.150802.available_if": "res_gem_energy < 15",  # 复核②：单下划线平铺键（双下划线=未声明死件）
        "actions.150809.available_if": "res_gem_energy >= 15",
        "actions.150803.target_type": "single",  # 复核③：主目标段 single，其余段走 hook
    },
    "1509": {
        "actions": {"150901", "150902", "150903", "150905", "150909"},
        "decls.interest.max": "inf",
        "decls.golden_rule.max": 3,
        "decls._atk_count.max": 8,
    },
    "8004": {
        "actions": {"800401", "800402", "800403", "800408"},
        "actions.800403.energy_cost": 120,
        "decls.magma_will.max": 8,
        "decls._eb_free.max": 1,
        "levels": {"basic": 6, "skill": 10, "ultimate": 10, "talent": 10, "elation_skill": 10, "memosprite_skill": 6, "memosprite_talent": 6},
    },
}


def _root(compiled, cid: str, name: str):
    if name == "actions":
        return {a.action_id: a for a in compiled.actions_by_actor[cid]}
    if name == "decls":
        return compiled.resource_decls_by_actor[cid]
    if name == "levels":
        return next(a for a in compiled.build_team if a.actor_id == cid).skill_levels
    if name == "summon_defs":
        return compiled.summon_defs
    if name in ("state", "state_entry"):
        return compiled.state_configs_by_actor[cid][0 if name == "state" else 1]
    if name == "modifiers":
        return {m.modifier_id for m in compiled.modifiers_by_actor[cid]}
    if name == "hooks":
        return {f"{h.owner_id}:{h.event}" for h in compiled.hooks}
    raise KeyError(name)


def _same(got, expected) -> bool:
    if isinstance(expected, bool) and not isinstance(got, bool):
        return (got is not None) is expected          # 存在性
    if isinstance(expected, float):
        return got == pytest.approx(expected, rel=1e-9)
    return got == expected


def _check(value, keys: list[str], expected) -> bool:
    """沿 keys 逐段取值并比对；`actual` 供断言消息用。"""
    for i, key in enumerate(keys):
        last = i == len(keys) - 1
        if isinstance(value, Mapping):
            if key not in value:
                return expected is False and last      # 声明缺席
            value = value[key]
        elif isinstance(value, (list, tuple)):
            if key.isdigit():
                if int(key) >= len(value):
                    return False
                value = value[int(key)]
            elif all(isinstance(e, dict) for e in value):
                hit = [e for e in value if e.get("modifier_id") == key]
                if last and isinstance(expected, bool):
                    return bool(hit) is expected
                if not hit:
                    return False
                value = hit[0]
            else:                                     # 标量列表 / 元组：成员判定
                return (key in value) is expected
        elif isinstance(value, (set, frozenset, str)):
            return (key in value) is expected          # 成员判定
        else:
            if not hasattr(value, key):
                return False
            value = getattr(value, key)
    if not keys and isinstance(expected, (set, frozenset)) and isinstance(value, Mapping):
        return set(value) == expected                  # 根表键集
    return _same(value, expected)


def _peek(value, keys: list[str]):
    """断言消息里的实际值：尽力走到末段，走不到给 `<缺失>`。"""
    for key in keys:
        if isinstance(value, Mapping) and key in value:
            value = value[key]
        elif isinstance(value, (list, tuple)) and key.isdigit() and int(key) < len(value):
            value = value[int(key)]
        elif isinstance(value, (list, tuple)):
            if not all(isinstance(e, dict) for e in value):
                return key in value
            hit = [e for e in value if e.get("modifier_id") == key]
            if not hit:
                return "<缺失>"
            value = hit[0]
        elif isinstance(value, (set, frozenset, str)):
            return key in value
        elif not isinstance(value, (Mapping, list, tuple, set, frozenset, str)) and hasattr(value, key):
            value = getattr(value, key)
        else:
            return "<缺失>"
    return value


@pytest.mark.parametrize("cid", FACTS)
def test_compile_facts(cid):
    compiled = compile_build(team(hero(cid)))
    for path, expected in FACTS[cid].items():
        root, _, rest = path.partition(".")
        keys = rest.split(".") if rest else []
        if "@" in root:
            root, actor = root.split("@", 1)
            value = _root(compiled, actor, root)
        else:
            value = _root(compiled, cid, root)
        assert _check(value, keys, expected), (
            f"{cid} {path}：期望 {expected!r}，实际 {_peek(value, keys)!r}")


#: cid → {星魂: {技能: 期望等级}}（只断言列出的键）
EIDOLON_LEVELS = {
    "1302": {3: {"skill": 12, "talent": 12}, 5: {"ultimate": 12, "basic": 7}},
    "1321": {6: {"ultimate": 12, "basic": 7, "skill": 12, "talent": 12}},
    "1407": {3: {"ultimate": 12, "basic": 7}, 5: {"skill": 12, "talent": 12}},
    "1409": {3: {"ultimate": 12, "basic": 7}, 5: {"skill": 12, "talent": 12}},
    "1413": {3: {"skill": 12, "basic": 7}, 5: {"ultimate": 12, "talent": 12}},
    "1415": {3: {"ultimate": 12, "talent": 12}, 5: {"skill": 12, "basic": 7}},
}


@pytest.mark.parametrize("cid", EIDOLON_LEVELS)
def test_eidolon_skill_levels(cid):
    for eidolon, levels in EIDOLON_LEVELS[cid].items():
        compiled = compile_build(team(hero(cid, eidolon=eidolon)))
        lv = next(a for a in compiled.build_team if a.actor_id == cid).skill_levels
        for skill, level in levels.items():
            assert lv[skill] == level, f"{cid} E{eidolon} {skill} 等级：期望 {level}，实际 {lv[skill]}"
