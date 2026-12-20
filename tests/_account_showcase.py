"""账号展柜快照测试共用的离线假数据（mihomo 展柜接口响应形态）。"""
from __future__ import annotations


def canned() -> dict:
    return {
        "player": {"uid": "163476104", "nickname": "我要抽粉毛", "level": 70,
                   "is_display": True},
        "characters": [{
            "id": "1313", "name": "长夜月", "level": 80, "rank": 1, "rarity": 5,
            "path": {"id": "Memory", "name": "记忆"},
            "element": {"id": "Ice", "name": "冰"},
            "skills": [{"id": "141301", "name": "从此岁月朦胧", "level": 7,
                        "type": "Normal", "type_text": "普攻"}],
            "light_cone": {"id": "23049", "name": "致长夜的星光", "rarity": 5,
                           "rank": 1, "level": 80},
            "relics": [{
                "id": "61271", "name": "救世主的登程风帽", "type": 1, "set_id": "127",
                "rarity": 5, "level": 15,
                "main_affix": {"type": "HPDelta", "name": "生命值",
                               "value": 705.6, "display": "705", "percent": False},
                "sub_affix": [
                    {"type": "HPAddedRatio", "name": "生命值", "value": 0.047,
                     "display": "4.7%", "percent": True, "count": 2},
                    {"type": "SPDAddedRatio", "name": "速度", "value": 2.6,
                     "display": "2.6", "percent": False},
                ],
            }],
            "properties": [
                {"type": "CriticalChanceBase", "name": "暴击率", "value": 0.6007,
                 "display": "60.0%", "percent": True},
                {"type": "HPAddedRatio", "name": "生命值", "value": 8492.0,
                 "display": "8492", "percent": False},
            ],
            "attributes": [{"field": "hp", "name": "基础生命值", "value": 2483.7,
                            "display": "2483"}],
        }],
    }
