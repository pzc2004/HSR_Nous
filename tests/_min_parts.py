"""编译闸测试共用的最小合法 build / stage（闸测试与求值域纯度测试同源）。"""


def min_build(**over):
    """最小合法 build；over 深替换一层。"""
    build = {
        "team": [{
            "inline": True, "actor_id": "hero", "name": "测试员", "level": 80,
            "base_stats": {"atk": 1000, "spd": 100, "hp": 3000, "max_energy": 100},
            "actions": [{
                "action_id": "b", "name": "普攻", "action_type": "basic",
                "target_type": "single", "damage_type": "fire",
                "scaling": [{"atk": 1.0}], "toughness_dmg": 10,
            }],
        }],
        "policy": {"name": "p", "action_rules": [{"condition": "true", "action": "basic", "priority": 0}]},
    }
    build.update(over)
    return {"build": build}


def min_stage(**over):
    """最小合法 stage；over 深替换一层。"""
    stage = {
        "stage_id": "s",
        "enemies": [{"actor_id": "e1", "name": "假人", "hp": 1e6, "spd": 100, "max_toughness": 30}],
        "termination": {"mode": "fixed_av", "max_action_value": 150},
    }
    stage.update(over)
    return {"stage": stage}
