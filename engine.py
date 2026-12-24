"""Phase 2 extension. The Phase 1 index and fitted ranker remain unchanged."""

from pathlib import Path
import gzip, hashlib, json, re, sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "Integration"))
from main import SearchSystem, DEFAULT_CSV, load_documents
from preprocessing import tokenize, preprocess, normalized
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

WEIGHT = 0.25
from boolean_search import boolean_search

MODES = ("Ranked", "Keyword", "Boolean", "Exact phrase", "Proximity")
# Small controlled vocabulary of search alternatives, not clinical equivalences.
EXPANSIONS = {
    "pcr": ["polymerase chain reaction"],
    "icu": ["intensive care unit"],
    "antibody": ["immunoglobulin"],
    "flu": ["influenza"],
    "death": ["mortality"],
    "lung": ["pulmonary"],
    "heart": ["cardiac"],
    "origin": ["source", "emergence"],
    "rapid": ["fast"],
    "testing": ["diagnostics"],
    "transmission": ["spread"],
    "routes": ["pathways"],
    "inflammatory": ["inflammation"],
    "pathogenesis": ["pathophysiology"],
    "cytokine storm": ["hypercytokinemia", "cytokine release syndrome"],
    "vaccine": ["immunization"],
    "symptoms": ["manifestations"],
    "treatment": ["therapy"],
}


def expansion_plan(query, vocabulary=None):
    words = " " + " ".join(tokenize(query)) + " "
    seen = set(preprocess(query))
    added, skipped = [], []
    for phrase, alternatives in EXPANSIONS.items():
        if " " + phrase + " " in words:
            for term in alternatives:
                stems = set(preprocess(term))
                if not stems - seen:
                    skipped.append(f"{term} (already represented after stemming)")
                elif vocabulary is not None and not (stems - seen) <= vocabulary.keys():
                    skipped.append(f"{term} (outside the fitted vocabulary)")
                elif len(added) < 3:
                    for word in tokenize(term):
                        unique = set(preprocess(word)) - seen
                        if unique and len(added) < 3:
                            added.append(word)
                            seen.update(unique)
    return " ".join([query, *added]), added, skipped


def reformulate(query):
    return expansion_plan(query)[:2]


def weighted_search(ranker, query, top_k, weight=WEIGHT):
    """Scale only novel TF-IDF coordinates before cosine normalization."""
    if type(top_k) is not int or top_k < 1:
        raise ValueError("Top K must be a positive integer.")
    vocab = ranker.vectorizer.vocabulary_
    revised, added, skipped = expansion_plan(query, vocab)
    if not added or not weight:
        return ranker.search(query, top_k), revised, added, skipped
    vec = ranker.vectorizer.transform([normalized(revised)]).tocsr()
    extra = {vocab[t] for t in preprocess(" ".join(added)) if t in vocab}
    vec.data[np.isin(vec.indices, list(extra))] *= weight
    scores = cosine_similarity(vec, ranker.matrix).ravel()
    order = sorted(
        np.flatnonzero(scores > 0),
        key=lambda i: (-scores[i], ranker.documents[i]["document_id"]),
    )
    return (
        [dict(ranker.documents[i], score=float(scores[i])) for i in order[:top_k]],
        revised,
        added,
        skipped,
    )


def build_positions(docs):
    index = {}
    for doc in docs:
        # A boundary gap prevents phrases spanning title and abstract.
        title = tokenize(doc["title"])
        for start, tokens in [(0, title), (len(title) + 1, tokenize(doc["text"]))]:
            for pos, term in enumerate(tokens, start):
                index.setdefault(term, {}).setdefault(doc["document_id"], []).append(
                    pos
                )
    return index


def parse(mode, query):
    q = query.strip().replace("“", '"').replace("”", '"')
    if not q:
        raise ValueError("Enter a search query.")
    if mode not in MODES:
        raise ValueError("Select a valid search mode.")
    if mode == "Exact phrase":
        match = re.fullmatch(r'"([^"]+)"', q)
        if not match or not tokenize(match[1]):
            raise ValueError(
                'Use a phrase enclosed in double quotes, e.g. "immune response".'
            )
        return tokenize(match[1]), None
    if '"' in q:
        raise ValueError("Use Exact phrase mode with a matching pair of quotes.")
    if mode == "Proximity":
        m = re.fullmatch(r"(\S+)\s+NEAR/([1-9][0-9]*)\s+(\S+)", q, re.I)
        if not m or any(len(tokenize(m[i])) != 1 for i in (1, 3)):
            raise ValueError(
                "Enter two single tokens with a positive distance, e.g. covid NEAR/3 vaccine."
            )
        return [tokenize(m[i])[0] for i in (1, 3)], int(m[2])
    if re.search(r"\bNEAR/", q, re.I):
        raise ValueError("Select Proximity for NEAR/k queries.")
    return [], None


def positional(index, terms, distance=None):
    lists = [index.get(t, {}) for t in terms]
    candidates = set.intersection(*(set(post) for post in lists))
    matches = {}
    for doc in sorted(candidates):
        positions = [post[doc] for post in lists]
        if distance is None:
            starts = set(positions[0])
            for offset, occurrences in enumerate(positions[1:], 1):
                starts.intersection_update(p - offset for p in occurrences)
            if starts:
                matches[doc] = [min(starts) + i for i in range(len(terms))]
        else:
            pair = next(
                (
                    [a, b]
                    for a in positions[0]
                    for b in positions[1]
                    if 0 < abs(a - b) <= distance
                ),
                None,
            )
            if pair:
                matches[doc] = pair
    return sorted(candidates), matches


class Engine(SearchSystem):
    def __init__(self, cache=ROOT / "cache"):
        super().__init__(load_documents(DEFAULT_CSV))
        cache.mkdir(exist_ok=True)
        path = cache / "positions.json"
        self.position_path = path
        stamp = cache / "digest.txt"
        version = hashlib.sha256(DEFAULT_CSV.read_bytes() + b"positions-v1").hexdigest()
        raw = path.read_bytes() if path.exists() else b""
        if (
            not raw
            or not stamp.exists()
            or stamp.read_text() != version + hashlib.sha256(raw).hexdigest()
        ):
            self.positions = build_positions(self.documents)
            raw = json.dumps(
                self.positions, separators=(",", ":"), sort_keys=True
            ).encode()
            path.write_bytes(raw)
            stamp.write_text(version + hashlib.sha256(raw).hexdigest())
        else:
            self.positions = json.loads(raw)
        terms = ["immune", "response"]
        before = positional(self.positions, terms)
        self.positions = json.loads(path.read_bytes())
        self.trace = positional(self.positions, terms)
        archive = cache / "positions.json.gz"
        archive.write_bytes(gzip.compress(raw, mtime=0))
        restored = gzip.decompress(archive.read_bytes())
        if (
            before != self.trace
            or restored != raw
            or json.loads(restored) != self.positions
        ):
            raise RuntimeError("Index round trip failed")
        s, c = len(raw), archive.stat().st_size
        self.stats2 = dict(
            original=s,
            compressed=c,
            ratio=s / c,
            saving=100 * (1 - c / s),
            phrase="immune response",
            before=list(before[1]),
            after=list(self.trace[1]),
            lossless=True,
        )
        (cache / "verification.json").write_text(json.dumps(self.stats2, indent=2))

    def search(self, mode, query, k=5, expand=False):
        terms, distance = parse(mode, query)
        revised, added = query, []
        if mode == "Ranked":
            if expand:
                rows, revised, added, _ = weighted_search(self.ranker, query, k)
            else:
                rows = self.ranker.search(query, k)
        else:
            if terms:
                ids = positional(self.positions, terms, distance)[1]
            elif mode == "Keyword":
                keys = preprocess(query)
                ids = (
                    set.intersection(*(self.index.get(t, set()) for t in keys))
                    if keys
                    else set()
                )
            else:
                ids = boolean_search(query, self.index, self.all_ids)
            rows = [self.by_id[i] for i in sorted(ids)]
        return rows, revised, added
