"""python -m unittest discover tests"""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import validate
from common import AXES, DATA, inline, load, values
from render_chart import chart, point, svg

EXPECTED = {   # 提言「試作三例の照合値」。順は AXES
    "I0001": ([5, 5, 3, 4, 5, 5], 6), "I0003": ([4, 3, 5, 5, 5, 5], 7), "I0012": ([4, 5, 4, 5, 4, 4], 3)}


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
        self.assertIn("出典 S9999 が無い", self.broken("scores.csv", "S0002;S0003", "S9999"))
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

    def test_themes_share_coordinates(self):
        c = load()["cases"]["I0003"]
        xy = lambda s: re.findall(r'class="(?:area|value)"[^>]*?(?: d="([^"]+)"| cx="([^"]+)" cy="([^"]+)")', s)
        self.assertEqual(xy(chart(c, "screen")), xy(chart(c, "print")))

    def test_doi_with_parentheses(self):
        self.assertIn('href="https://doi.org/10.1016/0048-7333(85)90021-6"', inline("[原著](https://doi.org/10.1016/0048-7333(85)90021-6)"))


if __name__ == "__main__":
    unittest.main()
