"""公開用の一覧、個別解説、読み方、本編用の埋め込みデータ、配布用データを docs/ に生成する。"""
import json
import shutil
import sys

import open_data
import validate
from common import (ARTICLES, AXES, DATA, DOCS, GROUPS, LEVELS, QUESTIONS, ROOT, STAGES, STATUSES, TEMPLATES, USER_LABEL, article, esc, fill,
                    is_user, load, markdown, org, period, values)
from open_data_core import notice
from render_chart import GROUP_OF, chart

CONTRAST = ("中断", "撤退", "転用")   # 年表で印を付ける対照事例
GROUP_JA = {"Art": "構想", "Craft": "実践", "Science": "組織・分析"}


def write(path, text):
    p = DOCS / path
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.read_bytes() == text.encode("utf-8"):   # 変わらないファイルには触れない
        return
    p.write_text(text, encoding="utf-8", newline="\n")


def script_json(d):
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def scored(c):
    return any(values(c).values())


def decade(c):
    y = c["start_year"] or c["end_year"]
    return f"{y // 10 * 10}年代" if y else "時期未確認"


def case_links(D):
    out = {}
    for r in D["relations"]:
        app = D["apps"]["apps"][r["app_id"]]
        e = out.setdefault(r["case_id"], {"app": r["app_id"], "name": app["name"], "label": r["case_label"], "url": app["case_url"].format(case_id=r["case_id"]), "ids": []})
        e["ids"].append(r["analysis_id"])
    return out


def pane(D, root, current):
    """全ページ共通の左ペイン。年表は起点の年（なければ終点）でまとめ、類型は台帳の値だけで選ぶ。"""
    cases = list(D["cases"].values())
    years = {}
    for c in sorted(cases, key=lambda c: (c["start_year"] or c["end_year"] or 9999, c["analysis_id"])):
        years.setdefault(decade(c), []).append(c)
    index = ""
    for d, cs in years.items():
        rows = "".join(
            f'<li data-id="{c["analysis_id"]}"><a href="{root}{c["analysis_id"]}/" data-keep="{c["analysis_id"]}"{" aria-current=page" if c is current else ""}>'
            f'<span class="y">{c["start_year"] or c["end_year"] or "—"}</span><span>{esc(c["short_title"])}</span>'
            + (f'<small>{"・".join(marks)}</small>' if (marks := ["ユーザー"] * is_user(c) + [c["status"]] * (c["status"] in CONTRAST)) else "") + "</a></li>" for c in cs)
        index += f'<details{" open" if current in cs else ""}><summary>{d}<span class="n">{len(cs)}</span></summary><ol>{rows}</ol></details>'

    def box(name, value, hit, text=None):
        n = sum(map(hit, cases))
        return f'<label class="chip"><input type="checkbox" name="{name}" value="{esc(value)}"{"" if n else " disabled"}><span>{esc(text or value)}<i>{n}</i></span></label>'

    def power(a):
        value = lambda c: c["scores"].get(a, {}).get("value") or 3
        return (f'<div class="power" role="group" aria-label="{a}"><b class="{GROUP_OF[a]}">{a}</b>'
                + box("core", a, lambda c: value(c) == 5, "中核") + box("weak", a, lambda c: value(c) < 3, "弱い") + "</div>")

    def select(name, label, options):
        opts = "".join(f'<option value="{esc(v)}">{esc(v)}</option>' for v in options)
        return f'<label>{label}<select name="{name}"><option value="">すべて</option>{opts}</select></label>' if len(options) > 1 else ""

    uniq = lambda it: list(dict.fromkeys(it))
    is_ = lambda k, v: lambda c: c[k] == v
    rest = (select("decade", "年代", list(years)) + select("org", "企業", uniq(o for c in cases for o in c["orgs"]))
            + select("stage", "到達段階", [s for s in STAGES if any(c["stage"] == s for c in cases)]))
    return f'''<form id="find" action="{root}" role="search">
<input type="search" name="q" placeholder="事例・企業を探す" aria-label="事例・企業を探す" autocomplete="off">
<div class="found"><span id="found">全{len(cases)}件</span><button type="button" id="reset" hidden>条件を解除</button></div>
<section><h2>年表</h2><p class="hint">起点の年で並べています。</p><div id="years">{index}</div></section>
<section><h2>類型で探す</h2>
<h3>動かした力</h3><p class="hint">中核は値が5、弱いは1か2の軸です。</p>{"".join(map(power, AXES))}
<h3>事例の種類</h3><div class="chips">{box("kind", "maker", lambda c: not is_user(c), "半導体の開発")}{box("kind", "user", is_user, USER_LABEL)}</div>
<h3>その後</h3><div class="chips">{"".join(box("status", s, is_("status", s)) for s in STATUSES if any(c["status"] == s for c in cases))}</div>
<h3>技術分野</h3><div class="chips">{"".join(box("field", f, is_("field", f)) for f in uniq(c["field"] for c in cases))}</div>
<details class="rest"><summary>ほかの条件</summary>{rest}</details>
<button type="submit" class="primary go">一覧で絞り込む</button></section>
</form>'''


def page(path, D, root, current=None, **kw):
    kw = {"head": "", "canonical": D["apps"]["site"] + path.removesuffix("index.html")} | kw
    write(path, fill("page.html", root=root, pane=pane(D, root, current), dashboard=D["apps"]["apps"]["technology"]["home"],
                     valuechain=D["apps"]["apps"]["valuechain"]["home"], **kw))


def key():
    return '<ul class="key">' + "".join(
        f'<li><b class="{g}">{g} {GROUP_JA[g]}</b><span>{"、".join(GROUPS[g])}</span></li>' for g in ("Art", "Craft", "Science")) + "</ul>"


def lineup(D, links):
    sorts = [("id", "番号順")] + [(a, f"{a}の高い順") for a in AXES] + [(g, f"{g}（{'・'.join(p)}）の平均順") for g, p in GROUPS.items()]
    controls = '<label class="sort">並べ替え<select name="sort"><option value="">年代順</option>' + "".join(
        f'<option value="{v}">{esc(t)}</option>' for v, t in sorts) + "</select></label>"
    cards = "".join(f'''<article class="case" data-id="{a}">
<div class="org"><span>{a}　{esc(org(c))}</span>{"" if scored(c) else '<span class="pending">六軸は未評価</span>'}</div>
<h2><a href="{a}/" data-keep="{a}">{esc(c["title"])}</a></h2>
{chart(c)}
<p class="period">{esc(period(c))}</p>
<p class="summary">{esc(c["summary"])}</p>
<label class="pick"><input type="checkbox" aria-label="{esc(c["short_title"])}を比較に選ぶ">比較に選ぶ</label>
</article>''' for a, c in D["cases"].items())
    data = {
        "axes": AXES, "groups": GROUPS, "groupOf": GROUP_OF, "questions": QUESTIONS, "links": links,
        "cases": {a: {"short": c["short_title"], "orgs": c["orgs"], "period": period(c), "decade": decade(c), "kind": "user" if is_user(c) else "maker",
                      "field": c["field"], "stage": c["stage"], "status": c["status"], "year": c["start_year"] or c["end_year"],
                      "scores": {x: {"value": s["value"], "level": s["level"], "rationale": s["rationale"], "confidence": s["confidence"],
                                     "sources": s["source_ids"]} for x, s in c["scores"].items()}}
                  for a, c in D["cases"].items()},
        "sources": {k: {"title": s["title"], "url": s["url"]} for k, s in D["sources"].items()},
    }
    users = sum(map(is_user, D["cases"].values()))
    body = f'''<div class="lead"><h1>技術の開発を動かした力を、読み比べる</h1>
<p>半導体の{len(D["cases"]) - users}の開発事例と、参考として{USER_LABEL}の{users}事例を、同じ六軸の図で並べました。中央は、記した二つの出来事の間の年数です。2〜4件を選ぶと、軸ごとの根拠を並べて読めます。</p>{key()}</div>
<div class="from" id="from" hidden></div>
<div class="controls"><p class="count" id="count" role="status"></p>{controls}</div>
<div class="lineup" id="lineup">{cards}</div>
<section class="compare" id="compare" aria-labelledby="cmpTitle" hidden><h2 id="cmpTitle">選んだ事例の比較</h2>
<p class="soft">起点と終点の出来事は事例ごとに異なります。年数だけで開発の速さは比べられません。</p><div id="compareBody"></div></section>
<div class="tray" id="tray" hidden><p id="trayText" role="status"></p><button type="button" class="primary" id="show">比較を見る</button><button type="button" id="copy">比較のURLをコピー</button><button type="button" id="clear">選択を解除</button></div>'''
    page("index.html", D, "./", page="lineup", title="技術創出事例分析", body=body, data=script_json(data),
         description="半導体技術の開発を動かした力を、六軸の図で読み比べる事例集")


def reference(s):
    tail = "、".join(x for x in (s["publisher"], s["date"], s["location"]) if x)
    return f'<li id="{s["source_id"]}"><span class="no">{s["source_id"]}</span><a href="{esc(s["url"])}" rel="noopener">{esc(s["title"])}</a>　{esc(tail)}</li>'


def related(D, c):
    """同じ本編項目に対応する事例を先に、続いて同じ分野の事例。"""
    main = lambda x: {l["case_id"] for l in x["links"] if l["app_id"] == "technology"}
    pool = [x for x in D["cases"].values() if x is not c]
    first = [x for x in pool if main(c) & main(x)]
    return (first + [x for x in pool if x["field"] == c["field"] and x not in first])[:4]


def detail(D, links, c):
    a = c["analysis_id"]
    tech, force, column = article(a)
    if scored(c):
        items = ""
        for x in AXES:
            s, g = c["scores"][x], GROUP_OF[x]
            head = f'<h3><span class="{g}">{x}</span>'
            if s["value"]:
                refs = "".join(f'<a href="#{i}">{i}</a>' for i in s["source_ids"])
                items += (f'<li>{head}{s["value"]} {s["level"]}<small>確信度 {s["confidence"]}</small></h3>'
                          f'<p>{esc(s["rationale"])}</p><p class="meta">出典　{refs}</p></li>')
            else:
                items += f'<li>{head}<small>未評価</small></h3></li>'
        axes = f'<ul class="axes">{items}</ul>'
    else:
        axes = '<p class="soft">この事例の六軸はまだ評価していません。値が低いという意味ではありません。</p>'
    here = ""
    for app, head in (("technology", "技術開発マップで見る転換点"), ("valuechain", "バリューチェーンで見る転換点")):
        if items := "".join(f'<li><a href="{esc(links[l["case_id"]]["url"])}" target="_blank" rel="noopener">{esc(l["case_label"])}</a>　<span class="soft">{esc(l["reason"])}</span></li>'
                            for l in c["links"] if l["app_id"] == app):
            here += f'<h2>{head}</h2><ul class="related">{items}</ul>'
    rel = "".join(f'<li><a href="../{x["analysis_id"]}/" data-keep="{x["analysis_id"]}">{esc(x["title"])}</a>　<a href="../?compare={a},{x["analysis_id"]}" aria-label="{esc(x["short_title"])}と比較する">比較する</a></li>' for x in related(D, c))
    note = f'<dt>期間の注</dt><dd>{esc(c["period_note"])}</dd>' if c["period_note"] else ""
    body = f'''<div class="from" id="from" hidden></div>
<article class="detail">
<div class="top"><h1>{esc(c["title"])}</h1><p>{a}　{esc(org(c))}</p></div>
<div class="fig">{chart(c, base="../")}<dl><dt>期間</dt><dd>{esc(period(c))}</dd>{note}
<dt>技術の変化</dt><dd>{esc(c["change_tech"])}</dd><dt>用途の変化</dt><dd>{esc(c["change_use"])}</dd>
<dt>到達段階</dt><dd>{c["stage"]}</dd><dt>継続状況</dt><dd>{c["status"]}（{c["as_of"]}時点）</dd></dl></div>
<div class="text"><h2>技術の変化</h2>{markdown(tech)}
<h2>開発を動かした力</h2>{markdown(force)}
<h2>六軸の根拠</h2>{axes}
{markdown(column) if column else ""}
<h2>出典</h2><ul class="refs">{"".join(map(reference, c["sources"]))}</ul>
<h2>関連事例</h2><ul class="related">{rel}</ul>{here}</div>
</article>'''
    page(f"{a}/index.html", D, "../", c, page="detail", title=f'{esc(c["title"])}｜技術創出事例分析', description=esc(c["summary"]),
         body=body, data=script_json({"id": a, "links": links}))


def reading_rules():
    rows = "".join(f'<li><h3><span class="{GROUP_OF[a]}">{a}</span></h3><p>{QUESTIONS[a]}</p></li>' for a in AXES)
    return f'''<p>六軸は、開発に参加した人々や組織が持ち寄った力を、事例ごとに読み取るためのものです。ミンツバーグの Art、Craft、Science を手掛かりにした独自の整理で、個人の能力評価や企業の順位付けには使いません。</p>
<ul class="axes">{rows}</ul>
<h3>値の目安</h3><p>{"、".join(f"{k}＝{v}" for k, v in LEVELS.items())}。3は、開発を進めるうえで通常の働きをしたと読める場合です。2は、弱さが開発の妨げになったと資料から分かる場合、1は、欠けていたことが中断や撤退の主な原因になったと分かる場合に限って付けます。読んだ資料に記述のない軸は「言及なし」とし、標準と同じ3の位置に白抜きの丸で示します。標準だったと確かめたわけではありません。止まったという結果だけを理由に、低い値は付けません。値は一つの事例の中での強弱で、事例どうしや企業の優劣は表しません。六軸の総合点は作りません。肝心の資料を読めていない軸は空欄とし、その軸を含む三角形は塗りません。</p>
<h3>{USER_LABEL}</h3><p>左上に「{USER_LABEL}」と記した図は、参考事例です。車、情報機器、ネットサービスなど、半導体を使って製品や事業を作った側の開発を取り上げ、需要がどう生まれたかを読むために加えました。六軸の付け方は、半導体の開発事例と同じです。</p>
<h3>中央の年数</h3><p>終点の年から起点の年を引いた概数です。着手、公表、サンプル、量産など、起点と終点の出来事は事例ごとに異なるため、年数だけで開発の速さは比べられません。時期が分からない場合は「—」とします。</p>
<h3>確信度</h3><p>値ごとに、根拠、出典、確信度（高・中・低）を示します。値は公開資料に基づく読み取りで、新しい資料が見つかれば改めます。</p>'''


def guide(D, links):
    body = f'''<div class="from" id="from" hidden></div><div class="guide"><div class="text"><h1>図の読み方</h1>{reading_rules()}
{markdown((ARTICLES / "theory.md").read_text(encoding="utf-8"))}
{markdown((ARTICLES / "notes.md").read_text(encoding="utf-8"))}
{notice(open_data.info(D))}</div>
<div class="fig">{chart(D["cases"]["I0001"], base="../")}<p class="soft">例　{esc(D["cases"]["I0001"]["short_title"])}</p></div></div>'''
    page("guide/index.html", D, "../", page="guide", title="図の読み方｜技術創出事例分析", body=body,
         data=script_json({"links": links}), description="六軸と三つの三角形の読み方")


def embed(D):
    """連携先（本編と EPRVALCHNview）のポップアップが読む JSON。連携先ごとに一つ。"""
    for app in D["apps"]["apps"]:
        rel, used = {}, {}
        for r in D["relations"]:
            if r["app_id"] == app:
                rel.setdefault(r["case_id"], []).append({"id": r["analysis_id"], "relation": r["relation"]})
                c = D["cases"][r["analysis_id"]]
                used[r["analysis_id"]] = {"title": c["title"], "org": org(c), "period": period(c), "summary": c["summary"],
                                          "scored": scored(c), "user": is_user(c), "svg": chart(c, small=True, base=D["apps"]["site"])}
        write(f"embed/{app}.json", json.dumps({"schema": 1, "site": D["apps"]["site"], "links": rel, "cases": used}, ensure_ascii=False, indent=1))


def strategy_team(D):
    """戦略共創室のプロジェクト組成。工程と事例の対応は data/strategy_team.json、抄録と図は台帳から差し込む。"""
    S = json.loads((DATA / "strategy_team.json").read_text(encoding="utf-8"))
    cases = {}
    for a, x in S["cases"].items():
        c = D["cases"][a]
        cases[a] = x | {"title": esc(c["title"]), "org": esc(org(c)), "period": esc(period(c)), "stage": c["stage"], "status": c["status"],
                        "summary": esc(c["summary"]), "svg": chart(c, small=True, base="../")}
    G = json.loads((DATA / "strategy_guide.json").read_text(encoding="utf-8"))
    guide = {"office": script_json({"phases": G["phases"], "terms": G["terms"]["office"]}), "team": script_json({"terms": G["terms"]["team"]})}
    scenes = {f'{s["mode"]}-{s["step"]}': {k: esc(v) for k, v in s.items() if k not in ("mode", "step")} for s in S["scenes"]}
    inner = lambda name, **kw: json.dumps(fill(f"strategy-team/{name}.html", **kw), ensure_ascii=False).replace("<", "\\u003c")
    write("strategy-team/index.html", fill("strategy-team/index.html", canonical=D["apps"]["site"] + "strategy-team/", count=len(cases),
                                           office=inner("office", guide=guide["office"]),
                                           team=inner("team", guide=guide["team"], cases=script_json(cases), scenes=script_json(scenes))))


def build():
    if problems := validate.check():
        sys.exit("\n".join(problems))
    D = load()
    links = case_links(D)
    DOCS.mkdir(exist_ok=True)
    for f in ("app.css", "app.js"):
        shutil.copyfile(TEMPLATES / f, DOCS / f)
    shutil.copytree(ROOT / "assets", DOCS / "assets", dirs_exist_ok=True)
    write(".nojekyll", "")
    lineup(D, links)
    guide(D, links)
    for c in D["cases"].values():
        detail(D, links, c)
    embed(D)
    strategy_team(D)
    open_data.build(D, page)
    print(f"docs/ に {len(D['cases'])} 件を生成しました")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build()
