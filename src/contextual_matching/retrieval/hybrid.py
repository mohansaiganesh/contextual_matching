"""Combine a semantic scorer with a second scorer, normally BM25."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from ..config import DENSE_WEIGHT
from .base import Scorer


def scale_by_max(scores: np.ndarray) -> np.ndarray:
    """Divide by the best score so that the best document gets 1.

    Dividing by a zero or negative maximum would fail or reverse the ranking. That happens with
    BM25 on very small pools; there, the order is kept with the best document at 0.
    """
    scores = np.asarray(scores, dtype=float)
    best = scores.max()
    if best > 0:
        return scores / best
    spread = best - scores.min()
    return (scores - best) / spread if spread > 0 else np.zeros_like(scores)


class HybridScorer:
    def __init__(self, dense: Scorer, other: Scorer, dense_weight: float = DENSE_WEIGHT) -> None:
        self.dense = dense
        self.other = other
        self.dense_weight = dense_weight

    def components(self, query: str, documents: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
        """Scaled (dense, other) scores before weighting."""
        return (
            scale_by_max(self.dense.score(query, documents)),
            scale_by_max(self.other.score(query, documents)),
        )

    def combine(self, dense: np.ndarray, other: np.ndarray) -> np.ndarray:
        return self.dense_weight * dense + other

    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        return self.combine(*self.components(query, documents))
