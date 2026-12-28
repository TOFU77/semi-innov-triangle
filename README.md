# 技術創出事例分析（semi-innov-triangle）

半導体の開発事例（と、参考として半導体ユーザーの事例）を、六軸・三つの三角形の図で読み比べるサイトです。[技術開発マップ](https://github.com/TOFU77/semi-tech-dashboard-draft)の事例ポップアップにも図を渡します。

公開先（GitHub Pages、`main` の `docs/`）：https://tofu77.github.io/semi-innov-triangle/

## URL

| パス | 用途 |
|---|---|
| `/` | 全事例の一覧。絞り込み、並べ替え、2〜4件の比較 |
| `/?core=新技術着想&weak=関係者協力&status=撤退` | 左ペインの類型検索を再現（`core` は値が5、`weak` は1か2の軸。`field`、`kind=user`（半導体ユーザー）、`q` なども可） |
| `/?compare=I0001,I0011` | 選んだ事例の比較を再現 |
| `/?case=C16&focus=I0001` | 本編 C16 の関連図を強調（`focus` は見ていた図） |
| `/I0001/`、`/I0001/?case=C16` | 個別解説。`case` があれば本編の項目へ戻るリンクを出す |
| `/guide/` | 図の読み方、分類と文献、調査上の留保 |
| `/book.pdf` | 通読版（A4縦、一件を見開き二ページ） |
| `/data/` | 研究・分析用データの案内。`cases`・`scores`・`sources`・`crosswalk` の JSON と CSV、`manifest.json` |
| `/strategy-team/` | 戦略共創室のプロジェクト組成と公的研究開発の事務フロー。個人が描いた私的な想定図で、実在する組織の手順ではない。工程ごとに事例の場面と抄録が開く |
| `/sitemap.xml` | 検索エンジン向けの頁の一覧 |
| `/embed/technology.json` | 本編のポップアップが読む図と対応表 |
| `/embed/valuechain.json` | EPRVALCHNview の右パネルが読む図と対応表 |

## 作り直し

```
python scripts/validate.py --dashboard ../semi-tech-dashboard-draft --valuechain ../EPRVALCHNview   # 検査（連携先の番号・見出しとも照合）
python scripts/build_web.py     # 一覧、個別解説、embed、配布用データ
python scripts/build_pdf.py     # 通読版PDF（playwright と Chromium が必要）
python -m unittest discover tests
python -m http.server 8765 -d docs   # 手元で見る
```

PDF 以外は Python 3.11 以上の標準ライブラリだけで動きます。`docs/` は生成物なので直接編集しません。

## 原稿と台帳

| 場所 | 内容 |
|---|---|
| `data/cases.csv` | 番号、題名、企業、分野、起点と終点、到達段階、継続状況、基準日、掲載順、要約 |
| `data/scores.csv` | 事例と軸ごとに、値、根拠、出典番号、確信度、暫定フラグ |
| `data/relations.csv` | 連携先の項目との対応。`app_id` は `technology`（本編の C番号）か `valuechain`（EPRVALCHNview の転換点 E番号）。`primary`（最初に表示）か `related` |
| `data/sources.csv` | 出典。`date` は資料か URL から分かるものだけ |
| `data/strategy_team.json` | 戦略共創室の工程と事例の対応。起点（Needs・Seeds・Vision・Team）と工程番号ごとに一場面。抄録と図は台帳から入るので書かない。頁の本体は `templates/strategy-team/` |
| `data/strategy_guide.json` | 「概要と用語」に出す、事務フローの時期の説明と用語。仕事の進め方の助言は載せない |
| `data/apps.json` | 公開URLと連携先 |
| `assets/` | マスコットとファビコン。EPRVALCHNview と同じ画像 |
| `assets/axes/` | 図の点に使う軸ごとの絵柄（32×32px の透過PNG）。HTML と embed は画像を参照するだけなので、同じファイル名で差し替えるなら `docs/assets/axes/` へのコピーで済み、HTML は変わらない。値ごとの大きさは `scripts/render_chart.py` の `ICON_PX` で、変えたら `build_web.py` で全頁を作り直す |
| `articles/I0001.md` ほか | 記事。「## 技術の変化」「## 開発を動かした力」の二部と、引用記法のコラム |

- 番号は登録順。年代の古い事例を足すときも次の空き番号を使い、欠番は再利用しない。並び順は `display_order` で変える。
- 六軸は 新技術着想・実用牽引（Art）、組織動員・計数管理（Science）、順次解決・関係者協力（Craft）。値は軸名で割り当てる。
- 値は 1＝欠如（欠けたことが中断や撤退の主因）、2＝不足（弱さが開発の妨げ）、3＝標準、4＝重要、5＝中核（一事例に二軸まで）。1と2は資料で示せる場合だけ付け、止まったという結果から逆算しない。
- 資料に言及のない軸は値を3とし、根拠欄を「言及なし。」で始める。図では絵柄を使わず、白抜きの丸になる。
- 肝心の資料を読めていない軸は値を空欄にする。図はその三角形を塗らず、平均も出さない。
- 値を入れる軸には、根拠、出典番号、確信度（高・中・低）、暫定（1）か確定（0）かを必ず付ける。
- 編集用 Drive のリンクは出典に使わない（検査で止まる）。

## 研究・分析用データ

`docs/data/` は外部の人が保存して使うためのもので、画面連携用の `docs/embed/` とは別に作ります。

- 公開する列は `scripts/open_data.py` の `tables()` に挙げた分だけです。台帳に列を足しても、ここに書くまで公開されません。
- 六軸の `assessment` は、`evaluated`（評価した）、`not_mentioned`（資料に言及がなく3に置いた）、`not_evaluated`（未評価。値は null）を区別します。
- 三つのアプリをまたぐ対応表（`crosswalk`）は、正本の `relations.csv` があるこのリポジトリで配布します。[EPRVALCHNview](https://tofu77.github.io/EPRVALCHNview/data/) と[技術開発マップ](https://tofu77.github.io/semi-tech-dashboard-draft/data/)は、それぞれのデータを自分のリポジトリから配布します。
- `scripts/open_data_core.py` は三つのリポジトリで同じ内容です。直すときは三つとも直します。

## 本編・EPRVALCHNview との連携

EPRVALCHNview は、ブロックを選んだときに `embed/valuechain.json` を読み、右パネルの説明の下（「この年代の動き」の直後）に図を出します。形と扱いは下の本編用と同じです。

本編は、事例ポップアップを開いたときに `embed/technology.json` を読み、対応する図をノベライズへのリンクの下に表示します。対応や評価を変えたときは、このリポジトリを更新するだけで本編にも反映されます。JSON が読めないとき、対応がないときは、本編は元の記事だけを表示します。JSON の形を変えるときは `schema` の番号を上げ、本編側も合わせて直してください。

---

© 2026 福田徹 · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.ja)（[LICENSE](LICENSE)）
オリジナルの解説・図表・データに適用（第三者の権利を除く）。プログラム（`scripts/`・`templates/`・`tests/`）は対象外。
企業名・製品名は各社の商標です。
