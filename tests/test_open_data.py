"""配布用データの検査。先に python scripts/build_web.py で docs/ を作っておく。"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import open_data
from common import AXES, DOCS, load, read_csv
from open_data_core import inspect

SITE = "https://tofu77.github.io/semi-innov-triangle/"


class OpenData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.err, cls.t = inspect(DOCS, SITE)

    def test_files_agree(self):
        self.assertEqual(self.err, [])

    def test_counts_and_ids_match_ledger(self):
        for name, ledger, key in (("cases", "cases", ("analysis_id",)), ("scores", "scores", ("analysis_id", "axis")),
                                  ("sources", "sources", ("source_id",)), ("crosswalk", "relations", ("app_id", "case_id", "analysis_id"))):
            ids = lambda rows: sorted(tuple(r[k] for k in key) for r in rows)
            self.assertEqual(ids(self.t[name]), ids(read_csv(f"{ledger}.csv")), name)

    def test_three_states_of_three(self):
        ledger = {(s["analysis_id"], s["axis"]): s for s in read_csv("scores.csv")}
        for s in self.t["scores"]:
            raw = ledger[s["analysis_id"], s["axis"]]
            want = "not_evaluated" if not raw["value"] else "not_mentioned" if raw["rationale"].startswith("言及なし") else "evaluated"
            self.assertEqual(s["assessment"], want)
            self.assertEqual(s["value"], int(raw["value"]) if raw["value"] else None)
            if want == "not_mentioned":
                self.assertEqual(s["value"], 3)

    def test_unrated_axis_becomes_null(self):   # いまの台帳に未評価はないため、一つ空にして確かめる
        D = load()
        D["cases"]["I0001"]["scores"][AXES[0]].update(value=None, unmentioned=False, rationale="", confidence="", source_ids=[])
        s = open_data.tables(D)[1]["rows"][0]
        self.assertEqual((s["value"], s["assessment"], s["rationale"]), (None, "not_evaluated", None))

    def test_references_resolve(self):
        cases, src = {c["analysis_id"] for c in self.t["cases"]}, {s["source_id"] for s in self.t["sources"]}
        self.assertLessEqual({x for s in self.t["scores"] for x in s["source_ids"]}, src)
        for name in ("scores", "sources", "crosswalk"):
            self.assertLessEqual({r["analysis_id"] for r in self.t[name]}, cases)

    def test_sony_example(self):
        got = {(r["case_id"], r["case_url"], r["relation"]) for r in self.t["crosswalk"] if r["analysis_id"] == "I0001"}
        self.assertEqual(got, {("C16", "https://tofu77.github.io/semi-tech-dashboard-draft/#case=C16", "primary"),
                               ("E062", "https://tofu77.github.io/EPRVALCHNview/?event=E062", "primary")})

    def test_unlisted_columns_stay_private(self):
        text = "".join(p.read_text(encoding="utf-8") for p in (DOCS / "data").glob("*.json"))
        for k in ("manuscript_id", "display_order", "image_terms"):
            self.assertNotIn(k, text)

    def test_reachable_by_plain_links(self):
        """トップから通常のリンクだけで、記事、出典、データ案内へ届く。"""
        hrefs = lambda p: set(re.findall(r'<a [^>]*?href="([^"]+)"', re.sub(r"<script.*?</script>", "", (DOCS / p).read_text(encoding="utf-8"), flags=re.S)))
        self.assertLessEqual({"I0001/", "./data/"}, hrefs("index.html"))
        self.assertLessEqual({"scores.json", "scores.csv", "crosswalk.json", "manifest.json"}, hrefs("data/index.html"))
        page = (DOCS / "I0001/index.html").read_text(encoding="utf-8")
        for x in (s["url"] for s in self.t["sources"] if s["analysis_id"] == "I0001"):
            self.assertIn(x, hrefs("I0001/index.html"))
        self.assertIn(f'<link rel="canonical" href="{SITE}I0001/">', page)
        for s in self.t["scores"][:6]:
            self.assertIn(s["rationale"], page)

    def test_embed_is_untouched(self):
        for app in ("technology", "valuechain"):
            d = json.loads((DOCS / f"embed/{app}.json").read_text(encoding="utf-8"))
            self.assertEqual((d["schema"], sorted(d)), (1, ["cases", "links", "schema", "site"]))


if __name__ == "__main__":
    unittest.main()
