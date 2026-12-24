"""Build escaped excerpts, preserving original capitalization and punctuation."""

from markupsafe import Markup, escape
from engine import tokenize, preprocess, parse
from preprocessing import TOKEN_PATTERN
import unicodedata


def render(text, spans, start=0, end=None):
    end = len(text) if end is None else end
    parts = [Markup("…") if start else Markup("")]
    cursor = start
    for left, right in spans:
        if start <= left < right <= end:
            parts += [
                escape(text[cursor:left]),
                Markup("<mark>"),
                escape(text[left:right]),
                Markup("</mark>"),
            ]
            cursor = right
    parts.append(escape(text[cursor:end]))
    if end < len(text):
        parts.append(Markup("…"))
    return Markup("").join(parts)


def excerpt(row, mode, query):
    terms, distance = parse(mode, query)
    keys = set(preprocess(query))
    if mode == "Boolean":
        keys.discard("not")
    formatted = {}
    for field in ("title", "text"):
        text = unicodedata.normalize("NFKC", row[field]).replace("’", "'")
        tokens = list(TOKEN_PATTERN.finditer(text.lower()))
        words = [t.group() for t in tokens]
        if distance:
            a, b = terms
            hits = {
                j
                for i, w in enumerate(words)
                if w == a
                for k in range(max(0, i - distance), min(len(words), i + distance + 1))
                if k != i and words[k] == b
                for j in (i, k)
            }
        elif terms:
            hits = {
                j
                for i, w in enumerate(words)
                if w == terms[0] and words[i : i + len(terms)] == terms
                for j in range(i, i + len(terms))
            }
        else:
            hits = {i for i, w in enumerate(words) if keys.intersection(preprocess(w))}
        spans = [tokens[i].span() for i in sorted(hits)]
        formatted[field] = render(text, spans)
        if field == "text":
            focus = spans[0][0] if spans else 0
            start = max(0, min(focus - 85, len(text) - 285))
            if start:
                start = text.rfind(" ", 0, start) + 1 or start
            formatted["snippet"] = render(
                text, spans, start, min(len(text), start + 285)
            )
            formatted["long"] = len(text) > 285
    return dict(row, **formatted)
