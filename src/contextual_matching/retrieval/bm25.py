"""Keyword matching with BM25."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from rank_bm25 import BM25Okapi


class BM25Scorer:
    """Word statistics come only from the documents being ranked.

    Splitting on single spaces is case- and punctuation-sensitive. It is kept because the
    published results and the hybrid weight were obtained with it.
    """

    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        index = BM25Okapi([document.split(" ") for document in documents])
        return np.asarray(index.get_scores(query.split(" ")), dtype=float)
