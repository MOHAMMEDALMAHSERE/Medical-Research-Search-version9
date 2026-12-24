import unittest
from unittest.mock import patch
from app import app, engine, cases, averages
from evaluate import metrics
from engine import Engine, build_positions, positional, reformulate


class PhaseTwo(unittest.TestCase):
    def test_phrase(self):
        rows = engine.search("Exact phrase", '"immune response"')[0]
        self.assertEqual(len(rows), 29)
        self.assertIn("0iowpdrz", [r["document_id"] for r in rows])
        self.assertFalse(engine.search("Exact phrase", '"covid vaccine"')[0])

    def test_distance(self):
        self.assertEqual(len(engine.search("Proximity", "covid NEAR/3 vaccine")[0]), 2)
        self.assertFalse(engine.search("Proximity", "covid NEAR/1 vaccine")[0])

    def test_validation(self):
        for mode, q in [
            ("Boolean", ""),
            ("Exact phrase", '"open'),
            ("Exact phrase", '""'),
            ("Proximity", "x NEAR/0 y"),
            ("Proximity", "x NEAR/t y"),
        ]:
            with self.assertRaises(ValueError):
                engine.search(mode, q)

    def test_positions(self):
        idx = build_positions([dict(document_id="A", title="a b", text="c and d c d")])
        self.assertEqual(idx["c"]["A"], [3, 6])
        self.assertFalse(positional(idx, ["b", "c"])[1])
        self.assertEqual(positional(idx, ["c", "d"])[1], {"A": [6, 7]})
        self.assertFalse(positional(idx, ["d", "d"], 1)[1])

    def test_persistence(self):
        with patch("engine.build_positions", side_effect=AssertionError):
            self.assertEqual(engine.trace, Engine().trace)
        self.assertTrue(engine.stats2["lossless"])
        self.assertEqual(engine.stats2["before"], engine.stats2["after"])

    def test_metrics(self):
        p, r, f = metrics(["a"], {"a", "b"})
        self.assertEqual((p, r), (0.2, 0.5))
        self.assertAlmostEqual(f, 2 / 7)
        self.assertEqual(metrics([], {"a"}), [0, 0, 0])
        self.assertEqual(metrics(list("abcdef"), {"f"}), [0, 0, 0])

    def test_cases(self):
        self.assertEqual([len(c["relevant"]) for c in cases], [8, 8, 11, 9, 8])
        self.assertAlmostEqual(averages[0][0], 0.28)
        self.assertAlmostEqual(averages[1][0], 0.28)
        for c in cases:
            self.assertTrue(c["added"])
            self.assertTrue(c["runs"][1]["query"].startswith(c["text"]))

    def test_controlled(self):
        self.assertEqual(reformulate("transmission spread")[1], [])
        self.assertEqual(reformulate("transmission")[1], ["spread"])

    def test_topic_explanations(self):
        client = app.test_client()
        for case in cases:
            html = client.get("/evaluation?version=v2&topic=" + case["qid"]).get_data(
                as_text=True
            )
            self.assertIn(case["explanation"], html)
            for run in case["runs"]:
                for doc in run["ids"]:
                    self.assertEqual(
                        doc in case["explanation"], case["grades"].get(doc, 0) > 0
                    )
        self.assertIn(
            "04esvfhp stayed at rank 3.",
            client.get("/evaluation?version=v2&topic=38").get_data(as_text=True),
        )

    def test_weight_equivalence(self):
        from engine import weighted_search

        for case in cases:
            q = case["text"]
            for weight in [0, 1]:
                docs, revised, *_ = weighted_search(engine.ranker, q, 5, weight)
                reference = engine.ranker.search(revised if weight else q, 5)
                self.assertEqual(
                    [d["document_id"] for d in docs],
                    [d["document_id"] for d in reference],
                )
                for a, b in zip(docs, reference):
                    self.assertAlmostEqual(a["score"], b["score"])

    def test_skip_reasons(self):
        from engine import expansion_plan

        vocab = engine.ranker.vectorizer.vocabulary_
        self.assertIn(
            "stemming", expansion_plan("covid vaccine immune response", vocab)[2][0]
        )
        self.assertIn("outside", expansion_plan("cytokine storm", vocab)[2][0])

    def test_live_lab(self):
        c = app.test_client()
        for phrase, n in [
            ("immune response", 29),
            ("covid vaccine", 0),
            ("covid", 301),
        ]:
            page = c.get("/index", query_string={"phrase": phrase}).get_data(
                as_text=True
            )
            self.assertIn(f"{n} matches · identical after reload", page)
        self.assertIn(b"No searchable terms", c.get("/index?terms=the").data)

    def test_context(self):
        c = app.test_client()
        html = c.get(
            "/", query_string={"mode": "Exact phrase", "q": '"immune response"'}
        ).get_data(as_text=True)
        self.assertIn("<mark>immune</mark> <mark>response</mark>", html.lower())
        self.assertNotIn(
            "<script>alert", c.get("/?q=<script>alert").get_data(as_text=True)
        )

    def test_frozen(self):
        from evaluate import read

        old = read("v1_results.csv")
        for case in cases:
            source = next(
                r for r in old if r["qid"] == case["qid"] and r["run"] == "Original"
            )
            self.assertEqual(source["top_five_ids"].split(), case["runs"][0]["ids"])
            self.assertEqual(case["runs"][0]["scores"], case["runs"][1]["scores"])

    def test_web(self):
        client = app.test_client()
        for path in [
            "/",
            "/index",
            "/evaluation",
            "/?q=virus",
            "/?mode=Boolean&q=covid+AND+vaccine",
        ]:
            self.assertEqual(client.get(path).status_code, 200)
        self.assertIn(
            b"21 results", client.get("/?mode=Boolean&q=covid+AND+vaccine").data
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
