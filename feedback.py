"""Chapter 5 pseudo-feedback. This module never reads relevance labels."""

from collections import Counter, defaultdict
from engine import expansion_plan, normalized, preprocess, tokenize, WEIGHT
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

DEPTH = 5
MAX_FEEDBACK = 2
MIN_SUPPORT = 2
EXCLUDE = set(
    preprocess(
        "study results methods conclusion objective background patients cases data abstract aim analysis research article report disease covid coronavirus SARS pandemic infection infected virus viral"
    )
)


def feedback(ranker, query, top_k=5):
    if type(top_k) is not int or top_k < 1:
        raise ValueError("Choose a positive result limit.")
    seeds = ranker.search(query, DEPTH)
    vocab = ranker.vectorizer.vocabulary_
    _, synonyms, skipped = expansion_plan(query, vocab)
    excluded = set(preprocess(query)) | EXCLUDE
    terms = []
    if synonyms:
        terms.append(dict(word=synonyms[0], source="Controlled vocabulary", ids=[]))
        excluded.update(preprocess(synonyms[0]))
    support, scores = defaultdict(list), Counter()
    forms = defaultdict(Counter)
    for doc in seeds:
        key = doc["document_id"]
        row = ranker.matrix[[ranker._rows[key]], :]
        for col, value in zip(row.indices, row.data):
            stem = str(ranker._features[col])
            if stem not in excluded and stem.isalpha() and len(stem) >= 3:
                support[stem].append(key)
                scores[stem] += float(value)
        for word in tokenize(doc["title"] + " " + doc["text"]):
            stems = preprocess(word)
            if stems and stems[0] in support:
                forms[stems[0]][word] += 1
    eligible = [s for s in scores if len(support[s]) >= MIN_SUPPORT and forms[s]]
    eligible.sort(key=lambda s: (-scores[s], s))
    for stem in eligible[:MAX_FEEDBACK]:
        word = min(forms[stem], key=lambda t: (-forms[stem][t], t))
        terms.append(
            dict(
                word=word,
                source="Top documents",
                ids=support[stem],
                mean=scores[stem] / len(seeds),
            )
        )
    added = [t["word"] for t in terms]
    revised = " ".join([query, *added])
    if not added:
        rows = ranker.search(query, top_k)
    else:
        vector = ranker.vectorizer.transform([normalized(revised)]).tocsr()
        cols = [vocab[t] for t in preprocess(" ".join(added))]
        vector.data[np.isin(vector.indices, cols)] *= WEIGHT
        sim = cosine_similarity(vector, ranker.matrix).ravel()
        order = sorted(
            np.flatnonzero(sim > 0),
            key=lambda i: (-sim[i], ranker.documents[i]["document_id"]),
        )
        rows = [dict(ranker.documents[i], score=float(sim[i])) for i in order[:top_k]]
    return dict(
        rows=rows,
        revised=revised,
        added=added,
        evidence=terms,
        skipped=skipped,
        seeds=[d["document_id"] for d in seeds],
        eligible=len(eligible),
    )
