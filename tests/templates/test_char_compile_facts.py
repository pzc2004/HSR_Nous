"""角色模板编译产物事实表：动作集 / 资源声明 / 星魂技能等级。

只收「编译后直读产物」的断言——不起引擎、不施放；带行为的断言留在各族 e2e 文件。
"""
import pytest

from tests._kit import compile_build, hero, team

#: cid → (期望动作 id 集 或 None, {资源名: None（只断言存在）或 {"max": 3, "current": 2}})
FACTS = {
    "1102": ({"1110201", "1110202", "1110203"}, {
        "_auto_skill_used": None, "_bf_proc": None, "_seele_extra": None}),
    "1207": (None, {
        "_bowstrings": {"max": 2}, "_skill_turn": None, "_talent_cd": None,
        "_archerion_cd": None}),
    "1208": (None, {
        "_fx_restore": {"max": 2}, "_fx_cc_block": None, "_e2_used": None,
        "_e2_window": None, "_e2_pending": None, "_e6_pool": None}),
    "1210": (None, {"_s2_burn": None, "_s6_fk": None}),
    "1211": (None, {"_inv_heal_left": None, "_revive_left": None}),
    "1212": ({"1121201", "1121202", "1121203", "1121209"}, {
        "syzygy": {"max": 4}, "_hit_count": None}),
    "1213": (None, {"squama": {"max": 3}}),
    "1215": (None, {"_burden_a": None, "_burden_b": None, "_burden_on": None}),
    "1217": (None, {
        "divine_provision": None, "divine_trigger_count": None, "_e2_used": None}),
    "1218": (None, {"_zone_proc": {"max": 6}}),
    "1220": (None, {
        "flying_aureus": {"max": 12}, "_fua_turn_used": None, "_attack_tally": None,
        "_e2_count": None, "_e1_flag": None, "_e1_stacks": None}),
    "1223": (None, {
        "_prey_charge": {"max": 9}, "_prey_used": None, "_prey_active": None,
        "_e6_flag": None, "_nightfeather_cd": None}),
    "1224": (None, {
        "charge": {"max": 10}, "_hit_chance": None, "_extra_hits": None, "_e2_used": None}),
    "1301": ({"130101", "130102", "130103", "130108"}, {"_enhanced_armed": {"max": 1}}),
    "1306": ({"1130601", "1130602", "1130603"}, {"sp_overflow": {"max": 10}}),
    "1307": ({"1130701", "1130702", "1130703"}, {
        "_epiphany_saved": None, "_e6_guard": None, "_ch_talent_dot": None,
        "_ch_trace1": None, "_ch_trace2_enter": None, "_ch_trace2_def": None,
        "_ch_e6_team": None}),
    "1317": ({"131701", "131702", "131703", "131718"}, {
        "chroma_ink": {"max": 3}, "talent_stacks": {"max": 10}, "_sealform": {"max": 1}}),
    "1405": ({"140501", "140502", "140503"}, {}),
    "1410": ({"141001", "141002", "141003"}, {
        "_dot_idx": None, "_zone_trigs": None, "_zone_cap": {"current": 8.0, "max": 12}}),
    "1504": ({"150401", "150402", "150403", "150404"}, {
        "charge": {"max": 3, "current": 2}, "gluttony": {"max": 12}}),
    "1509": ({"150901", "150902", "150903", "150905", "150909"}, {
        "interest": {"max": "inf"}, "golden_rule": {"max": 3}, "_atk_count": {"max": 8}}),
}

#: cid → {星魂: {技能: 期望等级}}（只断言列出的键）
EIDOLON_LEVELS = {
    "1302": {3: {"skill": 12, "talent": 12}, 5: {"ultimate": 12, "basic": 7}},
    "1321": {6: {"ultimate": 12, "basic": 7, "skill": 12, "talent": 12}},
    "1407": {3: {"ultimate": 12, "basic": 7}, 5: {"skill": 12, "talent": 12}},
    "1409": {3: {"ultimate": 12, "basic": 7}, 5: {"skill": 12, "talent": 12}},
    "1413": {3: {"skill": 12, "basic": 7}, 5: {"ultimate": 12, "talent": 12}},
    "1415": {3: {"ultimate": 12, "talent": 12}, 5: {"skill": 12, "basic": 7}},
}


@pytest.mark.parametrize("cid", FACTS)
def test_compile_facts(cid):
    actions, decls = FACTS[cid]
    compiled = compile_build(team(hero(cid)))
    if actions is not None:
        assert {a.action_id for a in compiled.actions_by_actor[cid]} == actions, (
            f"{cid} 动作集：期望 {sorted(actions)}，实际 "
            f"{sorted(a.action_id for a in compiled.actions_by_actor[cid])}")
    if decls:
        got = compiled.resource_decls_by_actor[cid]
        for name, fields in decls.items():
            assert name in got, f"{cid} 资源声明缺 {name}"
            for k, v in (fields or {}).items():
                assert got[name][k] == v, f"{cid} 资源 {name}.{k}：期望 {v}，实际 {got[name][k]}"


@pytest.mark.parametrize("cid", EIDOLON_LEVELS)
def test_eidolon_skill_levels(cid):
    for eidolon, levels in EIDOLON_LEVELS[cid].items():
        compiled = compile_build(team(hero(cid, eidolon=eidolon)))
        lv = next(a for a in compiled.build_team if a.actor_id == cid).skill_levels
        for skill, level in levels.items():
            assert lv[skill] == level, f"{cid} E{eidolon} {skill} 等级：期望 {level}，实际 {lv[skill]}"
