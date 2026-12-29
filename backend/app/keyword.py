"""A classic BM25 keyword search used as the *baseline* for the evaluation.

It only knows the literal words that appear in a product's title/description, so
it cannot match "couch" to a listing titled "Velvet Sofa". That gap is exactly
what the semantic (CLIP) search is meant to close.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Sequence

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    "a an the of for with and or in on to by at from photo picture image of is it this that".split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS]


class BM25Index:
    def __init__(self, documents: Sequence[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.n_docs = len(documents)
        self._postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self._doc_len: list[int] = []

        for doc_idx, doc in enumerate(documents):
            tokens = tokenize(doc)
            self._doc_len.append(len(tokens))
            for term, tf in Counter(tokens).items():
                self._postings[term].append((doc_idx, tf))

        self._avg_len = (sum(self._doc_len) / self.n_docs) if self.n_docs else 0.0

    def _idf(self, term: str) -> float:
        df = len(self._postings.get(term, ()))
        return math.log(1.0 + (self.n_docs - df + 0.5) / (df + 0.5))

    def search(self, query: str, k: int = 10) -> list[tuple[int, float]]:
        """Return up to k (doc_index, score) pairs, best first. Zero-score docs are dropped."""
        scores: dict[int, float] = defaultdict(float)
        for term in set(tokenize(query)):
            postings = self._postings.get(term)
            if not postings:
                continue
            idf = self._idf(term)
            for doc_idx, tf in postings:
                norm = self.k1 * (1 - self.b + self.b * self._doc_len[doc_idx] / (self._avg_len or 1.0))
                scores[doc_idx] += idf * (tf * (self.k1 + 1)) / (tf + norm)

        ranked = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
        return ranked[:k]
