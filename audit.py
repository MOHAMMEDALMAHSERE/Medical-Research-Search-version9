"""Separate check on all remaining topics with known positives in this sample."""

import csv
from statistics import mean
from evaluate import Engine, read, metrics, weighted_search, FOLDER, METRICS

if __name__ == "__main__":
    engine = Engine()
    queries = read("extra_topics.csv")
    judgments = read("extra_judgments.csv")
    assert len(queries) == 41 and not {q["qid"] for q in queries}.intersection(
        q["qid"] for q in read("queries.csv")
    )
    with (FOLDER / "extra_results.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["qid", "run", "terms", "ids", *METRICS])
        scores = [[], []]
        changed = expanded = 0
        for q in queries:
            relevant = {
                r["document_id"]
                for r in judgments
                if r["qid"] == q["qid"] and int(r["grade"]) > 0
            }
            assert relevant and relevant <= engine.all_ids
            original = engine.ranker.search(q["text"], 5)
            revised, _, adds, _ = weighted_search(engine.ranker, q["text"], 5)
            expanded += bool(adds)
            changed += original != revised and [d["document_id"] for d in original] != [
                d["document_id"] for d in revised
            ]
            for i, docs in enumerate([original, revised]):
                ids = [d["document_id"] for d in docs]
                scores[i].append(metrics(ids, relevant))
                w.writerow(
                    [
                        q["qid"],
                        ["Original", "V2"][i],
                        " ".join(adds) if i else "",
                        " ".join(ids),
                        *scores[i][-1],
                    ]
                )
        for i, run in enumerate(scores):
            w.writerow(["Mean", ["Original", "V2"][i], "", "", *map(mean, zip(*run))])
        print(expanded, "expanded;", changed, "rankings changed")
