"""Rank timestamped windows from a local video index."""
import re


def words(text):
    return set(re.findall(r"\w+", text.lower()))


_NEGATIVE_CLAUSE = re.compile(
    r"\b(?:not(?!\s+only\b)|without|excluding|except(?:\s+for)?|instead\s+of)\s+"
    r"([^,;.!?]+?)(?=[,;.!?]|\s+but\b|$)",
    re.IGNORECASE,
)
_FILLER = set("a an the and but of me show find please".split())


def search(query, windows):
    excluded = [
        words(clause) - _FILLER for clause in _NEGATIVE_CLAUSE.findall(query)
    ]
    terms = words(_NEGATIVE_CLAUSE.sub(" ", query))
    if excluded:
        terms -= _FILLER
    ranked = []
    for window in windows:
        indexed = words(window["visual"] + " " + window["speech"])
        if any(group and group <= indexed for group in excluded):
            continue
        matches = terms & indexed
        if matches or (excluded and not terms):
            ranked.append((len(matches), window))
    ranked.sort(key=lambda match: match[0], reverse=True)
    return [window for _, window in ranked]
