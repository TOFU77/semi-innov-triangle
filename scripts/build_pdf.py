"""通読版 docs/book.pdf を生成する（A4縦、一件を見開き二ページ）。

Playwright の Chromium で印刷する。本文があふれるページは文字を少しずつ縮め、
下限でも収まらなければ止める。左ページは偶数ページに固定する。
"""
import sys

import validate
from build_web import case_links, reading_rules, scored
from common import ARTICLES, AXES, DOCS, ROOT, TEMPLATES, USER_LABEL, article, esc, is_user, load, markdown, org, period
from render_chart import GROUP_OF, chart

FIT = """min => [...document.querySelectorAll('.flow')].map(el => {
  let s = 10; const over = () => el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1;
  while (over() && s > min) { s -= 0.1; el.style.setProperty('--fs', s + 'pt'); }
  return {page: el.parentElement.dataset.no, size: +s.toFixed(1), over: over()};
})"""


def html_book(D):
    cases, pages = list(D["cases"].values()), []

    def add(body, flow=True):
        no = len(pages) + 1
        foot = f'<div class="foot"><span>技術創出事例分析</span><span>{no}</span></div>' if no > 1 else ""
        inner = f'<div class="flow">{body}</div>' if flow else body
        pages.append(f'<section class="page {"left" if no % 2 == 0 else "right"}" data-no="{no}">{inner}{foot}</section>')
        return no

    chunks = lambda xs, n: [xs[i:i + n] for i in range(0, len(xs), n)]
    first = 8   # 表紙、目次の見開き二つ、読み方と分類の見開きの次。偶数＝見開きの左
    start = {c["analysis_id"]: first + 2 * i for i, c in enumerate(cases)}
    gallery = first + 2 * len(cases)
    notes = gallery + len(chunks(cases, 9))
    numbered = chunks(sorted(D["cases"].items()), 26)
    items = chunks([(k, v) for k, v in sorted(case_links(D).items()) if v["app"] == "technology"], 24)
    index = notes + 1
    refs = index + len(numbered) + len(items)

    done = [c for c in cases if scored(c)][:3]
    add('<div class="cover"><div><h1>技術創出事例分析</h1><p>半導体の開発を動かした力を、読み比べる</p></div><div class="trio">'
        + "".join(f'<div>{chart(c, "print")}<p>{esc(c["short_title"])}</p></div>' for c in done)
        + f'</div><p class="soft">通読版　{max(c["as_of"] for c in cases)}時点　全{len(cases)}件（うち{USER_LABEL}の参考事例{sum(map(is_user, cases))}件、六軸を評価済み {sum(map(scored, cases))}件）<br>© 2026 福田徹 · <a href="https://creativecommons.org/licenses/by-nc/4.0/deed.ja">CC BY-NC 4.0</a><br><small>オリジナルの解説・図表・データに適用（第三者の権利を除く）。企業名・製品名は各社の商標です。出来事の解釈は資料に基づく試案です。</small></p></div>', flow=False)
    toc = [("図の読み方", "", 6), ("分類と文献", "", 7)] + [(f'{c["analysis_id"]}　{c["title"]}', ("ユーザー・" if is_user(c) else "") + c["status"], start[c["analysis_id"]]) for c in cases] + [
        ("図版一覧", "", gallery), ("調査上の留保", "", notes), ("番号索引", "", index), ("出典", "", refs)]
    quarter = -(-len(toc) // 4)
    for i, part in enumerate(chunks(toc, quarter)):
        add(f'<h1>目次{"（続き）" if i else ""}</h1><table class="toc"><tbody>'
            + "".join(f'<tr><td><a href="#p{p}">{esc(t)}</a></td><td class="soft">{s}</td><td>{p}</td></tr>' for t, s, p in part) + "</tbody></table>")
    add(f"<h1>図の読み方</h1>{reading_rules()}")
    add(markdown((ARTICLES / "theory.md").read_text(encoding="utf-8")))

    for c in cases:
        a = c["analysis_id"]
        tech, force, column = article(a)
        no = add(f'<div class="head"><h1>{esc(c["title"])}</h1><p>{a}　{esc(org(c))}　{esc(period(c))}</p></div><h2>技術の変化</h2>{markdown(tech)}{markdown(column) if column else ""}')
        assert no == start[a] and no % 2 == 0
        facts = [("事例の種類", f"{USER_LABEL}（参考事例）" if is_user(c) else ""), ("技術の変化", c["change_tech"]), ("用途の変化", c["change_use"]), ("期間", period(c)), ("期間の注", c["period_note"]),
                 ("到達段階", c["stage"]), ("継続状況", f'{c["status"]}（{c["as_of"]}時点）'),
                 ("出典", "、".join(s["source_id"] for s in c["sources"]))]
        dl = "<dl>" + "".join(f"<dt>{k}</dt><dd>{esc(v)}</dd>" for k, v in facts if v) + "</dl>"
        if scored(c):
            rows = ""
            for x in AXES:
                s = c["scores"][x]
                name = f'<td class="{GROUP_OF[x]}">{x}</td>'
                rows += (f'<tr>{name}<td>{s["value"]} {s["level"]}</td><td>{esc(s["rationale"])}</td><td>{"、".join(s["source_ids"])}<br>確信度 {s["confidence"]}</td></tr>'
                         if s["value"] else f'<tr>{name}<td>—</td><td>未評価</td><td></td></tr>')
            basis = f'<h3>六軸の根拠</h3><table class="axis"><tbody>{rows}</tbody></table>'
        else:
            basis = '<h3>六軸の根拠</h3><p class="soft">この事例の六軸はまだ評価していません。値が低いという意味ではありません。</p>'
        add(f'<h2>開発を動かした力</h2><div class="top">{chart(c, "print")}{dl}</div>{markdown(force)}{basis}')

    for i, part in enumerate(chunks(cases, 9)):
        no = add(f'<h1>図版一覧{"（続き）" if i else ""}</h1><div class="grid9">' + "".join(
            f'<div><h3>{esc(c["short_title"])}</h3>{chart(c, "print")}<p>{c["analysis_id"]}　{start[c["analysis_id"]]}ページ<br>{esc(period(c))}</p></div>' for c in part) + "</div>")
        assert no == gallery + i
    assert notes == add(markdown((ARTICLES / "notes.md").read_text(encoding="utf-8")))
    for i, part in enumerate(numbered):
        no = add(f'<h1>番号索引{"（続き）" if i else ""}</h1><table class="idx"><thead><tr><th>分析番号</th><th>原稿番号</th><th>見出し</th><th>ページ</th></tr></thead><tbody>'
            + "".join(f'<tr><td>{a}</td><td>{c["manuscript_id"]}</td><td>{esc(c["title"])}</td><td>{start[a]}</td></tr>' for a, c in part) + "</tbody></table>")
        assert no == index + i
    for i, part in enumerate(items):
        add(f'<h1>技術開発マップの項目との対応{"（続き）" if i else ""}</h1><table class="idx"><tbody>'
            + "".join(f'<tr><td>{k}　{esc(v["label"])}</td><td>{"、".join(v["ids"])}</td></tr>' for k, v in part) + "</tbody></table>")
    for i, part in enumerate(chunks(list(D["sources"].values()), 22)):
        no = add(f'<h1>出典{"（続き）" if i else ""}</h1><ul class="refs">' + "".join(
            f'<li><b>{s["source_id"]}</b>{esc(s["title"])}　{esc("、".join(x for x in (s["publisher"], s["date"], s["location"]) if x))}（{s["analysis_id"]}）<br><a href="{esc(s["url"])}">{esc(s["url"])}</a></li>' for s in part) + "</ul>")
        assert no == refs + i
    body = "".join(p.replace('<section class', f'<section id="p{i}" class', 1) for i, p in enumerate(pages, 1))
    css = (TEMPLATES / "book.css").read_text(encoding="utf-8")
    return f'<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><title>技術創出事例分析 通読版</title><style>{css}</style></head><body>{body}</body></html>', len(pages)


def build():
    from playwright.sync_api import sync_playwright
    if problems := validate.check():
        sys.exit("\n".join(problems))
    text, count = html_book(load())
    tmp = ROOT / "build" / "book.html"
    tmp.parent.mkdir(exist_ok=True)
    tmp.write_text(text, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.emulate_media(media="print")
        pg.goto(tmp.as_uri())
        pg.evaluate("document.fonts.ready")
        fit = pg.evaluate(FIT, 8.2)
        if bad := [f["page"] for f in fit if f["over"]]:
            sys.exit(f"本文がページに収まらない: {', '.join(bad)}ページ")
        pg.pdf(path=str(DOCS / "book.pdf"), prefer_css_page_size=True, print_background=True, outline=True, tagged=True)
        b.close()
    print(f"docs/book.pdf {count}ページ（最小文字 {min(f['size'] for f in fit)}pt）")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build()
