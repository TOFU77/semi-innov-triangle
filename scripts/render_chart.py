"""三つの三角形の図。画面用と印刷用の SVG を同じ座標で描く。

配置の基準は「三角形比較・改訂版」。原点と同色の二頂点を結んで塗り、
新技術着想と関係者協力、順次解決と計数管理、組織動員と実用牽引の間にだけ点線を引く。
資料に言及のない軸は標準と同じ3に置き、頂点を白抜きの丸にして区別する。
値の無い軸は点を打たず、その三角形の塗りと、その軸につながる点線を保留する。
画面用の点は軸ごとの絵柄（assets/axes/）で、値が高いほど大きい。画像は埋め込まず参照する。
印刷用の点は従来の丸のまま。
"""
import sys
from math import cos, hypot, radians, sin

from common import AXES, GROUPS, USER_LABEL, center, esc, is_user, load, unmentioned, values

UNIT = 44.8   # 寄与1段階あたりの長さ
HUB = 42      # 中央の円の半径
ANGLE = {"新技術着想": 120, "実用牽引": 60, "組織動員": 0, "計数管理": -60, "順次解決": -120, "関係者協力": 180}
LABEL = {"新技術着想": (-134, -236, "middle"), "実用牽引": (134, -236, "middle"), "組織動員": (246, 12, "start"),
         "計数管理": (134, 262, "middle"), "順次解決": (-134, 262, "middle"), "関係者協力": (-246, 12, "end")}
# 本編ポップアップ用の小型版。文字の大きさはそのままに、図だけを縮める。
# 幅222pxで表示すると、軸名が本編の本文と同じ13.5pxになる（36.5 × 222 / 600）。
SMALL = 0.72
# 画面用の絵柄。ファイルの番号は軸の並び順と違うので、軸名で結び付ける
ICONS = {"新技術着想": "01-invention.png", "実用牽引": "02-application.png", "順次解決": "03-problem-solving.png",
         "関係者協力": "04-cooperation.png", "組織動員": "05-organization.png", "計数管理": "06-metrics.png"}
ICON_PX = {1: 12, 2: 17, 3: 22, 4: 27, 5: 32}   # 図を幅440pxで表示したときの一辺
SMALL_LABEL = {"新技術着想": (-10, -169, "end"), "実用牽引": (10, -169, "start"), "組織動員": (188, 12, "start"),
               "計数管理": (10, 196, "start"), "順次解決": (-10, 196, "end"), "関係者協力": (-188, 12, "end")}
# 5点の絵柄と重ならないよう、画面用は左右の軸名を外へずらす
SCREEN_LABEL = LABEL | {"組織動員": (256, 12, "start"), "関係者協力": (-256, 12, "end")}
DOTTED = [("新技術着想", "関係者協力"), ("順次解決", "計数管理"), ("組織動員", "実用牽引")]
# 左右のラベルは図の幅を保つため二行に分ける
TWO_LINES = {"組織動員": ("組織", "動員"), "関係者協力": ("関係者", "協力")}
GROUP_OF = {a: g for g, pair in GROUPS.items() for a in pair}

THEMES = {
    "screen": {"Art": ("#ff9a5c", "#7c4a2b"), "Craft": ("#62c4aa", "#2c5a4e"), "Science": ("#9db4f2", "#40507f"),
               "dot": "#b3a899", "hub": "#f3ede3", "hub_text": "#1e1610", "ground": "#1e1610", "edge": {}},
    # 印刷では外側の辺の線種も変え、白黒でも三領域を区別できるようにする
    "print": {"Art": ("#b8530f", "#f6c48d"), "Craft": ("#087a6a", "#91d7c6"), "Science": ("#3a5db0", "#b0c4f5"),
              "dot": "#6d7c84", "hub": "#152f3c", "hub_text": "#ffffff", "ground": "#ffffff",
              "edge": {"Craft": "16 6", "Science": "16 5 3 5"}},
}


def point(axis, value):
    a = radians(ANGLE[axis])
    return value * UNIT * cos(a), -value * UNIT * sin(a)


def svg(vals, mid, title, theme="screen", small=False, hollow=(), user=False, base=""):
    """base は assets/ のある場所。別のサイトに埋め込む図では公開URLを渡す。"""
    t, out = THEMES[theme], []
    left, top, width, height = (-300, -206, 600, 416) if small else (-352, -276, 704, 552) if theme == "print" else (-364, -276, 728, 552)
    labels = SMALL_LABEL if small else LABEL if theme == "print" else SCREEN_LABEL
    n = lambda v: f"{v:.1f}".rstrip("0").rstrip(".").replace("-0", "0") if abs(v) < 0.05 else f"{v:.1f}"

    def line(p, q, color, width, extra=""):
        out.append(f'<path d="M{n(p[0])} {n(p[1])}L{n(q[0])} {n(q[1])}" stroke="{color}" stroke-width="{width}" fill="none"{extra}/>')

    def dot(p, r, color, extra=""):
        out.append(f'<circle cx="{n(p[0])}" cy="{n(p[1])}" r="{r}" fill="{color}"{extra}/>')

    for g, (a, b) in GROUPS.items():
        if vals[a] and vals[b]:
            p, q = point(a, vals[a]), point(b, vals[b])
            out.append(f'<path class="area" data-group="{g}" d="M0 0L{n(p[0])} {n(p[1])}L{n(q[0])} {n(q[1])}Z" fill="{t[g][1]}"/>')
            dash = t["edge"].get(g)
            line(p, q, t[g][0], 4, f' stroke-dasharray="{dash}"' if dash else "")
    for a, b in DOTTED:
        if vals[a] and vals[b]:
            p, q = point(a, vals[a]), point(b, vals[b])
            d = hypot(q[0] - p[0], q[1] - p[1])
            k = 17 / d
            line((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k), (q[0] - (q[0] - p[0]) * k, q[1] - (q[1] - p[1]) * k),
                 t["dot"], 5.5, ' class="link" stroke-linecap="round" stroke-dasharray="0 15"')
    for a in AXES:
        color, v = t[GROUP_OF[a]][0], vals[a]
        if v:
            for i in range(v):   # 目盛りで切れる太線
                line(point(a, i + 0.15), point(a, i + 0.85), color, 6)
            if v < 5:
                line(point(a, v), point(a, 5), color, 2.5)
                for i in range(v + 1, 6):
                    dot(point(a, i), 5.5, color)
        else:
            line(point(a, 1), point(a, 5), color, 2.5, ' opacity=".5"')
            for i in range(1, 6):
                dot(point(a, i), 4, color, ' opacity=".5"')
    dot((0, 0), 48 if small else HUB, t["hub"])
    for a in AXES:
        if vals[a]:
            x, y = point(a, vals[a])
            color = t[GROUP_OF[a]][0]
            mark, at = f'class="value" data-axis="{a}"', f'cx="{n(x)}" cy="{n(y)}"'
            if a in hollow:
                out.append(f'<circle {mark} {at} r="9.5" fill="{t["ground"]}" stroke="{color}" stroke-width="4"/>')
            elif theme == "print":
                out.append(f'<circle {mark} {at} r="11.5" fill="{color}"/>')
            else:   # 画像を読めないときは、隠してある従来の丸に戻す
                side = ICON_PX[vals[a]] * width / 440 / (SMALL if small else 1)   # 小型版は後で全体を縮める分を戻す
                out.append(f'<g {mark}><circle {at} r="11.5" fill="{color}" display="none"/>'
                           f'<image href="{esc(base)}assets/axes/{ICONS[a]}" x="{x - side / 2:.1f}" y="{y - side / 2:.1f}" width="{side:.1f}" height="{side:.1f}" '
                           f'onerror="this.previousSibling.removeAttribute(\'display\');this.remove()"/></g>')
    if small:
        out = [f'<g transform="scale({SMALL})">', *out, "</g>"]
    out.append(f'<text x="0" y="11" text-anchor="middle" font-size="{28 if small else 31}" fill="{t["hub_text"]}">{esc(mid)}</text>')
    for a in AXES:
        x, y, anchor = labels[a]
        upper, lower = TWO_LINES.get(a, ("", a))
        body = f"{lower} {vals[a] or '–'}"
        if upper:
            body = f'<tspan x="{x}" y="{y - 21}">{upper}</tspan><tspan x="{x}" y="{y + 21}">{body}</tspan>'
        out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{36.5 if small else 35}" fill="{t[GROUP_OF[a]][0]}">{body}</text>')
    if user:   # 参考事例の印。左上の、軸名と図形のどちらにも掛からない場所に置く
        x, y, w, h, size = (-286, -146, 128, 80, 28) if small else (-350, -204, 142, 90, 31)
        out.append(f'<g class="user"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{t["hub"]}"/>'
                   f'<text text-anchor="middle" font-size="{size}" fill="{t["hub_text"]}"><tspan x="{x + w // 2}" y="{y + h // 2 - 7}">半導体</tspan>'
                   f'<tspan x="{x + w // 2}" y="{y + h // 2 + size - 3}">ユーザー</tspan></text></g>')
    said = "、".join(f"{a} {vals[a] or '未評価'}{'（言及なし）' if a in hollow else ''}" for a in AXES)
    label = esc(f"{title}。{f'参考事例（{USER_LABEL}）。' if user else ''}{said}。期間 {'未確認' if mid == '—' else mid}")
    return (f'<svg class="tri" xmlns="http://www.w3.org/2000/svg" viewBox="{left} {top} {width} {height}" role="img" aria-label="{label}" '
            f'font-family="\'Noto Sans JP\',\'Hiragino Sans\',\'Yu Gothic UI\',Meiryo,sans-serif" font-weight="400">{"".join(out)}</svg>')


def chart(case, theme="screen", small=False, base=""):
    return svg(values(case), center(case), case["short_title"], theme, small, unmentioned(case), is_user(case), base)


if __name__ == "__main__":   # 例: python scripts/render_chart.py I0001 print > I0001.svg
    sys.stdout.reconfigure(encoding="utf-8")
    print(chart(load()["cases"][sys.argv[1]], sys.argv[2] if len(sys.argv) > 2 else "screen"))
