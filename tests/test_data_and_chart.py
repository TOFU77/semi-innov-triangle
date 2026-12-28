"""python -m unittest discover tests"""
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_web
import validate
from common import AXES, DATA, inline, load, values
from render_chart import chart, point, svg

EXPECTED = {   # 試作三例の値（標準と言及なし＝3 の基準）。順は AXES
    "I0001": ([5, 4, 3, 3, 5, 4], 6), "I0003": ([3, 3, 3, 4, 5, 5], 7), "I0012": ([3, 5, 3, 3, 3, 3], 3)}


class Ledger(unittest.TestCase):
    def broken(self, name, old, new):
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(DATA, d, dirs_exist_ok=True)
            p = Path(d) / name
            text = p.read_text(encoding="utf-8")
            self.assertIn(old, text)
            p.write_text(text.replace(old, new, 1), encoding="utf-8")
            return "\n".join(validate.check(d))

    def test_current_ledger_is_valid(self):
        self.assertEqual(validate.check(), [])

    def test_prototype_values(self):
        cases = load()["cases"]
        for a, (v, years) in EXPECTED.items():
            self.assertEqual([values(cases[a])[x] for x in AXES], v)
            self.assertEqual(cases[a]["years"], years)

    def test_detects_problems(self):
        self.assertIn("値は1〜5", self.broken("scores.csv", "I0001,新技術着想,5", "I0001,新技術着想,6"))
        self.assertIn("出典 S9999 が無い", self.broken("scores.csv", "S0001;S0003", "S9999"))
        self.assertIn("言及なしの軸の値は3", self.broken("scores.csv", ",3,言及なし", ",2,言及なし"))
        self.assertIn("2 回ある", self.broken("cases.csv", "I0002,", "I0001,"))
        self.assertIn("台帳に無い事例", self.broken("relations.csv", "I0011,", "I0999,"))


class Chart(unittest.TestCase):
    full = dict(zip(AXES, [5, 5, 3, 4, 5, 5]))

    def test_axis_positions(self):
        self.assertTrue(point("新技術着想", 5)[0] < 0 > point("新技術着想", 5)[1])
        self.assertTrue(point("実用牽引", 5)[0] > 0 > point("実用牽引", 5)[1])
        self.assertTrue(point("組織動員", 5)[0] > 0 and abs(point("組織動員", 5)[1]) < 1e-9)
        self.assertTrue(point("計数管理", 5)[0] > 0 < point("計数管理", 5)[1])
        self.assertTrue(point("順次解決", 5)[0] < 0 < point("順次解決", 5)[1])
        self.assertTrue(point("関係者協力", 5)[0] < 0 and abs(point("関係者協力", 5)[1]) < 1e-9)

    def test_missing_axis_holds_its_triangle(self):
        s = svg(self.full | {"計数管理": None}, "6年", "x")
        self.assertEqual(re.findall(r'data-group="(\w+)"', s), ["Art", "Craft"])
        self.assertEqual(s.count('class="link"'), 2)
        self.assertEqual(s.count('class="value"'), 5)

    def test_unmentioned_axis_is_hollow(self):
        s = svg(self.full | {"計数管理": 3}, "6年", "x", "print", hollow={"計数管理"})
        self.assertEqual(re.findall(r'data-axis="(\w+)"[^>]*fill="#ffffff"', s), ["計数管理"])
        self.assertIn("計数管理 3（言及なし）", s)

    def test_themes_share_coordinates(self):
        c = load()["cases"]["I0003"]
        xy = lambda s: re.findall(r' cx="([^"]+)" cy="([^"]+)" r="(?:9|11)\.5"', s) + re.findall(r'class="area"[^>]*? (d)="([^"]+)"', s)
        self.assertEqual(len(xy(chart(c, "screen"))), 9)
        self.assertEqual(xy(chart(c, "screen")), xy(chart(c, "print")))

    def icons(self, s):
        """軸名 → 絵柄のファイル、中心のx・y、一辺"""
        out = {}
        for a, href, *box in re.findall(r'data-axis="(\w+)">.*?<image href="([^"]+)" x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)"', s):
            x, y, w, h = map(float, box)
            self.assertEqual(w, h)
            out[a] = (href, x + w / 2, y + h / 2, w)
        return out

    def test_icon_size_and_position(self):
        for small in (False, True):
            for v, px in {1: 12, 2: 17, 3: 22, 4: 27, 5: 32}.items():
                s = svg(dict.fromkeys(AXES, v), "6年", "x", small=small)
                width = float(re.search(r'viewBox="\S+ \S+ (\S+) ', s)[1])
                scale = float(re.search(r'scale\(([\d.]+)\)', s)[1]) if small else 1
                found = self.icons(s)
                self.assertEqual(sorted(found), sorted(AXES))
                for a, (_, x, y, side) in found.items():
                    self.assertAlmostEqual(side * scale * 440 / width, px, delta=0.1)
                    self.assertAlmostEqual(x, point(a, v)[0], delta=0.11)
                    self.assertAlmostEqual(y, point(a, v)[1], delta=0.11)

    def test_icon_files(self):
        names = {"新技術着想": "01-invention", "実用牽引": "02-application", "順次解決": "03-problem-solving",
                 "関係者協力": "04-cooperation", "組織動員": "05-organization", "計数管理": "06-metrics"}
        for base in ("", "../", "https://example.com/site/"):
            for a, (href, *_) in self.icons(svg(self.full, "6年", "x", base=base)).items():
                self.assertEqual(href, f"{base}assets/axes/{names[a]}.png")
        for name in names.values():
            self.assertTrue((build_web.ROOT / f"assets/axes/{name}.png").is_file())

    def test_icons_skip_hollow_missing_and_print(self):
        s = svg(self.full | {"組織動員": 3, "計数管理": None}, "6年", "x", hollow={"組織動員"})
        self.assertEqual(sorted(self.icons(s)), sorted(set(AXES) - {"組織動員", "計数管理"}))
        self.assertIn('<circle class="value" data-axis="組織動員"', s)
        self.assertNotIn("<image", svg(self.full, "6年", "x", "print"))

    def test_published_icon_paths(self):
        docs = build_web.DOCS
        for page in [docs / "index.html", docs / "guide/index.html", *docs.glob("I*/index.html")]:
            for href in set(re.findall(r'<image href="([^"]+)"', page.read_text(encoding="utf-8"))):
                self.assertTrue((page.parent / href).is_file(), f"{page}: {href}")
        site = load()["apps"]["site"]
        for f in docs.glob("embed/*.json"):
            for href in set(re.findall(r'<image href=\\"([^"\\]+)', f.read_text(encoding="utf-8"))):
                self.assertTrue(href.startswith(site) and (docs / href.removeprefix(site)).is_file(), href)

    def test_doi_with_parentheses(self):
        self.assertIn('href="https://doi.org/10.1016/0048-7333(85)90021-6"', inline("[原著](https://doi.org/10.1016/0048-7333(85)90021-6)"))


class StrategyTeam(unittest.TestCase):
    page = (build_web.DOCS / "strategy-team/index.html")

    def test_every_origin_has_five_cases(self):
        S = json.loads((DATA / "strategy_team.json").read_text(encoding="utf-8"))
        for m in ("Needs", "Seeds", "Vision", "Team"):
            self.assertEqual(len({s["case"] for s in S["scenes"] if s["mode"] == m}), 5, m)

    def test_detects_problems(self):
        S = {"cases": {"I0001": {}}, "scenes": [{"mode": "Needs", "step": 17, "case": "I9999", "phase": "x", "story": "x"}]}
        e = "\n".join(validate.strategy(S, {"I0001"}))
        for w in ("工程番号が不明", "台帳に無い事例 I9999", "そろわない I0001"):
            self.assertIn(w, e)

    def test_guide(self):
        G = json.loads((DATA / "strategy_guide.json").read_text(encoding="utf-8"))
        self.assertEqual((set(G), len(G["phases"])), ({"phases", "terms"}, 7))
        self.assertTrue(all(a and b for v in G["terms"].values() for a, b in v))

    def test_page_carries_current_abstracts(self):
        s, D = self.page.read_text(encoding="utf-8"), load()
        for a in json.loads((DATA / "strategy_team.json").read_text(encoding="utf-8"))["cases"]:
            self.assertIn(D["cases"][a]["summary"], s)
        self.assertNotIn("{{", s.split("srcdoc")[0])

    def test_private_sketch(self):
        """私的な想定図と断り、公的機関の実名を出さない（取材記事の URL は除く）。"""
        s = self.page.read_text(encoding="utf-8")
        self.assertGreater(s.count("私的な想定図"), 5)
        for w in ("NEDO", "経産省", "コンピタンス", "職務"):
            self.assertNotIn(w, s)


class Pane(unittest.TestCase):
    def test_index_lists_every_case_once(self):
        D = load()
        c = D["cases"]["I0046"]
        s = build_web.pane(D, "../", c)
        self.assertEqual(sorted(re.findall(r'<li data-id="(I\d+)"', s)), sorted(D["cases"]))
        self.assertEqual(s.count("<details open>"), 1)
        self.assertIn('href="../I0046/" data-keep="I0046" aria-current=page', s)


if __name__ == "__main__":
    unittest.main()
