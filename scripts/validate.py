"""台帳の検査。番号重複、参照切れ、評価範囲、根拠欠落を調べ、問題があれば終了コード1。

python scripts/validate.py [--dashboard ../semi-tech-dashboard-draft]
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

from common import ARTICLES, AXES, DATA, STAGES, STATUSES, UNMENTIONED, article, read_csv


def strategy(S, ids):
    """data/strategy_team.json：工程ごとに事例は一つ。事例は台帳にあり、どれかの工程で使われていること。"""
    err, name = [], "strategy_team.json"
    for k, n in Counter((s["mode"], s["step"]) for s in S["scenes"]).items():
        if k[0] not in ("Needs", "Seeds", "Vision", "Team") or k[1] not in range(1, 17):
            err.append(f"{name}: 起点か工程番号が不明 {k}")
        if n > 1:
            err.append(f"{name}: {k} に事例が {n} 件ある")
    used = {s["case"] for s in S["scenes"]}
    err += [f"{name}: 台帳に無い事例 {a}" for a in sorted((used | set(S["cases"])) - ids)]
    err += [f"{name}: cases と scenes の事例がそろわない {a}" for a in sorted(used ^ set(S["cases"]))]
    err += [f'{name}: {s["mode"]} {s["step"]} の見出しか場面が空' for s in S["scenes"] if not (s["phase"] and s["story"])]
    err += [f'{name}: {s["mode"]} {s["step"]} のリンクが不正' for s in S["scenes"]
            if ("url" in s) != ("link" in s) or not s.get("url", "https://").startswith("https://") or "drive.google" in s.get("url", "")]
    return err


def check(folder=DATA, articles=ARTICLES, dashboard=None, valuechain=None):
    err = []
    cases, scores, rels, sources = (read_csv(f"{n}.csv", folder) for n in ("cases", "scores", "relations", "sources"))
    apps = json.loads((Path(folder) / "apps.json").read_text(encoding="utf-8"))["apps"]

    def unique(rows, key, name):
        for k, n in Counter(key(r) for r in rows).items():
            if n > 1:
                err.append(f"{name}: {k} が {n} 回ある")

    unique(cases, lambda r: r["analysis_id"], "cases.csv 分析番号")
    unique(cases, lambda r: r["manuscript_id"], "cases.csv 原稿番号")
    unique(cases, lambda r: r["display_order"], "cases.csv 掲載順")
    unique(sources, lambda r: r["source_id"], "sources.csv 出典番号")
    unique(scores, lambda r: (r["analysis_id"], r["axis"]), "scores.csv 事例と軸")
    unique(rels, lambda r: (r["app_id"], r["case_id"], r["analysis_id"]), "relations.csv 対応")
    unique([r for r in rels if r["relation"] == "primary"], lambda r: (r["app_id"], r["case_id"]), "relations.csv 主事例")
    ids, src = {c["analysis_id"] for c in cases}, {s["source_id"]: s for s in sources}

    err += strategy(json.loads((Path(folder) / "strategy_team.json").read_text(encoding="utf-8")), ids)

    for c in cases:
        a = c["analysis_id"]
        if not re.fullmatch(r"I\d{4}", a):
            err.append(f"cases.csv: 番号の形式が違う {a}")
        for k in ("title", "short_title", "orgs", "industry", "field", "as_of", "summary"):
            if not c[k]:
                err.append(f"cases.csv {a}: {k} が空")
        if c["stage"] not in STAGES:
            err.append(f"cases.csv {a}: 到達段階が不明 {c['stage']}")
        if c["status"] not in STATUSES:
            err.append(f"cases.csv {a}: 継続状況が不明 {c['status']}")
        for k in ("start", "end"):
            y, e = c[k + "_year"], c[k + "_event"]
            if bool(y) != bool(e):
                err.append(f"cases.csv {a}: {k} の年と出来事は必ず併記する")
            if y and not re.fullmatch(r"\d{4}", y):
                err.append(f"cases.csv {a}: {k}_year が年でない {y}")
        if c["start_year"] and c["end_year"] and c["start_year"] > c["end_year"]:
            err.append(f"cases.csv {a}: 起点が終点より後")
        if not (c["start_year"] and c["end_year"]) and not c["period_note"]:
            err.append(f"cases.csv {a}: 期間を出せない理由（period_note）が空")
        if {s["axis"] for s in scores if s["analysis_id"] == a} != set(AXES):
            err.append(f"scores.csv {a}: 六軸の行がそろっていない")
        if not (Path(articles) / f"{a}.md").exists():
            err.append(f"articles/{a}.md が無い")
        elif Path(articles) == ARTICLES:
            try:
                article(a)
            except ValueError as e:
                err.append(str(e))

    for s in scores:
        w = f"scores.csv {s['analysis_id']} {s['axis']}"
        if s["analysis_id"] not in ids:
            err.append(f"{w}: 台帳に無い事例")
        if s["value"]:
            if s["value"] not in set("12345"):
                err.append(f"{w}: 値は1〜5 {s['value']}")
            if not s["rationale"]:
                err.append(f"{w}: 根拠が空")
            if s["rationale"].startswith(UNMENTIONED) and s["value"] != "3":
                err.append(f"{w}: 言及なしの軸の値は3")
            if not s["source_ids"]:
                err.append(f"{w}: 出典が空")
            if s["confidence"] not in ("高", "中", "低"):
                err.append(f"{w}: 確信度は高・中・低")
            if s["provisional"] not in ("0", "1"):
                err.append(f"{w}: 暫定フラグは0か1")
        for x in filter(None, s["source_ids"].split(";")):
            if x not in src:
                err.append(f"{w}: 出典 {x} が無い")
            elif src[x]["analysis_id"] != s["analysis_id"]:
                err.append(f"{w}: 出典 {x} は {src[x]['analysis_id']} のもの")
    for s in sources:
        if s["analysis_id"] not in ids:
            err.append(f"sources.csv {s['source_id']}: 台帳に無い事例")
        if not s["url"].startswith("https://"):
            err.append(f"sources.csv {s['source_id']}: URL が https でない")
        if "drive.google.com" in s["url"]:
            err.append(f"sources.csv {s['source_id']}: 編集用 Drive のリンクは公開できない")
    for r in rels:
        w = f"relations.csv {r['case_id']}→{r['analysis_id']}"
        if r["analysis_id"] not in ids:
            err.append(f"{w}: 台帳に無い事例")
        if r["app_id"] not in apps:
            err.append(f"{w}: apps.json に無い連携先 {r['app_id']}")
        if r["relation"] not in ("primary", "related"):
            err.append(f"{w}: relation は primary か related")

    if dashboard:   # 連携先の事例番号・見出しとの照合
        with open(Path(dashboard) / "data/initial/cases.csv", encoding="utf-8-sig", newline="") as f:
            ev = {r["case_id"]: r["event"] for r in csv.DictReader(f)}
        for r in rels:
            if r["app_id"] == "technology" and ev.get(r["case_id"]) != r["case_label"]:
                err.append(f"relations.csv {r['case_id']}: 本編の見出しと違う（本編: {ev.get(r['case_id'])}）")
    if valuechain:
        ev = {f'E{e["index"]:03d}': (e["year"], e["title"]) for c in json.loads((Path(valuechain) / "novelize/chapters.json").read_text(encoding="utf-8")) for e in c["events"]}
        for r in rels:
            y, t = ev.get(r["case_id"], ("", ""))
            if r["app_id"] == "valuechain" and not (t and r["case_label"].startswith(f"{y} ") and r["case_label"].endswith(f"：{t}")):
                err.append(f"relations.csv {r['case_id']}: 転換点の見出しと違う（EPRVALCHNview: {y} {t}）")
    return err


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--dashboard")
    p.add_argument("--valuechain")
    a = p.parse_args()
    problems = check(dashboard=a.dashboard, valuechain=a.valuechain)
    print("\n".join(problems) or "台帳に問題はありません")
    sys.exit(bool(problems))
