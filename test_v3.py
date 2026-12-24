"""Separate V3 checks, using only the bundled collection and judgments."""

import unittest
from app import app, engine, third, third_means, extra_experiment
from feedback import feedback, preprocess
from evaluate import read


class FeedbackTests(unittest.TestCase):
    def test_original_is_frozen(self):
        reference = read("v1_results.csv")
        for case in third:
            raw = next(
                r
                for r in reference
                if r["qid"] == case["qid"] and r["run"] == "Original"
            )
            self.assertEqual(raw["top_five_ids"].split(), case["runs"][0]["ids"])
            self.assertEqual(case["runs"][0]["ids"], case["seeds"])

    def test_sources(self):
        for c in third + extra_experiment()[0]:
            self.assertLessEqual(len(c["added"]), 3)
            self.assertFalse(
                set(preprocess(c["text"])) & set(preprocess(" ".join(c["added"])))
            )
            for term in c["evidence"]:
                if term["source"] == "Top documents":
                    self.assertGreaterEqual(len(set(term["ids"])), 2)
                    self.assertLessEqual(set(term["ids"]), set(c["seeds"]))
                    for doc in term["ids"]:
                        self.assertIn(doc, engine.index[preprocess(term["word"])[0]])

    def test_k_and_missing(self):
        first = feedback(engine.ranker, "coronavirus transmission", 1)
        many = feedback(engine.ranker, "coronavirus transmission", 10)
        self.assertEqual(first["rows"], many["rows"][:1])
        self.assertEqual(first["evidence"], many["evidence"])
        self.assertEqual(feedback(engine.ranker, "zzzxxyydd")["rows"], [])
        with self.assertRaises(ValueError):
            feedback(engine.ranker, "covid", 0)

    def test_other_topics(self):
        other, means = extra_experiment()
        self.assertEqual(len(other), 41)
        self.assertFalse({c["qid"] for c in other} & {c["qid"] for c in third})
        self.assertAlmostEqual(means[1][0], 52 / 205)
        self.assertEqual(
            [
                c["qid"]
                for c in other
                if c["runs"][0]["scores"] != c["runs"][1]["scores"]
            ],
            ["7", "26"],
        )

    def test_ui(self):
        client = app.test_client()
        for c in third:
            html = client.get("/evaluation?topic=" + c["qid"]).get_data(as_text=True)
            self.assertIn(c["explanation"], html)
            for d in c["runs"][1]["ids"]:
                self.assertIn(d, html)
        self.assertEqual(client.get("/paper/unknown").status_code, 404)
        self.assertEqual(client.get("/paper/c2v4k164").status_code, 200)
        for version in ["v2", "v3"]:
            response = client.get(
                "/", query_string=dict(q=third[1]["text"], expand="on", method=version)
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                b"How the terms were chosen" in response.data, version == "v3"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
