"""製品カードから選定表を生成。根拠の値が変わったら計算例の再確認を促す。"""
from __future__ import annotations

from collections import Counter
from datetime import date
import math

from . import config, industry


def _check_inputs(f, products):
    """数値欄や照合条件の記述漏れを公開前に検出する。"""
    key = f["key"]
    mode, fields, rules = f["calc"], f["inputs"], f["rules"]
    if mode not in ("mass", "aspect", "ranges") or not 1 <= len(fields) <= 3:
        raise ValueError("選定表の方式・項目数 " + key)
    if any(not math.isfinite(x["value"]) or not x["min"] <= x["value"] <= x["max"] for x in fields):
        raise ValueError("初期条件 " + key)
    if not f["evidence"] or any(products[pk]["specs"] != specs for pk, specs in f["evidence"].items()):
        raise ValueError("仕様変更につき選定表の数値と根拠を再確認 " + key)
    if key == "electronic":
        if len(fields) != 3 or fields[1]["value"] > fields[2]["value"]:
            raise ValueError("最低温度と最高温度 " + key)
    if key == "radio":
        for pk in f["evidence"]:
            if not products[pk]["url"].endswith("/AA_2060_H403C.pdf#page=9") or not products[pk].get(
                    "reference", "").endswith("/QA_2060_H403A.pdf#page=6"):
                raise ValueError("取付板厚と寸法の参照先を照合してください")
    if mode == "ranges":
        if not rules or len(f["axis"]) != len(fields):
            raise ValueError("照合する表の列 " + key)
        if set(f["evidence"]) != {r["id"] for r in rules}:
            raise ValueError("照合する型番 " + key)
        for r in rules:
            if len(r["limits"]) != len(fields) or not all(1 < len(v) <= 3 for v in r["limits"]):
                raise ValueError("上下限の数 " + key)
            for (start, stop, *end), axis in zip(r["limits"], f["axis"]):
                if start is None and stop is None or start is not None and stop is not None and stop < start:
                    raise ValueError("上下限 " + key)
                if end and (start is None or end[0] <= start or stop is not None):
                    raise ValueError("上側の動作点 " + key)
                if axis not in f["evidence"][r["id"]]:
                    raise ValueError("確認対象の仕様 " + key)
    elif rules or len(fields) != 2:
        raise ValueError("計算例の入力条件 " + key)


def prepare(catalog, guides, contracts):
    data = industry.read("product_selection")
    date.fromisoformat(data["checked"])
    names = catalog["groups"]
    directory = data["fields"]
    if set(directory) != set(names):
        raise ValueError("選定表と製品分野を照合してください")
    related = {g["slug"]: g for g in guides}
    awards = {v["id"]: v for v in contracts["examples"]}
    for key, f in directory.items():
        group = {p["id"]: p for p in catalog["rows"] if p["group"] == key}
        target = [pk for c in f["chapters"] for pk in c["ids"]]
        if not group or Counter(target) != Counter(group.keys()):
            raise ValueError("選定表の型番に誤り " + key)
        for suffix in ("", "-small"):
            if not (config.STATIC_DIR / "img" / "selection" / (key + suffix + ".webp")).is_file():
                raise ValueError("分野の写真がありません " + key)
        if any(k == key or k not in names for k in f["others"]):
            raise ValueError("関連分野の参照 " + key)
        f.update(key=key, label=names[key], path=f"products/{key}/", checked=data["checked"],
                 count=len(group), firms=len({p["company"] for p in group.values()}),
                 related=related[f["guide"]], cases=[awards[n] for n in f["traces"]])
        _check_inputs(f, group)
        f["evidence_items"] = [group[k] for k in f["evidence"]]
        for c in f["chapters"]:
            c["entries"] = [group[pk] for pk in c["ids"]]
            c["sets"] = [row for row in catalog["examples"] if set(row["ids"]) <= set(c["ids"])]
        f["compare"] = list(f["evidence"]) if 1 < len(f["evidence"]) <= 4 else []
        f["search"] = " ".join([f["h1"], f["focus"], f["lead"], f["label"],
                                *[p["name"] for p in group.values()], *[c["title"] for c in f["chapters"]]])
    return directory


def schema(f):
    path = f["path"]
    entries = ((p["name"], path + "#model-" + p["id"]) for c in f["chapters"] for p in c["entries"])
    ld = industry.collection(f["h1"], path, entries)
    ld[0].update(description=f["lead"], image=f"{config.SITE_BASE_URL}/static/img/selection/{f['key']}.webp",
                 citation=list(dict.fromkeys(u for c in f["chapters"] for p in c["entries"]
                                             for u in (p["url"], p.get("reference")) if u)))
    return ld
