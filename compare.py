"""Reproduce both V3 comparisons and a separate blank review pool."""

import csv, json, random
from statistics import mean
from feedback import feedback
from evaluate import (
    Engine,
    read,
    FOLDER,
    METRICS,
    metrics,
    explain_change,
)


def compare(engine, extra=False):
    queries = read("extra_topics.csv" if extra else "queries.csv")
    judgments = read("extra_judgments.csv" if extra else "judgments.csv")
    cases = []
    for q in queries:
        grades = {
            j["document_id"]: int(j["grade"]) for j in judgments if j["qid"] == q["qid"]
        }
        relevant = {d for d, g in grades.items() if g > 0}
        if not relevant or not set(grades) <= engine.all_ids:
            raise ValueError(q["qid"])
        result = feedback(engine.ranker, q["text"])
        runs = []
        for label, query, docs in [
            ("Original", q["text"], engine.ranker.search(q["text"], 5)),
            ("Expanded", result["revised"], result["rows"]),
        ]:
            ids = [d["document_id"] for d in docs]
            runs.append(
                dict(
                    label=label,
                    query=query,
                    docs=docs,
                    ids=ids,
                    scores=metrics(ids, relevant),
                )
            )
        cases.append(
            dict(
                **q,
                grades=grades,
                relevant=sorted(relevant),
                runs=runs,
                explanation=explain_change(runs, relevant, []),
                **{k: v for k, v in result.items() if k != "rows"}
            )
        )
    return cases, [
        [mean(r["runs"][i]["scores"][j] for r in cases) for j in range(3)]
        for i in range(2)
    ]


def save(engine, extra=False):
    cases, means = compare(engine, extra)
    prefix = "extra_" if extra else ""
    with (FOLDER / (prefix + "v3_results.csv")).open(
        "w", newline="", encoding="utf8"
    ) as f:
        writer = csv.writer(f)
        writer.writerow(
            ["qid", "run", "query", "added_terms", "top_five_ids", *METRICS, "sources"]
        )
        for c in cases:
            for n, r in enumerate(c["runs"]):
                writer.writerow(
                    [
                        c["qid"],
                        r["label"],
                        r["query"],
                        " ".join(c["added"]) if n else "",
                        " ".join(r["ids"]),
                        *r["scores"],
                        json.dumps(c["evidence"]) if n else "",
                    ]
                )
        for label, values in zip(["Original", "V3"], means):
            writer.writerow(["Mean", label, "", "", "", *values, ""])
    print(len(cases), means)
    for c in cases:
        a, b = c["runs"]
        if not extra or a["scores"] != b["scores"]:
            print(
                c["qid"], c["added"], a["scores"][0], b["scores"][0], c["explanation"]
            )
    if extra:
        return
    pool = []
    for c in cases:
        ids = set().union(*(r["ids"] for r in c["runs"]))
        for name in ["v1_results.csv", "results.csv"]:
            ids.update(
                next(
                    r["top_five_ids"].split()
                    for r in read(name)
                    if r["qid"] == c["qid"] and r["run"] == "Expanded"
                )
            )
        for key in sorted(ids):
            if key not in c["grades"]:
                pool.append(
                    [
                        c["qid"],
                        c["information_need"],
                        key,
                        engine.by_id[key]["title"],
                        "",
                        "",
                    ]
                )
    random.Random(42).shuffle(pool)
    with (FOLDER / "review_template.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.writer(f)
        w.writerow(
            ["qid", "information_need", "document_id", "title", "human_grade", "reason"]
        )
        w.writerows(pool)
    print("Unjudged pool:", len(pool))


if __name__ == "__main__":
    engine = Engine()
    save(engine)
    save(engine, True)
