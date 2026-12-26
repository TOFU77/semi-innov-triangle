"""台帳の読み込みと、原稿用の小さな Markdown 変換。標準ライブラリだけで動く。"""
import csv
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, ARTICLES, TEMPLATES, DOCS = (ROOT / d for d in ("data", "articles", "templates", "docs"))

# 軸名で値を割り当てる。CSV の行順・列順には依存しない。
AXES = ["新技術着想", "実用牽引", "組織動員", "計数管理", "順次解決", "関係者協力"]
GROUPS = {"Art": ("新技術着想", "実用牽引"), "Science": ("組織動員", "計数管理"), "Craft": ("順次解決", "関係者協力")}
QUESTIONS = {
    "新技術着想": "新しい構造や工程をどこで着想したか",
    "実用牽引": "想定した用途がどの仕様を決めたか",
    "組織動員": "人員、設備、資金をどう動員したか",
    "計数管理": "性能、歩留まり、進捗の数値がどの判断を変えたか",
    "順次解決": "課題をどの順序で切り分けて解いたか",
    "関係者協力": "異なる専門や会社の間で何を受け渡したか",
}
LEVELS = {1: "欠如", 2: "不足", 3: "標準", 4: "重要", 5: "中核"}
UNMENTIONED = "言及なし"   # 根拠欄をこの語で始めた軸。値は標準と同じ3に置き、図では白抜きにする
STAGES = ["研究・技術発表", "参考展示", "サンプル", "製品発表", "商品化", "量産"]
STATUSES = ["継続", "中断", "撤退", "転用", "未確認"]
USER_LABEL = "半導体ユーザー"   # 産業が「半導体」以外の事例。参考事例として図と一覧に印を付ける
esc = html.escape


def read_csv(name, folder=DATA):
    with open(Path(folder) / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load(folder=DATA):
    """台帳一式を、事例を軸に束ねて返す。先に validate.check() を通すこと。"""
    apps = json.loads((Path(folder) / "apps.json").read_text(encoding="utf-8"))
    sources = {s["source_id"]: s for s in read_csv("sources.csv", folder)}
    cases = {}
    for c in sorted(read_csv("cases.csv", folder), key=lambda c: int(c["display_order"])):
        c["orgs"] = c["orgs"].split(";")
        for k in ("start_year", "end_year"):
            c[k] = int(c[k]) if c[k] else None
        c["years"] = c["end_year"] - c["start_year"] if c["start_year"] and c["end_year"] else None
        c["scores"], c["links"] = {}, []
        c["sources"] = [s for s in sources.values() if s["analysis_id"] == c["analysis_id"]]
        cases[c["analysis_id"]] = c
    for s in read_csv("scores.csv", folder):
        s["value"] = int(s["value"]) if s["value"] else None
        s["unmentioned"] = s["rationale"].startswith(UNMENTIONED)
        s["level"] = UNMENTIONED if s["unmentioned"] else LEVELS.get(s["value"], "")
        s["source_ids"] = [x for x in s["source_ids"].split(";") if x]
        cases[s["analysis_id"]]["scores"][s["axis"]] = s
    relations = sorted(read_csv("relations.csv", folder), key=lambda r: (r["app_id"], r["case_id"], int(r["display_order"])))
    for r in relations:
        cases[r["analysis_id"]]["links"].append(r)
    return {"apps": apps, "sources": sources, "cases": cases, "relations": relations}


def values(case):
    return {a: (case["scores"].get(a) or {}).get("value") for a in AXES}


def unmentioned(case):
    return {a for a, s in case["scores"].items() if s["unmentioned"]}


def is_user(case):
    return case["industry"] != "半導体"


def org(case):
    return "・".join(case["orgs"])


def center(case):
    return "—" if case["years"] is None else f"{case['years']}年"


def period(case):
    ends = [f"{case[k + '_year']}年 {case[k + '_event']}" for k in ("start", "end") if case[k + "_year"]]
    return " → ".join(ends) or "時期未確認"


def inline(s):
    s = esc(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    # URL に一組までの丸括弧を許す（DOI に含まれるため）
    return re.sub(r"\[([^\]]+)\]\((https?://(?:[^\s()]|\([^\s()]*\))+)\)",
                  lambda m: f'<a href="{m[2].replace(chr(34), "%22")}" rel="noopener">{m[1]}</a>', s)


def markdown(text, shift=0):
    """見出し・段落・表・引用・箇条書きを HTML にする（原稿で使う記法だけ）。"""
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().split("\n")
        if m := re.match(r"(#{2,4}) (.+)", lines[0]):
            n = len(m[1]) + shift
            out.append(f"<h{n}>{inline(m[2])}</h{n}>")
            if lines[1:]:
                out.append(markdown("\n".join(lines[1:]), shift))
        elif lines[0].startswith("|"):
            rows = [[inline(x.strip()) for x in l.strip().strip("|").split("|")] for l in lines]
            head = "".join(f'<th scope="col">{x}</th>' for x in rows[0])
            body = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows[2:])
            out.append(f'<div class="table"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
        elif lines[0].startswith(">"):
            out.append(f'<aside class="column">{markdown(chr(10).join(re.sub(r"^> ?", "", l) for l in lines), shift)}</aside>')
        elif lines[0].startswith("- "):
            out.append("<ul>" + "".join(f"<li>{inline(l[2:])}</li>" for l in lines) + "</ul>")
        else:
            out.append(f"<p>{inline(''.join(lines))}</p>")
    return "\n".join(out)


def article(aid):
    """記事を（技術の変化, 開発を動かした力, 技術経営コラム）に分ける。"""
    text = (ARTICLES / f"{aid}.md").read_text(encoding="utf-8")
    m = re.fullmatch(r"\s*## 技術の変化\n(.*?)\n## 開発を動かした力\n(.*?)(\n> .*)?", text, re.S)
    if not m:
        raise ValueError(f"{aid}.md: 「## 技術の変化」「## 開発を動かした力」の順の見出しが必要")
    return m[1], m[2], m[3] or ""


def fill(template, **kw):
    """{{name}} を差し込む。未定義の差し込み口が残れば止める。"""
    text = (TEMPLATES / template).read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(kw[m[1]]), text)
