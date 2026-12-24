"""Local search UI. Launch from any directory with python app.py."""

from flask import Flask, request, render_template
from engine import weighted_search, Engine, MODES, preprocess, parse
from team import TEAM
from evaluate import evaluate, METRICS, read
from excerpts import excerpt
from engine import expansion_plan, tokenize, positional, WEIGHT
from time import perf_counter
import json
from feedback import feedback
from compare import compare
from functools import lru_cache


@lru_cache(maxsize=1)
def extra_experiment():
    return compare(engine, extra=True)


app = Flask(__name__)
engine = Engine()
cases, averages = evaluate(engine)
third, third_means = compare(engine)
old = read("v1_results.csv")
previous = [float(old[-1][key]) for key in METRICS]
examples = dict(
    zip(
        MODES,
        [
            "coronavirus transmission",
            "rapid testing",
            "covid AND vaccine",
            '"immune response"',
            "covid NEAR/3 vaccine",
        ],
    )
)


@app.get("/demo")
def demo():
    return render_template("base.html", tab="Demo", team=TEAM)


SECTIONS = [
    ("Home", "/", ""),
    ("Search", "/search", "Find papers by keyword, phrase, distance or similarity."),
    ("Reformulation", "/reformulation", "Expand a query and compare the first five papers."),
    ("Text & Index", "/index", "Inspect tokens and trace a phrase through the index."),
    ("Compression", "/compression", "Compare JSON and gzip sizes and verify the restored index."),
    ("Evaluation", "/evaluation", "Compare precision, recall and F1 against relevance judgments."),
]
app.jinja_env.globals["sections"] = SECTIONS


@app.get("/")
def home():
    if "q" in request.args or "mode" in request.args:
        return search()  # Preserve existing query links.
    return render_template("base.html", tab="Home", count=len(engine.by_id))


@app.get("/reformulation")
def reformulation():
    q = request.args.get("q", "are there serological tests that detect antibodies to coronavirus?").strip()
    method = "v2" if request.args.get("method") == "v2" else "v3"
    context = dict(tab="Reformulation", q=q, method=method)
    try:
        if len(q) > 500:
            raise ValueError("Use 500 characters or fewer.")
        parse("Ranked", q)
        baseline = engine.ranker.search(q, 5)
        trace = None
        if method == "v3":
            trace = feedback(engine.ranker, q, 5)
            expanded, revised, added = trace["rows"], trace["revised"], trace["added"]
        else:
            expanded, revised, added, _ = weighted_search(engine.ranker, q, 5)
        ranks = {row["document_id"]: n for n, row in enumerate(baseline, 1)}
        context.update(trace=trace, added=added, ranks=ranks, runs=[
            ("Original", q, baseline), ("Expanded", revised, expanded)
        ])
    except ValueError as exc:
        context["error"] = str(exc)
    return render_template("base.html", **context)


@app.get("/compression")
def compression():
    return render_template("base.html", tab="Compression", stats=engine.stats2)


@app.get("/search")
def search():
    q = request.args.get("q", "").strip()
    mode = request.args.get("mode", "Ranked")
    k = request.args.get("k", "5")
    expand = request.args.get("expand") == "on" and mode == "Ranked"
    error, rows, added, revised = "", [], [], q
    method = "v2" if request.args.get("method") == "v2" else "v3"
    trace = None
    timer = perf_counter()
    k = int(k) if k in ("5", "10", "20", "50") else 0
    if "q" in request.args:
        try:
            if not k:
                raise ValueError("Choose a listed limit.")
            if len(q) > 500:
                raise ValueError("Use 500 characters or fewer.")
            if expand and method == "v3":

                parse(mode, q)
                trace = feedback(engine.ranker, q, k)
                rows, revised, added = trace["rows"], trace["revised"], trace["added"]
            else:
                rows, revised, added = engine.search(mode, q, k, expand)
        except ValueError as exc:
            error = str(exc)
    elapsed = (perf_counter() - timer) * 1000
    skipped = (
        expansion_plan(q, engine.ranker.vectorizer.vocabulary_)[2] if expand else []
    )
    page = max(1, min((len(rows) + 9) // 10, request.args.get("page", 1, type=int)))
    start = (page - 1) * 10
    return render_template(
        "base.html",
        tab="Search",
        q=q,
        method=method,
        trace=trace,
        mode=mode,
        modes=MODES,
        k=k,
        expand=expand,
        examples=examples,
        error=error,
        rows=[excerpt(row, mode, revised) for row in rows[start : start + 10]],
        elapsed=elapsed,
        skipped=skipped,
        vocab=len(engine.index),
        terms_count=len(engine.positions),
        weight=WEIGHT,
        added=added,
        revised=revised,
        total=len(rows),
        page=page,
        start=start,
    )


@app.get("/evaluation")
def evaluation():
    group = request.args.get("group", "main")
    extra = group == "extra"
    version = "v2" if request.args.get("version") == "v2" and not extra else "v3"
    if extra:
        active, means = extra_experiment()
        bars = [("Original", means[0]), ("V3", means[1])]
    else:
        active, means = (cases, averages) if version == "v2" else (third, third_means)
        bars = [
            ("Original", averages[0]),
            ("V1", previous),
            ("V2", averages[1]),
            ("V3", third_means[1]),
        ]
    case = next(
        (c for c in active if c["qid"] == request.args.get("topic")),
        active[0] if extra else active[1],
    )
    changes = [c["runs"][1]["scores"][0] - c["runs"][0]["scores"][0] for c in active]
    return render_template(
        "base.html",
        tab="Evaluation",
        cases=active,
        case=case,
        averages=means,
        metrics=METRICS,
        bars=bars,
        extra=extra,
        version=version,
        group="extra" if extra else "main",
        weight=WEIGHT,
        improved_ids=[c["qid"] for c, delta in zip(active, changes) if delta > 0],
        wins=sum(d > 0 for d in changes),
        losses=sum(d < 0 for d in changes),
        ties=changes.count(0.0),
    )


@app.get("/paper/<doc_id>")
def paper(doc_id):
    from flask import abort

    if doc_id not in engine.by_id:
        abort(404)
    return render_template("base.html", tab="Paper", paper=engine.by_id[doc_id])


@app.get("/index")
def index():
    phrase = request.args.get("phrase", "immune response").strip().strip('"“”')
    tokens = tokenize(phrase)
    warning = ""
    if not 1 <= len(tokens) <= 12:
        warning = "Enter a phrase containing 1 to 12 tokens."
        tokens = []
    candidates, matches = positional(engine.positions, tokens) if tokens else ([], {})
    loaded, reloaded = positional(
        json.loads(engine.position_path.read_bytes()), tokens
    ) if tokens else ([], {})
    same = bool(tokens) and (candidates, matches) == (loaded, reloaded)
    doc = request.args.get("doc")
    if doc not in matches:
        doc = next(iter(matches), None)
    title = request.args.get("title", engine.by_id["kqjp4y41"]["title"])
    query = request.args.get("terms", "a vaccine")
    comparison = []
    for remove in [False, True]:
        words, keys = [preprocess(t, remove_stopwords=remove) for t in (title, query)]
        comparison.append((remove, words, keys, bool(keys) and set(keys) <= set(words)))
    return render_template(
        "base.html",
        tab="Text & Index",
        stats=engine.stats2,
        doc=doc,
        candidates=candidates,
        matches=matches,
        reloaded=reloaded,
        index=engine.positions,
        title=title,
        query=query,
        comparison=comparison,
        tokens=tokens,
        phrase=phrase,
        same=same,
        warning=warning,
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
