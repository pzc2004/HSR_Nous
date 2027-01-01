#!/usr/bin/env python3
"""enemies 域官方语义源：米游社官方 wiki「敌对物种」频道（channel_id=23）敌人机制提取.

定位与 semantic.py（fandom EN）互补——**官方机制描述权威**（HoYoverse 自营 wiki，
社区编辑错误少），但精确倍率偶尔藏（「提高一定比例」），数值由 fandom EN 补。
多源对账：米游社官方机制结构 + fandom 精确倍率 + BWIKI 机制 TAG。

数据来源: act-api-takumi-static.mihoyo.com/common/blackboard/sr_wiki/v1
- 频道树 home/content/list?channel_id=23 → 敌对物种条目（content_id + 中文名）
- 单敌详情 content/info?content_id=<id> → contents[0].text（HTML）
  技能块 <li data-target="skill.attr">：名 obc-tmpl__icon-text / 描述 obc-tmpl__pre-text

合规：官方公开 wiki 页面，非解包。网络走环境代理（http_proxy/https_proxy）。

用法:
    python -m hsr_nous.pipeline.enemies.miyoushe_semantic --limit 5
    python -m hsr_nous.pipeline.enemies.miyoushe_semantic
输出: data/miyoushe_enemy_data.json
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

_BASE = "https://act-api-takumi-static.mihoyo.com/common/blackboard/sr_wiki/v1"
_CHANNEL = 23  # 敌对物种
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler())


def _api(url: str, timeout: float = 30.0, retries: int = 3) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": _UA})
    for attempt in range(retries):
        try:
            with _opener().open(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            if attempt == retries - 1:
                return None
            time.sleep(1.5 * (attempt + 1))
    return None


def list_enemies() -> list[dict]:
    """敌对物种频道全部条目（content_id + 中文名）."""
    d = _api(f"{_BASE}/home/content/list?app_sn=sr_wiki&channel_id={_CHANNEL}")
    items: list[dict] = []

    def collect(node):
        if isinstance(node, dict):
            cid = node.get("content_id") or node.get("id")
            title = node.get("title") or node.get("name")
            if cid and title and str(cid) != str(_CHANNEL):
                items.append({"content_id": cid, "name": title})
            for k in ("list", "children", "contents"):
                for c in node.get(k) or []:
                    collect(c)
        elif isinstance(node, list):
            for c in node:
                collect(c)

    collect((d or {}).get("data", {}))
    return items


def _strip(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def parse_skills(text_html: str) -> list[dict]:
    """解析 skill.attr 块：技能名 + 官方描述."""
    skills: list[dict] = []
    for block in re.finditer(
            r'<li[^>]*data-target="skill\.attr"[^>]*>(.*?)</li>',
            text_html, re.S):
        body = block.group(1)
        name_m = re.search(r'obc-tmpl__icon-text[^>]*>(.*?)</span>', body, re.S)
        desc_m = re.search(r'obc-tmpl__pre-text[^>]*>(.*?)</pre>', body, re.S)
        name = _strip(name_m.group(1)) if name_m else ""
        desc = _strip(desc_m.group(1)) if desc_m else ""
        if name or desc:
            skills.append({"name": name, "desc": desc})
    return skills


def parse_enemy(content_id: int) -> dict | None:
    d = _api(f"{_BASE}/content/info?app_sn=sr_wiki&content_id={content_id}")
    content = ((d or {}).get("data") or {}).get("content") or {}
    contents = content.get("contents") or []
    text_html = contents[0].get("text", "") if contents else ""
    if not text_html:
        return None
    plain = _strip(text_html)
    weaknesses = []
    wm = re.search(r"弱点[】\]]?\s*([火冰雷风物理量子虚数、\s]+)", plain)
    if wm:
        weaknesses = [w for w in re.split(r"[、\s]+", wm.group(1)) if w]
    return {
        "content_id": content_id,
        "title": content.get("title"),
        "skills": parse_skills(text_html),
        "weaknesses": weaknesses,
        "_url": content.get("url"),
    }


def _default_data_dir() -> Path:
    from hsr_nous.pipeline.paths import repo_data_dir
    return repo_data_dir()


def main() -> int:
    ap = argparse.ArgumentParser(description="米游社官方敌对物种机制提取")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--data-dir", type=Path, default=None)
    args = ap.parse_args()
    enemies = list_enemies()
    print(f"敌对物种频道条目: {len(enemies)}", file=sys.stderr)
    if args.limit:
        enemies = enemies[:args.limit]
    out: dict[str, dict] = {}
    failed: list[dict] = []
    for i, e in enumerate(enemies, 1):
        parsed = parse_enemy(e["content_id"])
        if parsed and parsed.get("skills"):
            parsed["name"] = e["name"]
            out[e["name"]] = parsed
        else:
            failed.append(e)
        if i % 20 == 0 or i == len(enemies):
            print(f"progress {i}/{len(enemies)} ok={len(out)}", file=sys.stderr)
        time.sleep(0.3)
    data_dir = args.data_dir or _default_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / "miyoushe_enemy_data.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"written {target}（{len(out)} 敌人，{len(failed)} 失败）", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
