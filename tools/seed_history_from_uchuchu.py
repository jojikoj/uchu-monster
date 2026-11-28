"""旧 uchuchu.tech のリポジトリに残る毎日の data/launches.json（2026-07-18〜）から、
予定日時の変更の記録と、過去の打ち上げの最終状態を取り出して新サイトの data/ に入れる（一度だけ使う）。

使い方: python3 -m tools.seed_history_from_uchuchu ~/UchUchU
旧データは 2026-11-27 まで日時の確度（net_precision）を持っていない。確度だけが
「無し→あり」に変わった記録は変更として数えない（集め方が変わっただけのため）。
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
old = Path(sys.argv[1]).expanduser()
revs = subprocess.check_output(["git", "-C", str(old), "log", "--reverse", "--format=%H",
                                "--", "data/launches.json"]).decode().split()
history, archive = {}, {}
for h in revs:
    try:
        d = json.loads(subprocess.check_output(["git", "-C", str(old), "show", f"{h}:data/launches.json"]))
    except Exception:
        continue
    seen = d.get("generated_at")
    for it in d.get("items", []):
        lid = it.get("id")
        if not lid:
            continue
        archive[lid] = it
        rec = {"seen": seen, "net": it.get("net"), "precision": it.get("net_precision"),
               "status": it.get("status")}
        e = history.setdefault(lid, {"name": it.get("name"), "changes": []})
        e["name"] = it.get("name")
        last = e["changes"][-1] if e["changes"] else None
        if last and last["net"] == rec["net"] and last["status"] == rec["status"]:
            if last["precision"] != rec["precision"] and last["precision"] is None:
                last["precision"] = rec["precision"]  # 確度を集め始めただけ
            continue
        e["changes"].append(rec)
dd = ROOT / "data"; dd.mkdir(exist_ok=True)
(dd / "launch_history.json").write_text(json.dumps(history, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
(dd / "launch_archive.json").write_text(json.dumps(archive, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
print("snapshots", len(revs), "launches", len(history))
