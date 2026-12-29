"""試験設備の検索・比較。公表寸法と装置寸法を分離して持つ。"""
from __future__ import annotations

from datetime import date
from math import isfinite
import re
from urllib.parse import urlsplit

from . import config, industry


def positive(x):
    return type(x) in (float, int) and isfinite(x) and x > 0


def band(value, depth=0):
    """[下限, 上限]。正弦波/ランダム、更に垂直/水平で異なるときだけ分岐。"""
    if not isinstance(value, list) or len(value) != 2 or depth > 2:
        return False
    a, b = value
    if isinstance(a, list) or isinstance(b, list):
        return all(x is None or band(x, depth + 1) for x in value)
    return positive(b) and (a is None or a == 0 or positive(a) and a < b)


def check(row, thermal):
    label = row["id"]
    if len(row["info"]) != 3 or not row["types"] or not row["refs"]:
        raise ValueError("仕様・資料の不足 " + label)
    if not set(row["types"]) <= {"受託", "設備利用", "レンタル", "運転者付き", "利用相談"}:
        raise ValueError("利用方法 " + label)
    for u in [row["contact"], *[r["url"] for r in row["refs"]]]:
        url = urlsplit(u)
        if not url.netloc or url.scheme != "https":
            raise ValueError("出典 " + label)
    for r in row.get("rates", []):
        if len(r) != 4 or not r[0] or r[1] not in ("日", "時間", "回", "4時間") or not positive(r[2]) or r[3] < 0:
            raise ValueError("利用料 " + label)
        if not all(type(v) is int for v in r[2:]) or not row.get("price"):
            raise ValueError("利用料の根拠 " + label)
    rates = row.get("rates", [])
    if len(rates) != len({r[0] for r in rates}):
        raise ValueError("料金区分が重複 " + label)
    if rates and len(row["types"]) > 1:
        sub = row.get("rate_modes", [])
        if len(sub) != len(rates) or not set(sub) <= set(row["types"]):
            raise ValueError("試算と利用方法の対応 " + label)
    after = row.get("after")
    if after is not None:
        if (not rates or row.get("step") or not positive(after["hours"]) or type(after["hours"]) is not int
                or len(after["rates"]) != len(rates) or any(r[1] != "時間" for r in rates)
                or not all(type(a) is int and a > 0 for a in after["rates"])):
            raise ValueError("超過料金 " + label)
    if row.get("step") and (not rates or any(r[1] != "時間" for r in rates)):
        raise ValueError("初回料金 " + label)
    if thermal:
        if any(k in row for k in ("hz", "kg", "mounts", "axis")):
            raise ValueError("振動の値 " + label)
        if "pressure" in row:
            p, unit = row["pressure"]
            if not positive(p) or unit not in {"Pa", "Torr"}:
                raise ValueError("圧力または単位 " + label)
        if "temperature" in row:
            low, high, control = row["temperature"]
            if not (isfinite(low) and isfinite(high) and -273.15 <= low < high and control):
                raise ValueError("温度範囲または制御点 " + label)
        if "load" in row:
            mass, target = row["load"]
            if not positive(mass) or not target:
                raise ValueError("質量上限 " + label)
        for size in row.get("sizes", []):
            if len(size) not in (3, 4) or not all(positive(x) for x in size[:3]):
                raise ValueError("供試体の幅・奥行・高さ " + label)
    elif any(k in row for k in ("sizes", "pressure", "temperature", "load")) or ("hz" in row and not band(row["hz"])):
        raise ValueError("周波数帯 " + label)
    for key in ("axis", "wave"):
        if key in row and row[key] not in (0, 1):
            raise ValueError("方向・波形 " + label)
    if "maxHours" in row:
        if (not positive(row["maxHours"]) or type(row["maxHours"]) is not int or not rates
                or any(r[1] != "時間" for r in rates)):
            raise ValueError("試算の上限 " + label)
    for table in row.get("mounts", []):
        if ("axis" not in table or table["axis"] not in (None, 0, 1) or table.get("wave", 0) not in (0, 1)
                or not table.get("name") or not band(table.get("hz"))
                or table.get("kg") is not None and not positive(table["kg"])):
            raise ValueError("取付台 " + label)
    if "kg" in row:
        kg = row["kg"]
        pair = isinstance(kg, list) and len(kg) == 2 and any(positive(x) for x in kg)
        if not positive(kg) and not (pair and all(x is None or positive(x) for x in kg)):
            raise ValueError("搭載質量 " + label)


def prepare(companies, guides):
    result = {}
    company_ids = {x["id"] for x in companies}
    for key in ("thermal-vacuum", "vibration"):
        lab = industry.read("labs_" + key)
        date.fromisoformat(lab["checked"])
        for suffix in ("", "-small"):
            if not (config.STATIC_DIR / "img" / "labs" / (key + suffix + ".webp")).is_file():
                raise ValueError("試験写真 " + key)
        rows = lab["rows"]
        ids = {x["id"] for x in rows}
        if len(rows) != len(ids) or not ids.issuperset(lab["example"] + [v[2] for v in lab["learn"]]):
            raise ValueError("試験設備ID " + key)
        if any(not ids.issuperset(h.get("options", [])) for h in lab["holds"]):
            raise ValueError("案内先の試験設備ID " + key)
        if not any(g["slug"] == lab["related"] for g in guides):
            raise ValueError("関連記事 " + key)
        for x in rows:
            check(x, key == "thermal-vacuum")
            if not re.fullmatch("[a-z0-9-]+", x["id"]) or x.get("company") and x["company"] not in company_ids:
                raise ValueError("会社・設備ID " + x["id"])
            x["pref"] = next((p for p in industry.PREFS if x["area"].startswith(p)), "場所を相談")
            spec_keys = ("hz", "kg", "sizes", "rates", "axis", "wave", "step", "mounts", "after", "rate_modes",
                         "maxHours", "pressure", "temperature", "load")
            x["specs"] = {k: x[k] for k in spec_keys if k in x}
            for mount in x.get("mounts", []):
                low, high = mount["hz"]
                mount["range"] = (f"{low:,}〜" if low is not None else "上限") + f"{high:,} Hz" + (
                    "未満" if mount.get("exclusive") else "")
            x["size_text"] = [" × ".join(f"{v:,}" for v in dims[:3]) + " mm"
                              + (f"（{dims[3]}）" if len(dims) == 4 else "") for dims in x.get("sizes", [])]
            x["quoted"] = bool(re.search(r"[0-9]万?円", x["price"]))
            x["name"] = x["org"] + "　" + x["model"]
            x["search"] = " ".join([x["name"], x["area"], *x["types"], x.get("aliases", ""),
                                    *x["info"], *x["size_text"], x["price"]])
        rated = sum("rates" in x for x in rows)
        code = lab["subject"]
        count = len(rows)
        points = "供試体寸法と温度・圧力" if key == "thermal-vacuum" else "加振力と周波数・搭載質量"
        lab.update(
            key=key, path="kigyo/test/" + key + "/", count=count, rated=rated,
            title=f"{code}はどこに頼める？国内の設備・サービス{count}件と料金比較",
            description=f"衛星部品などの{code}の依頼先を探す。受託・機器利用など{count}件の{points}、"
                        f"料金、地域、相談先を比較。{rated}件で利用料を試算できます。公的機関や各社の資料へ直接案内します。",
            places=[p for p in industry.PREFS + ["場所を相談"] if p in {x["pref"] for x in rows}],
            modes=list(dict.fromkeys(op for x in rows for op in x["types"])),
            by_id={x["id"]: x for x in rows},
            criteria={k: sum(k in x for x in rows) for k in ("pressure", "temperature", "load")},
            cost_count=sum(x["quoted"] for x in rows))
        result[key] = lab
    return result


def schema(lab):
    name, path, rows = lab["h1"], lab["path"], lab["rows"]
    ld = industry.collection(name, path, ((x["name"], path + "#lab-" + x["id"]) for x in rows))
    ld[0].update(description=lab["description"], image=f"{config.SITE_BASE_URL}/static/img/labs/{lab['key']}.webp",
                 citation=list(dict.fromkeys(r["url"] for x in rows for r in x["refs"])))
    return ld
