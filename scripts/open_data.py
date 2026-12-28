"""配布用データとデータ案内ページ、サイトマップ。build_web.py から呼ぶ。

画面連携用の docs/embed/ とは別に、docs/data/ へ書き出す。公開する列は tables() に挙げた分だけ。
"""
from common import DOCS, LEVELS, QUESTIONS, is_user
from open_data_core import export, jsonld, page_body, sitemap
from render_chart import GROUP_OF

ASSESSMENTS = {"evaluated": "資料を読んで評価した", "not_mentioned": "資料に言及がなく、値を3に置いた", "not_evaluated": "資料を確認できず、評価していない"}


def assessment(s):
    return "not_evaluated" if s["value"] is None else "not_mentioned" if s["unmentioned"] else "evaluated"


def tables(D):
    site, cases = D["apps"]["site"], D["cases"].values()
    blank = lambda r: {k: v if v != "" else None for k, v in r.items()}
    return [
        {"name": "cases", "title": "事例", "about": "一件が一つの開発事例。",
         "fields": [("analysis_id", "事例番号（I0001〜）。登録順に付け、再利用しない"), ("title", "題名"), ("short_title", "短い題名"), ("orgs", "企業・機関"),
                    ("industry", "産業"), ("is_reference", "半導体ユーザーの参考事例なら true"), ("field", "技術分野"),
                    ("start_year", "起点の年"), ("start_event", "起点の出来事（着手、発表など。事例ごとに異なる）"),
                    ("end_year", "終点の年"), ("end_event", "終点の出来事（出荷、量産、中断など。事例ごとに異なる）"), ("period_note", "期間についての注"),
                    ("stage", "到達段階"), ("status", "継続状況"), ("as_of", "継続状況の基準日"), ("summary", "要旨"),
                    ("change_tech", "技術の変化"), ("change_use", "用途の変化"), ("article_url", "個別解説のURL")],
         "rows": [blank(c) | {"is_reference": is_user(c), "article_url": f'{site}{c["analysis_id"]}/'} for c in cases]},
        {"name": "scores", "title": "六軸の評価", "about": "一件が一つの事例の一つの軸。値は作者の解釈で、事例や企業の優劣を示すものではない。",
         "fields": [("analysis_id", "事例番号"), ("axis", "軸の名前：" + "、".join(f"{a}（{q}）" for a, q in QUESTIONS.items())), ("group", "軸の属する領域（Art・Science・Craft）"),
                    ("value", "値。" + "、".join(f"{k}＝{v}" for k, v in LEVELS.items()) + "。未評価は値なし"),
                    ("assessment", "値の付け方。" + "、".join(f"{k}＝{v}" for k, v in ASSESSMENTS.items())),
                    ("rationale", "そう読んだ理由"), ("source_ids", "根拠にした出典番号"), ("confidence", "確信度（高・中・低）"), ("provisional", "暫定の値なら true")],
         "rows": [blank(s) | {"group": GROUP_OF[s["axis"]], "assessment": assessment(s), "provisional": s["provisional"] == "1"}
                  for c in cases for s in (c["scores"][a] for a in QUESTIONS)]},
        {"name": "sources", "title": "出典", "about": "一件が一つの公開資料。資料の本文や画像は含まない。",
         "fields": [("source_id", "出典番号（S0001〜）"), ("analysis_id", "この資料を使った事例番号"), ("title", "資料の題名か内容"), ("publisher", "発行者・掲載元"),
                    ("date", "公表日（分かる範囲。年だけ、年月だけもある）"), ("url", "URL"), ("location", "参照した箇所")],
         "rows": [blank(s) for s in D["sources"].values()]},
        {"name": "crosswalk", "title": "三つのアプリの対応表", "about": "一件が、I番号の事例と、技術開発マップのC番号かバリューチェーンのE番号との一つの対応。関連を示すもので、同じ出来事や因果関係を意味しない。",
         "fields": [("analysis_id", "事例番号（I番号）"), ("analysis_title", "事例の題名"), ("analysis_url", "個別解説のURL"),
                    ("app_id", "連携先。technology＝技術開発マップ、valuechain＝バリューチェーン・ブロックビューワー"), ("app_name", "連携先の名前"),
                    ("case_id", "連携先の項目番号（C番号かE番号）。app_id と組で使う"), ("case_label", "連携先の項目の見出し"), ("case_url", "連携先の項目を開くURL"),
                    ("relation", "primary＝その項目に最も近い事例、related＝関連する事例"), ("reason", "対応させた理由")],
         "rows": [blank(r) | {"analysis_title": D["cases"][r["analysis_id"]]["title"], "analysis_url": f'{site}{r["analysis_id"]}/',
                              "app_name": (app := D["apps"]["apps"][r["app_id"]])["name"], "case_url": app["case_url"].format(case_id=r["case_id"])}
                  for r in D["relations"]]},
    ]


def info(D):
    site = D["apps"]["site"]
    return {
        "base": site, "name": "semi-innov-triangle", "title": "技術創出事例分析のデータ", "repository": D["apps"]["repository"],
        "description": f'半導体と、半導体を使う製品・サービスの開発事例{len(D["cases"])}件について、期間、到達段階、六軸の評価と根拠、公開出典、二つの姉妹アプリとの対応をまとめたデータです。',
        "data_date": max(c["as_of"] for c in D["cases"].values()), "data_date_note": "継続状況を確かめた日のうち最も新しいもの",
        "license_scope": "作者の要旨、評価、根拠の文章、分類、対応表", "license_excluded": "出典の資料そのもの、企業名・製品名などの第三者の権利、プログラム",
        "excluded": ["出典の本文・写真", "編集用の番号、掲載順、画像の権利確認の記録", "個別解説の全文（各事例の article_url で読めます）",
                     "C番号とE番号を直接結ぶ組（I番号を介した対応だけを載せ、機械的には作っていません）"],
        "notes": [("六軸の3", "標準と評価した3は assessment が evaluated、資料に言及がなく3に置いたものは not_mentioned です。集計では分けて扱ってください。"),
                  ("未評価", "資料を確認できていない軸は value が値なし、assessment が not_evaluated です。0ではありません。"),
                  ("期間", "起点と終点の出来事は事例ごとに異なります。年数だけで開発の速さは比べられません。"),
                  ("対応表", "関係の近さと理由を示しています。三つのアプリの項目は、対象と期間がそれぞれ異なります。")],
        "cross": "三つのアプリをつなぐ対応表（crosswalk）は、このサイトで配布しています。C番号の事例とE番号の転換点の詳細は、それぞれの配布元にあります。",
        "example": f'''
# I0001 に対応する C番号と E番号を取り出す（Python、標準ライブラリだけ）
import json, urllib.request
url = "{site}data/crosswalk.json"
rows = json.load(urllib.request.urlopen(url))["records"]
for r in rows:
    if r["analysis_id"] == "I0001":
        print(r["case_id"], r["case_label"], r["relation"], r["reason"])

# 保存する
curl -O {site}data/scores.csv''',
    }


def build(D, page):
    I, T = info(D), tables(D)
    out = DOCS / "data"
    export(out, I, T)
    page("data/index.html", D, "../", page="data", title="研究・分析用データ｜技術創出事例分析", description=I["description"], canonical=I["base"] + "data/",
         head=jsonld(I, T), body=f'<div class="from" id="from" hidden></div><div class="text data">{page_body(out, I, T)}</div>', data='{"links":{}}')
    sitemap(DOCS / "sitemap.xml", [I["base"], I["base"] + "guide/", I["base"] + "data/", I["base"] + "strategy-team/", *(f"{I['base']}{a}/" for a in D["cases"])])
