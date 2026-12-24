"""Chapter 3. Compute metrics only after the query set and qrels are frozen."""

import csv
from statistics import mean
from engine import Engine, ROOT, weighted_search, WEIGHT

FOLDER = ROOT / "evaluation"
METRICS = ["P@5", "R@5", "F1@5"]


def read(name):
    with (FOLDER / name).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def metrics(ids, relevant):
    hits = len(set(ids[:5]) & relevant)
    p, r = hits / 5, hits / len(relevant) if relevant else 0
    return [p, r, 2 * p * r / (p + r) if p + r else 0]


def explain_change(runs, relevant, outside):
    """Report the actual judged hits and their one-based ranks in each run."""
    before, after = [run["ids"][:5] for run in runs]
    old, new = [
        {doc: rank for rank, doc in enumerate(ids, 1) if doc in relevant}
        for ids in (before, after)
    ]
    notes = [f"Judged relevant in the top five · {len(old)} → {len(new)}."]
    if before == after:
        notes.append("The ranking stayed unchanged.")
    elif not old and not new:
        notes.append("The ranking changed without retrieving a known positive.")
    for doc, rank in old.items():
        if doc not in new:
            notes.append(f"{doc} dropped out of the top five from rank {rank}.")
        elif rank != new[doc]:
            notes.append(f"{doc} moved from rank {rank} to rank {new[doc]}.")
        else:
            notes.append(f"{doc} stayed at rank {rank}.")
    for doc, rank in new.items():
        if doc not in old:
            notes.append(f"{doc} entered the top five at rank {rank}.")
    if outside:
        notes.append("Outside the fitted vocabulary · " + ", ".join(outside) + ".")
    return " ".join(notes)


def evaluate(engine, weight=WEIGHT):
    judgments = read("judgments.csv")
    cases = []
    for q in read("queries.csv"):
        grades = {
            j["document_id"]: int(j["grade"]) for j in judgments if j["qid"] == q["qid"]
        }
        relevant = {i for i, g in grades.items() if g > 0}
        if not relevant or not grades.keys() <= engine.all_ids:
            raise ValueError("Invalid relevance file for topic " + q["qid"])
        expanded, revised, added, skipped = weighted_search(
            engine.ranker, q["text"], 5, weight
        )
        runs = []
        for label, text in [("Original", q["text"]), ("Expanded", revised)]:
            docs = engine.ranker.search(text, 5) if label == "Original" else expanded
            ids = [d["document_id"] for d in docs]
            runs.append(
                dict(
                    label=label,
                    query=text,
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
                added=added,
                skipped=skipped,
                explanation=explain_change(runs, relevant, []),
            )
        )
    averages = [
        [mean(c["runs"][i]["scores"][m] for c in cases) for m in range(3)]
        for i in range(2)
    ]
    return cases, averages


if __name__ == "__main__":
    engine = Engine()
    cases, averages = evaluate(engine)
    with (FOLDER / "weights.csv").open("w", newline="", encoding="utf8") as f:
        report = csv.writer(f)
        report.writerow(["weight", "qid", "hits", "ids", *METRICS])
        for weight in (0, 0.1, 0.25, 0.5, 1):
            trials, means = evaluate(engine, weight)
            for trial in trials:
                run = trial["runs"][1]
                report.writerow(
                    [
                        weight,
                        trial["qid"],
                        len(set(run["ids"]) & set(trial["relevant"])),
                        " ".join(run["ids"]),
                        *run["scores"],
                    ]
                )
            report.writerow([weight, "Mean", "", "", *means[1]])
    with (FOLDER / "results.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["qid", "run", "query", "added_terms", "top_five_ids", *METRICS])
        for c in cases:
            for i, r in enumerate(c["runs"]):
                w.writerow(
                    [
                        c["qid"],
                        r["label"],
                        r["query"],
                        " ".join(c["added"]) if i else "",
                        " ".join(r["ids"]),
                        *r["scores"],
                    ]
                )
        for label, scores in zip(["Original", "Expanded"], averages):
            w.writerow(["Mean", label, "", "", "", *scores])
    print((FOLDER / "results.csv").read_text())
